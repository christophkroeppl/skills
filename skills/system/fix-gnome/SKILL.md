---
name: fix-gnome
description: Restart or unblock a frozen, glitching or error-looping GNOME Shell without losing the desktop session. Use when the user says GNOME, the desktop, the top bar or the shell is stuck, frozen, slow or broken, or asks to restart GNOME.
---

# Fix GNOME

On X11, systemd owns the shell and has `Restart=always`: kill its main PID and systemd starts a fresh one while open windows survive. On Wayland the shell **is** the session, so killing it logs the user out.

## Never

- `gnome-shell --replace`: starts a second shell that takes the `org.gnome.Shell` D-Bus name while the old one stays, stuck.
- `systemctl --user restart org.gnome.Shell@x11.service`: refused (`RefuseManualStop`).
- `killall gnome-shell`, or restarting `gdm`, `gnome-session` or `user@<uid>`: can end the session.
- Repeated kills: 3 starts within 15 s trips the start limit and shows the "session failed" screen.

## 1. Diagnose

Run as the desktop user. Over SSH, first `export XDG_RUNTIME_DIR=/run/user/$(id -u) DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus`.

```bash
systemctl --user list-units 'org.gnome.Shell@*' --no-legend --plain
U=org.gnome.Shell@x11.service
systemctl --user show $U -p MainPID -p ActiveState -p NRestarts -p Restart
ps -o pid,stat,etime,pcpu,wchan:24,cmd -C gnome-shell
gdbus call --session --timeout 5 -d org.gnome.Shell -o /org/gnome/Shell \
  -m org.freedesktop.DBus.Properties.Get org.gnome.Shell ShellVersion
journalctl --user -u $U --since -15min --no-pager | tail -40
systemd-cgls --user-unit $U --no-pager
```

- The unit is `@wayland`: **stop**. Offer to disable a faulty extension; restarting means logging out, which is the user's call.
- `gdbus` times out: the shell is hung. It answers: the shell is alive, so look for one bad extension or app before restarting.
- A `gnome-shell` other than `MainPID`: a stray, usually from `--replace`.
- Processes besides the shell in the cgroup die with it (e.g. the mount of an AppImage launched from the shell). Warn the user if one matters, especially the terminal you run in.

## 2. Restart (X11 only)

If the shell still responds, the user can press `Alt+F2`, type `r`, Enter. Otherwise:

```bash
U=org.gnome.Shell@x11.service
OLD=$(systemctl --user show $U -p MainPID --value)
RESTART=$(systemctl --user show $U -p Restart --value)
if [ "$RESTART" = always ] && [ "$OLD" -gt 0 ]; then
  for p in $(pgrep -u "$(id -u)" -x gnome-shell); do
    [ "$p" = "$OLD" ] || kill -9 "$p"
  done
  kill "$OLD"
  timeout 5 tail --pid="$OLD" -f /dev/null || kill -9 "$OLD"
  sleep 6
else
  echo "not safe to kill: Restart=$RESTART MainPID=$OLD"
fi
```

## 3. Verify

Rerun the diagnosis. Fixed means one `gnome-shell` process, a new `MainPID` that matches it, `ActiveState=active`, `gdbus` answers, and the journal no longer loops. Then ask the user whether the desktop looks right.

## If it comes back

Find the extension named in the `JS ERROR` or stack traces, then `gnome-extensions disable <uuid>` (reversible with `enable`). A logged error alone is not proof: disable one, restart once, compare.

Report what was wrong before you acted separately from anything you caused.
