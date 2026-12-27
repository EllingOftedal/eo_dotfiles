#!/usr/bin/env bash
# Lock the screen with hyprlock and return once the session is locked.
#
# Every caller uses this script: the niri bind and swayidle. hyprlock has no option to go
# to the background or to say that it has locked, so it is started detached and logind is
# asked instead: niri sets the session's LockedHint when the lock is active. swayidle -w
# therefore lets the machine sleep only behind a locked screen.
#
# Exit status: 0 when locked (or hyprlock was already running), else that of swaylock,
# the fallback when hyprlock ends early or does not lock in time.

# 40 x 100 ms. logind waits 5 s for a sleep delay (InhibitDelayMaxSec), so this leaves
# the fallback a little time.
readonly ATTEMPTS=40
readonly INTERVAL=0.1

if pidof hyprlock >/dev/null; then
    exit 0
fi

# niri passes on XDG_SESSION_ID. Without it, take the user's graphical session.
session=${XDG_SESSION_ID:-}
if [[ -z $session ]]; then
    session=$(loginctl show-user "$UID" -p Display --value 2>/dev/null)
fi

setsid hyprlock --no-fade-in --immediate-render </dev/null >/dev/null 2>&1 &
locker=$!

for ((attempt = 0; attempt < ATTEMPTS; attempt++)); do
    kill -0 "$locker" 2>/dev/null || break
    if [[ -n $session && $(loginctl show-session "$session" -p LockedHint --value 2>/dev/null) == yes ]]; then
        exit 0
    fi
    sleep "$INTERVAL"
done

exec swaylock -f
