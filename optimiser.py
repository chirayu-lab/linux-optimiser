#!/usr/bin/env python3
"""Safe Linux optimiser. Previews by default; changes nothing without --apply."""
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path

STATE = Path("/var/lib/linux-optimiser/state.json")
SYSCTL = Path("/etc/sysctl.d/99-linux-optimiser.conf")

def output(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:
        return ""

def package_manager():
    return next((p for p in ("apt-get", "dnf", "pacman", "zypper") if shutil.which(p)), None)

def has_systemd():
    return Path("/run/systemd/system").is_dir()

def load_state():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}

def save_state(key, value):
    state = load_state()
    state.setdefault(key, value)  # keep the original value across repeat runs
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state))

def plan(yes):
    """Return a list of (description, [commands], before_hook)."""
    tasks = []
    pm = package_manager()
    y = ["-y"] if yes else []
    nc = ["--noconfirm"] if yes else []
    if pm == "apt-get":
        tasks.append(("Clear package cache", [["apt-get", "clean"]], None))
        tasks.append(("Remove unused packages", [["apt-get", "autoremove", *y]], None))
    elif pm == "dnf":
        tasks.append(("Clear package cache", [["dnf", "clean", "all"]], None))
        tasks.append(("Remove unused packages", [["dnf", "autoremove", *y]], None))
    elif pm == "pacman":
        cache = ["paccache", "-r"] if shutil.which("paccache") else ["pacman", "-Sc", *nc]
        tasks.append(("Trim package cache", [cache], None))
        orphans = output(["pacman", "-Qtdq"]).split()
        if orphans:
            tasks.append(("Remove unused packages", [["pacman", "-Rns", *nc, *orphans]], None))
    elif pm == "zypper":
        tasks.append(("Clear package cache", [["zypper", "clean", "--all"]], None))

    if has_systemd():
        tasks.append(("Delete system logs older than 14 days",
                      [["journalctl", "--vacuum-time=14d"]], None))
        if output(["systemctl", "is-enabled", "fstrim.timer"]) == "disabled":
            tasks.append(("Enable weekly SSD trim",
                          [["systemctl", "enable", "--now", "fstrim.timer"]],
                          lambda: save_state("enabled_fstrim", True)))

    try:
        swap = int(Path("/proc/sys/vm/swappiness").read_text())
        ram_gb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3
        if ram_gb >= 7.5 and swap > 10:
            def write_swappiness(old=swap):
                save_state("swappiness", old)
                SYSCTL.parent.mkdir(parents=True, exist_ok=True)
                SYSCTL.write_text("vm.swappiness=10\n")
            tasks.append((f"Lower swappiness from {swap} to 10",
                          [["sysctl", "-w", "vm.swappiness=10"]], write_swappiness))
    except (OSError, ValueError):
        pass

    user = os.environ.get("SUDO_USER")
    if user and user != "root" and shutil.which("runuser"):
        thumbs = Path(os.path.expanduser(f"~{user}")) / ".cache" / "thumbnails"
        if thumbs.is_dir():
            tasks.append(("Delete thumbnails unused for 30 days",
                          [["runuser", "-u", user, "--", "find", str(thumbs),
                            "-type", "f", "-atime", "+30", "-delete"]], None))
    return tasks

def report():
    disk = shutil.disk_usage("/")
    print(f"Package manager: {package_manager() or 'not supported'}")
    print(f"Free disk: {disk.free / 1024**3:.1f} GB of {disk.total / 1024**3:.1f} GB")
    if has_systemd():
        failed = output(["systemctl", "--failed", "--no-legend", "--plain"])
        print(f"Failed services:\n{failed}" if failed else "Failed services: none")

def undo():
    state = load_state()
    ok = True
    if "swappiness" in state:
        SYSCTL.unlink(missing_ok=True)
        ok &= subprocess.run(["sysctl", "-w", f"vm.swappiness={state['swappiness']}"]).returncode == 0
    if state.get("enabled_fstrim"):
        ok &= subprocess.run(["systemctl", "disable", "--now", "fstrim.timer"]).returncode == 0
    if ok:
        STATE.unlink(missing_ok=True)
    print("Settings restored." if ok else "Some settings could not be restored.")

def startup():
    """List what starts with the system. Read-only."""
    if has_systemd():
        print("\nServices enabled at boot:")
        rows = output(["systemctl", "list-unit-files", "--type=service",
                       "--state=enabled", "--no-legend", "--no-pager"])
        for row in rows.splitlines():
            print(f"  {row.split()[0]}")
        slow = output(["systemd-analyze", "blame", "--no-pager"]).splitlines()[:5]
        if slow:
            print("\nSlowest services at last boot:")
            print("\n".join(f"  {line.strip()}" for line in slow))
    else:
        print("\nsystemd not found, so services can't be listed.")

    user = os.environ.get("SUDO_USER")
    home = Path(os.path.expanduser(f"~{user}" if user else "~"))
    apps = {}
    # the user's own entries come last, so they override system ones
    for folder in (Path("/etc/xdg/autostart"), home / ".config" / "autostart"):
        for entry in sorted(folder.glob("*.desktop")):
            try:
                lines = entry.read_text(errors="replace").splitlines()
            except OSError:
                continue
            name = next((l[5:] for l in lines if l.startswith("Name=")), entry.stem)
            off = any(l.replace(" ", "").lower() == "hidden=true" for l in lines)
            apps[entry.name] = (name, off)
    print("\nDesktop apps set to start at login:")
    for name, off in apps.values():
        print(f"  {name}{' (disabled)' if off else ''}")
    if not apps:
        print("  none found")

def optimise(apply, yes):
    report()
    print()
    for title, commands, before in plan(yes):
        print(f"* {title}")
        for cmd in commands:
            print(f"    $ {' '.join(cmd)}")
        if not apply:
            continue
        if not yes and input("  Run this? [y/N] ").strip().lower() != "y":
            continue
        try:
            if before:
                before()
            for cmd in commands:
                if subprocess.run(cmd).returncode != 0:
                    print("  This step failed, moving on.")
        except OSError as e:
            print(f"  This step failed: {e}")

    print("\nDone." if apply else "\nPreview only. Run with: sudo python3 optimiser.py --apply")

def menu():
    while True:
        print("\n=== Linux Optimiser ===")
        print("1) Preview changes\n2) Optimise (asks before each step)")
        print("3) Check startup programs\n4) Undo setting changes\n0) Exit")
        choice = input("Choose: ").strip()
        if choice == "0":
            return
        if choice in ("2", "4") and os.geteuid() != 0:
            print("This needs root. Exit and run: sudo python3 optimiser.py")
        elif choice == "1":
            optimise(False, False)
        elif choice == "2":
            optimise(True, False)
        elif choice == "3":
            startup()
        elif choice == "4":
            undo()
        else:
            print("Please pick 0 to 4.")

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="make the changes (needs sudo)")
    ap.add_argument("--yes", action="store_true", help="don't ask before each step")
    ap.add_argument("--undo", action="store_true", help="restore changed settings")
    ap.add_argument("--preview", action="store_true", help="show planned changes")
    ap.add_argument("--startup", action="store_true", help="list startup programs")
    args = ap.parse_args()

    if not sys.platform.startswith("linux"):
        sys.exit("This tool only runs on Linux.")
    if (args.apply or args.undo) and os.geteuid() != 0:
        sys.exit("Please run with sudo.")
    if args.undo:
        return undo()

    if args.startup:
        return startup()
    if len(sys.argv) == 1 and sys.stdin.isatty():
        return menu()
    optimise(args.apply, args.yes)

if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nStopped.")
