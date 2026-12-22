#!/bin/sh
# Installs bluezd, bluez-pulse and bt-audio, switches from hcsecd to bluezd.
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
pkg install -y python312 py312-dbus py312-pygobject
# virtual_oss is in base since FreeBSD 15.0; only the Bluetooth backend is a package
command -v virtual_oss >/dev/null || { echo "virtual_oss not found (needs FreeBSD 15+)"; exit 1; }
pkg install -y virtual_oss_bluetooth || echo "WARNING: virtual_oss_bluetooth not installed, bt-audio will not work"

install -m 555 "$REPO/bluezd" /usr/local/libexec/bluezd
install -m 555 "$REPO/bluez-pulse" /usr/local/bin/bluez-pulse
install -m 555 "$REPO/bt-audio" /usr/local/bin/bt-audio
install -m 555 "$REPO/rc.d/bluezd" /usr/local/etc/rc.d/bluezd
install -d /usr/local/etc/dbus-1/system.d /usr/local/etc/xdg/autostart
install -m 644 "$REPO/dbus/org.bluez.conf" /usr/local/etc/dbus-1/system.d/
install -m 644 "$REPO/autostart/bluez-pulse.desktop" /usr/local/etc/xdg/autostart/
dbus-send --system --type=method_call --dest=org.freedesktop.DBus / org.freedesktop.DBus.ReloadConfig

cp -p /etc/rc.conf /etc/rc.conf.bak-bluezd
sysrc hcsecd_enable=NO bluezd_enable=YES sdpd_enable=YES
service hcsecd onestop >/dev/null 2>&1 || true
service sdpd onestart >/dev/null 2>&1 || true
service bluezd start
sleep 3
dbus-send --system --print-reply --dest=org.bluez /org/bluez/hci0 \
    org.freedesktop.DBus.Properties.Get string:org.bluez.Adapter1 string:Address | tail -1
echo
echo "Done. Log out and back in to KDE, the Bluetooth icon should appear in the tray."
echo "Log: grep bluezd /var/log/messages      Undo: sh uninstall.sh"
