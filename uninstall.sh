#!/bin/sh
# Removes bluezd and goes back to hcsecd. bluez-qt/bluedevil stay installed.
REPO=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
service bluezd onestop 2>/dev/null
sysrc bluezd_enable=NO hcsecd_enable=YES
service hcsecd start
rm -f /usr/local/libexec/bluezd /usr/local/bin/bluez-pulse /usr/local/bin/bt-audio \
      /usr/local/etc/rc.d/bluezd /usr/local/etc/dbus-1/system.d/org.bluez.conf \
      /usr/local/etc/xdg/autostart/bluez-pulse.desktop /usr/local/libexec/bluez-obexd \
      /usr/local/share/dbus-1/services/org.bluez.obex.service \
      /usr/local/etc/pulse/default.pa.d/bluezd.pa /usr/local/etc/pulse/daemon.conf.d/bluezd-quality.conf \
      /usr/local/lib/pulseaudio/modules/module-keep-app-device.so \
      /usr/local/lib/pulseaudio/modules/module-software-volume.so
dbus-send --system --type=method_call --dest=org.freedesktop.DBus / org.freedesktop.DBus.ReloadConfig
echo "Removed. Pairings made with bluezd are kept in /var/db/bluezd."
