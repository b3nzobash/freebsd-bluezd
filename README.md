# bluezd: KDE Bluetooth on FreeBSD

`bluezd` is a daemon that implements the BlueZ D-Bus API (`org.bluez`) on top
of FreeBSD's own Bluetooth stack (netgraph). With it, KDE Plasma's Bluetooth
applet (Bluedevil), the pairing wizard and the System Settings page work on
FreeBSD, and every Bluetooth headset or speaker shows up as its own audio
device, like on Linux.

BlueZ is Linux-only. Bluedevil doesn't talk to the Bluetooth chip itself, it
only talks to BlueZ over D-Bus, so `bluezd` answers in its place and talks to
the chip through FreeBSD's raw HCI socket (`ubt0hci`).

**Status:** I use it every day with my headphones, but it's a personal
project, not polished software. Don't expect everything to be perfect.

What it does:

- scan, pair, connect, disconnect, forget, from the applet or `bt-audio`
- remembers pairings itself (replaces `hcsecd`; imports `/var/db/hcsecd.keys`
  on first start)
- audio: every connected headset gets its own `virtual_oss` instance
  (`/dev/dsp.<name>`), and `bluez-pulse` turns it into a separate PulseAudio
  output, so you switch between speakers and headphones in the KDE volume
  applet
- headset mic (HFP): when an app records from the headset, it switches to
  headset mode automatically, and back to music mode (A2DP) after. **Needs the
  kernel patches** from [freebsd-ax201-bluetooth](https://github.com/b3nzobash/freebsd-ax201-bluetooth).

Limits: classic Bluetooth only (no Bluetooth LE), one adapter, legacy PIN
pairing only (no "confirm the number" pairing yet). Works well with headsets
and speakers; keyboards, mice and phones are untested.

Tested on FreeBSD 15.1, KDE Plasma 6.8, Intel AX201, Logitech G435 headset.

## Requirements

- Bluetooth that works at the FreeBSD level: `hccontrol -n ubt0hci
  read_bd_addr` prints an address. For Intel chips you need `iwmbt-firmware`;
  for the AX201 you also need the patch in
  [freebsd-ax201-bluetooth](https://github.com/b3nzobash/freebsd-ax201-bluetooth).
- KDE Plasma 6 with PulseAudio from pkg

## Install

FreeBSD packages don't include Bluedevil, so it has to be built from source:

```sh
git clone https://github.com/b3nzobash/freebsd-bluezd && cd freebsd-bluezd
sudo sh build-kde.sh   # bluez-qt (patched) + bluedevil
sudo sh install.sh     # bluezd + bluez-pulse + bt-audio, hcsecd -> bluezd
```

Log out and back in. To undo: `sudo sh uninstall.sh`.

Device names for the audio devices come from `/etc/bluetooth/hosts`
(e.g. `66:91:66:aa:bb:cc  headset`), otherwise from the address. Keep them
short: `virtual_oss` device names are limited to 26 characters.

## Volume sliders (optional PulseAudio patch)

The FreeBSD PulseAudio port's `module-oss` always uses hardware volume, which
doesn't exist on these virtual devices, so the volume sliders for Bluetooth
devices do nothing. `patches/pulseaudio-module-oss-swvol.patch` makes it use
software volume when there is no mixer, and fixes small gaps in the sound
(which showed up for example in Discord screen sharing). Apply it on top of
the port:

```sh
cp patches/pulseaudio-module-oss-swvol.patch \
   /usr/ports/audio/pulseaudio/files/patch-zz-module-oss-swvol
cd /usr/ports/audio/pulseaudio && make reinstall clean
```

`pkg upgrade` will overwrite it with the stock version again.

## Command line

```
bt-audio                     list devices and their state
bt-audio scan [sec]          search for nearby devices
bt-audio pair ADDR           pair (PIN 0000)
bt-audio on|off ADDR|name    connect / disconnect
bt-audio headset ADDR|name   headset mode (HFP: audio + microphone)
bt-audio music ADDR|name     music mode (A2DP)
bt-audio forget ADDR|name    forget the device
```

## Debugging

```sh
grep bluezd /var/log/messages
service bluezd stop; /usr/local/libexec/bluezd -d   # foreground, debug output
```

## See also

[freebsd-nmd](https://github.com/b3nzobash/freebsd-nmd): the same idea for the network applet
(NetworkManager).

## License

BSD-2-Clause (see `LICENSE`). The files in `patches/` modify bluez-qt and
PulseAudio, which are LGPL-2.1-or-later, so those changes are under the same
license as the code they patch.
