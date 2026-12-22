# LORE

Where the lore appears on the desktop and what it means there. Everything else in this repository uses technical names only; the words below stay in this file, in the logo art and in one constant of the validator (`theme/checks.py`).

## Placements

| Placement | What appears | Lore meaning | Files | Status |
|---|---|---|---|---|
| Emblem: before and after login | Before login (Limine, greeter, lock screen): the `whole` emblem, a complete triangle. After login (fastfetch in the first terminal of a session; later the map-sheet collar): the `split` emblem, capstone above a gap, base with a dish and a point, with the lines THE SURVEYANCE and LINEWORK REFINEMENT | The original before login; the severed after login | `whole`: `system-arch/emblem/emblem-whole-{engraved,solid}.svg`, `system-arch/issue/issue-compact-whole{,-agetty}.txt`. `split`: `fastfetch/.config/fastfetch/{logo,logo-compact}.txt`, `system-arch/emblem/emblem-split-{engraved,solid}{,-two-tone}.svg`, `system-arch/emblem/emblem-split-{16,24,32,48}.svg`, `system-arch/issue/issue-compact-split{,-agetty}.txt` | `whole`: generated; Limine, greeter and lock screen planned, not wired. `split`: fastfetch wired (Arch only); map-sheet collar later |
| Waybar | The split emblem whose point shows the system's state (nominal, updates, attention, critical) | The foundation keeps watch; the point is what it sees | `waybar/.config/waybar/status/emblem-bar-{nominal,updates,attention,critical}.svg`, `waybar/.config/waybar/scripts/status.py` | Active after enabling the units (`status-fetch.timer`, `status-pacman.path`) |
