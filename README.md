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
- pairing with a PIN or with "compare the numbers" (Simple Pairing); headsets
  that want the usual PIN 0000 get it without a question
- files: send to a phone, receive from it (KDE asks first), browse it
  (`bluez-obexd`, the `org.bluez.obex` service)
- battery level of headsets, and of Low Energy keyboards and mice
- keyboards and mice, classic (through `bthidd`) and Bluetooth LE
- remembers pairings itself (replaces `hcsecd`; imports `/var/db/hcsecd.keys`
  on first start)
- audio: every connected headset gets its own `virtual_oss` instance
  (`/dev/dsp.<name>`), and `bluez-pulse` turns it into a separate PulseAudio
  output, so you switch between speakers and headphones in the KDE volume
  applet
- headset mic (HFP): when an app records from the headset, it switches to
  headset mode automatically, and back to music mode (A2DP) after. **Needs the
  kernel patches** from [freebsd-ax201-bluetooth](https://github.com/b3nzobash/freebsd-ax201-bluetooth).

Files, the microphone and Bluetooth LE **need the kernel patches and programs**
from [freebsd-ax201-bluetooth](https://github.com/b3nzobash/freebsd-ax201-bluetooth);
they are not specific to the AX201.

Limits: one adapter; no LE devices that keep changing their address; the PC is
not a speaker or a hands-free for the phone. Used daily with a headset and an
Android phone; keyboards and mice are only tested in simulation so far.

Tested on FreeBSD 15.2, KDE Plasma 6.8, Intel AX201, Logitech G435 headset.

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

## Sound that behaves (optional PulseAudio modules)

Two small modules in `pulse/`:

- `module-keep-app-device`: a program that chose a device itself (Discord's
  own input/output settings) stays on it when you change the default device in
  KDE.
- `module-software-volume`: software volume for OSS devices. `module-oss` turns
  two controls of the sound card at once, both in decibels, so 50% is next to
  silence and more than 100% is impossible.

```sh
sudo sh build-pulse-modules.sh      # needs the ports tree, or give it PulseAudio's source
```

With the second one the patch above is not needed for the volume sliders.

## Tests

They run on a private bus with a simulated controller, without touching the
real system:

```sh
dbus-run-session -- python3.12 -I tests/bluezd.py bluezd
dbus-run-session -- python3.12 -I tests/obex.py bluez-obexd
```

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

## Credits and license

`bluezd`, `bluez-obexd`, `bluez-pulse`, `bt-audio` and the scripts were written
for this project: BSD-2-Clause (see `LICENSE`). They implement the D-Bus
interfaces of [BlueZ](http://www.bluez.org/), but contain none of its code.

LGPL-2.1-or-later (`licenses/LGPL-2.1.txt`): the modules in `pulse/`, which
are built against PulseAudio's internal headers, and the files in `patches/`,
which modify bluez-qt (KDE) and PulseAudio.

Not included, but used at run time: Bluedevil and BluezQt by the KDE
community, and for Bluetooth LE the programs of
[fbsd-ble](https://github.com/njohncock/fbsd-ble) (BSD-2-Clause) as built by
freebsd-ax201-bluetooth.
