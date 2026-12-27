# The Surveyance

Design canon and placements for the rice. Displayed strings live in `theme/lore.toml`. Outside this file, lore words appear only in `theme/lore.toml`, the emblem and logo art, the Arch-only outputs rendered from them, and the validator's `LORE_TERMS` (`theme/checks.py`). Everything else uses technical names.

## Rules

0. **Every displayed string names a real event whose meaning matches.** No random lore, no ambient slogans. Rare text fires on rare real events.
1. **The dotfiles stay technical.** Package names, paths, files and keys keep real names. The world lives only in display strings and the emblem.
2. **One source for displayed strings:** `theme/lore.toml`. This file holds the canon and the reserve.
3. **Lore only in Arch-only targets.** WSL gets nothing.
4. **The world at the thresholds:** boot, login, lock, leaving, notices, rare events. No lore text in the working UI (editor, prompt, launcher, the bar during work). The emblem without text may serve as a status mark there, because what it shows is real state.
5. **Restraint.** One well-placed sentence beats ten. Never explain.

## Public record

The Surveyance is the national mapping agency. After a calibration fault some years ago, certain areas were marked as survey gaps and closed to the public for safety reasons. The situation is under control.

<details>
<summary>Clearance: staff</summary>

One night, every traverse in the network failed to close. All of them, by the same angle. Internally this is called the Reprojection. Officially, nothing happened.

Since then there are survey gaps, officially *local discontinuities*: places where space does not connect as it should. They are registered like any other feature.

- **Points:** a step on a staircase, a square metre of pavement.
- **Lines:** a few hundred metres of road, a fence, a corridor. You can walk along one, not across it.
- **Polygons:** a field, half an office floor.

A gap follows no walls, only its own geometry. Inside a gap, things are adjacent that are not near. The agency speaks of registration, not closure: what is mapped is kept. Gaps are a work environment matter, with signage, routines and Form LD-7. People have gone into them. Most do not come back.

**Linework Refinement.** Refiners receive linework with no datum, no sheet number and no legend, and make it correct. No one can say what correct means, but everyone knows it when they see it. Some vertices are wrong; you can feel it. They are removed, the line is smoothed, and it is sent on. Lines that cannot be resolved are sent to 0°N 0°E, Null Island: a coordinate that appears in every dataset and on no map.

**The floor.** Phosphor screens inside. Sodium light outside the windows, though no refiner has confirmed what is outside. At night, Dispatch's routing systems calculate paths between points that keep moving: always the cheapest route, never the one requested. Only the active is lit. Everything else is visited, or waiting.

**The emblem.** It was once a complete triangle. Since the Reprojection, its capstone stands severed above a gap, and the dish in the base watches it. The agency shows the complete triangle to the public and the severed one to staff. It reads its emblem as "the foundation keeps watch over what was severed".

**Departments.** Shown only as the sender of real system notices.

| Department | In the system |
|---|---|
| Linework Refinement (LWR) | This machine |
| Internal Circulars | System notices (mako) |
| Dispatch | fuzzel; the routing systems |
| Telemetry and Wellness | btop; health notices |
| Records and Retention | Yazi; snapshots; closed sheets |
| Chain of Custody | git / Neogit |
| External Correspondence | Firefox |

</details>

<details>
<summary>Clearance: floor (unverified)</summary>

A few have come back. Their hearts are on the right. They eat in a separate canteen. Objects come back too: screws that only turn the wrong way. They are called recovered staff, and they work on another floor. Nobody asks on what.

</details>

<details>
<summary>Clearance: restricted</summary>

The linework is the edges of the survey gaps. Every refined line is a boundary that holds. A vertex that feels wrong is where the boundary was about to give.

Generalisation removes vertices. Lines should get shorter. Every quarter, delivered length goes up.

A unit called Strategic Extents appears in budgets, but not in the floor plan.

</details>

<details>
<summary>Cartographer's notes (never displayed)</summary>

- **The Reprojection was a rotation.** A systematic angular misclosure across a whole network is what a rotation produces, and a datum transformation (Helmert) carries rotation parameters. The returned are rotated. Never connect the two in text.
- **The severed capstone did not move.** The gap in the emblem is a line gap: you can move along it, never across it, so the contact the dish reaches for is the one thing that cannot happen. What was severed is never named.
- **Growth despite simplification is the tell.** Shown only as a number, never as "the gaps are spreading". The quarterly figure is the total length of registered gap boundaries: in the restricted tier, that *is* the linework.
- **Strategic Extents wants the boundaries to fail.** Shown only as "No action required."
- **"Never the one requested" is literal.** When a request cannot be reached, the router delivers to the cheapest reachable point. The request stays on the sheet, unserved.
- **The routing sheet is a mirrored city with no names.** Familiar but wrong, like the returned. The linework has no datum, so nothing is labelled.
- **Rerouting is public.** Routing around closed areas is what the public record says the agency does, so the replay may run on the public lock screen.
- **Sheets close.** When the station is enclosed, the sheet is closed and retained, and the station is reassigned to the adjacent sheet. The refiner is moved, not rescued.
- **Folded gaps (later).** Rarely, a polygon gap holds adjacency without distance. The router uses it because it is cheapest, and its search spreads in a circle instead of heading towards the target.
- **The sheet's four corners all read 0°00′N 0°00′E.** Zero extent, on Null Island. Never explained.
- **"Please confirm orientation"** means both onboarding and handedness. It is the only displayed reference to chirality.

</details>

## Placements

| Placement | What appears | Real event / meaning | Files | Status |
|---|---|---|---|---|
| Emblem: before and after login | Before login (Limine, greeter, lock screen): the `whole` emblem, a complete triangle. After login (fastfetch; later the map-sheet collar): the `split` emblem, capstone above a gap, base with a dish and a point, with the lines THE SURVEYANCE and LINEWORK REFINEMENT | The original for the public; the severed for staff | `whole`: `system-arch/emblem/emblem-whole-{engraved,solid}.svg`, `hyprlock/.config/hypr/emblem-whole.png`, `system-arch/issue/issue-compact-whole{,-agetty}.txt`. `split`: `fastfetch/.config/fastfetch/{logo,logo-compact}.txt`, `system-arch/emblem/emblem-split-{engraved,solid}{,-two-tone}.svg`, `system-arch/emblem/emblem-split-{16,24,32,48}.svg`, `system-arch/issue/issue-compact-split{,-agetty}.txt` | fastfetch wired (Arch only; when it shows is set by `FASTFETCH_GREETING` in `env-arch/.config/zsh/env.zsh`). Greeter and lock screen: see their rows. Limine image: planned. Collar: stage 2 |
| Waybar | The split emblem whose point shows the system's state (nominal, updates, attention, critical) | The foundation keeps watch; the point is what it sees | `waybar/.config/waybar/status/emblem-bar-{nominal,updates,attention,critical}.svg`, `waybar/.config/waybar/scripts/status.py` | Active after enabling the units (`status-fetch.timer`, `status-pacman.path`) |
| Limine | THE SURVEYANCE | Choosing a boot path | `theme/templates/limine-theme.conf`, `system-arch/limine/theme.conf` | Installed by hand (`system-arch/INSTALL.md`, part 3). The branding line only; the entry strings are in the reserve |
| Greeter | Whole emblem / THE SURVEYANCE / Datum unknown | Logging in, before identity. No department: before login is the public side | `theme/templates/issue-compact-whole.txt`, `system-arch/issue/issue-compact-whole-agetty.txt` | Installed by hand as `/etc/issue` (`system-arch/INSTALL.md`, part 4). The text consoles show it too |
| Lock screen | Whole emblem / *Station unattended.* / *Closure error.* | Locking / failed auth | `theme/templates/hyprlock.conf`, `hyprlock/.config/hypr/{hyprlock.conf,emblem-whole.png,lock.sh}` | Built; active once the package is stowed and the niri callers use `lock.sh` |
| Render notification | Line delivered: *The boundary holds.* / No discrepancies / Closure error + the real error | Mod+Shift+T | `theme/__main__.py` (`notify_render`, `notify_not_rendered`) | Active |
| Rerouting wallpaper | Mirrored, unlabelled road network in a sheet collar: blank sheet and datum fields, mirrored N, corners at 0°00′N 0°00′E, the split emblem as the agency's mark, OSM source credit | One gap registered per night of use | — | Stage 2 |
| Rerouting lock replay | *Topology exception. Rerouting.* / *Request unreachable.* | Nights the route was severed / the request failed; nothing on quiet nights | — | Stage 2 |
| Sheet closure | Internal Circulars: *Sheet closed. Station reassigned.* | The station is enclosed | — | Stage 2 |
| Power menu prompt | *Close your traverse before you leave.* | Leaving | — | Planned |
| Quarterly circular | Strategic Extents: *Delivered length +N% over previous quarter. No action required.* | First session of a quarter; N from total registered gap boundary length | — | Planned, after stage 2 |
| Absence notice | Telemetry and Wellness: *Extended absence recorded. Please confirm orientation.* | First session after more than 14 days away | — | Planned |
| Failed units | Topology exception + unit names | `systemctl --failed` returns units at startup (later: also opens a line gap across the route) | — | Optional |

## Reserve (approved, not placed)

In `theme/lore.toml`, but not placed: `boot.entry` (Linework Refinement) and `boot.entry_comment` (*Keep to the surveyed path.*). The boot entry's name is how limine-snapper-sync finds the system, and that tool writes comments of its own.

- What is mapped is kept.
- Every vertex in its place.
- Ground truth is everyone's responsibility.
- Report all discontinuities. Do not measure them.
- If the line feels wrong, it is.
- Do not cross unmapped ground.
- Remain at your station.
- A smooth line is a safe line.
- Refine. Deliver. Do not follow.
