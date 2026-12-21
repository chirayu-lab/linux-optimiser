# Linux Optimiser

A small Python tool that cleans up and tunes a Linux PC.

## What you need

- Linux
- Python 3.8 or newer (no extra packages)
- Git, to download it
- `sudo` access, to make changes

Cleanup works with apt, dnf, pacman and zypper (zypper: cache only).

## Steps

1. Install Git if you don't have it:

   ```bash
   sudo apt install git python3      # Ubuntu, Debian, Mint
   sudo dnf install git python3      # Fedora
   sudo pacman -S git python         # Arch
   sudo zypper install git python3   # openSUSE
   ```

2. Download the project:

   ```bash
   git clone https://github.com/chirayu-lab/linux-optimiser.git
   cd linux-optimiser
   ```

3. Preview what would change. Nothing is modified:

   ```bash
   python3 optimiser.py --preview
   ```

4. Open the menu and choose option 2 to optimise. It asks before each step:

   ```bash
   sudo python3 optimiser.py
   ```

## Other commands

```bash
sudo python3 optimiser.py --apply         # optimise, asking before each step
sudo python3 optimiser.py --apply --yes   # fully automatic
python3 optimiser.py --startup            # list startup programs
sudo python3 optimiser.py --undo          # restore changed settings
```

## What it does

- Clears the package cache and removes unused packages
- Deletes system logs older than 14 days and thumbnails unused for 30 days
- Enables weekly SSD trim
- Lowers swappiness on PCs with about 8 GB of RAM or more

## Warning

Preview before using `--yes`, as it removes packages without asking. `--undo` restores settings only, not deleted files or packages. This is an early version, so back up important data first.
