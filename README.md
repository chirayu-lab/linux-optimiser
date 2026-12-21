# Linux Optimiser

Cleans up and tunes a Linux PC. Supports apt, dnf, pacman and zypper (cleanup only). Needs Python 3.8+, no extra packages.

```bash
git clone https://github.com/YOUR_USERNAME/linux-optimiser.git
cd linux-optimiser
sudo python3 optimiser.py                 # menu
python3 optimiser.py --preview            # preview, changes nothing
python3 optimiser.py --startup            # list startup programs
sudo python3 optimiser.py --apply         # asks before each step
sudo python3 optimiser.py --apply --yes   # fully automatic
sudo python3 optimiser.py --undo          # restore changed settings
```

`--undo` restores settings only. Deleted files and removed packages are not brought back.
`--yes` removes packages without asking, so preview first.
