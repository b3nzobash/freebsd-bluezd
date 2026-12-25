#!/bin/sh
# Installs bluezd, bluez-obexd, bluez-pulse and bt-audio, switches from hcsecd
# to bluezd.
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "run as root"; exit 1; }
pkg install -y python312 py312-dbus py312-pygobject
# pkg install can upgrade python312 without the libraries it was built
# against (e.g. expat); then "import dbus" fails and the daemon crash-loops
PYCHECK='import dbus, dbus.service, dbus.mainloop.glib, xml.parsers.expat; from gi.repository import GLib'
if ! /usr/local/bin/python3.12 -I -c "$PYCHECK" 2>/dev/null; then
	/usr/local/bin/python3.12 -I -c "$PYCHECK" 2>&1 | tail -1
	echo "ERROR: Python modules don't load, probably a partial package upgrade."
	echo "Run 'pkg upgrade', then run this script again."
	exit 1
fi
# virtual_oss is in base since FreeBSD 15.0; only the Bluetooth backend is a package
command -v virtual_oss >/dev/null || { echo "virtual_oss not found (needs FreeBSD 15+)"; exit 1; }
pkg install -y virtual_oss_bluetooth || echo "WARNING: virtual_oss_bluetooth not installed, bt-audio will not work"

install -m 555 "$REPO/bluezd" /usr/local/libexec/bluezd
install -m 555 "$REPO/bluez-obexd" /usr/local/libexec/bluez-obexd
install -m 555 "$REPO/bluez-pulse" /usr/local/bin/bluez-pulse
install -m 555 "$REPO/bt-audio" /usr/local/bin/bt-audio
install -m 555 "$REPO/rc.d/bluezd" /usr/local/etc/rc.d/bluezd
install -d /usr/local/etc/dbus-1/system.d /usr/local/etc/xdg/autostart /usr/local/share/dbus-1/services \
    /usr/local/etc/pulse/default.pa.d /usr/local/etc/pulse/daemon.conf.d
install -m 644 "$REPO/dbus/org.bluez.conf" /usr/local/etc/dbus-1/system.d/
install -m 644 "$REPO/autostart/bluez-pulse.desktop" /usr/local/etc/xdg/autostart/
install -m 644 "$REPO/dbus/org.bluez.obex.service" /usr/local/share/dbus-1/services/
install -m 644 "$REPO/pulse/bluezd.pa" /usr/local/etc/pulse/default.pa.d/
install -m 644 "$REPO/pulse/bluezd-quality.conf" /usr/local/etc/pulse/daemon.conf.d/
dbus-send --system --type=method_call --dest=org.freedesktop.DBus / org.freedesktop.DBus.ReloadConfig

cp -p /etc/rc.conf /etc/rc.conf.bak-bluezd
sysrc hcsecd_enable=NO bluezd_enable=YES sdpd_enable=YES
service hcsecd onestop >/dev/null 2>&1 || true
service sdpd onestart >/dev/null 2>&1 || true
service bluezd start
# bluezd claims org.bluez only after probing the adapter: wait for it
has_name() {
	dbus-send --system --print-reply --dest=org.freedesktop.DBus / \
	    org.freedesktop.DBus.NameHasOwner string:org.bluez 2>/dev/null | grep -q 'boolean true'
}
i=0
while ! has_name && [ $i -lt 20 ]; do sleep 1; i=$((i + 1)); done
if ! has_name; then
	echo "WARNING: bluezd did not register org.bluez after 20s, see: grep bluezd /var/log/messages"
elif ! dbus-send --system --print-reply --dest=org.bluez /org/bluez/hci0 \
    org.freedesktop.DBus.Properties.Get string:org.bluez.Adapter1 string:Address 2>/dev/null | tail -1; then
	echo "bluezd is running, but no Bluetooth adapter (hci0) yet: check ng_ubt / ubt0hci"
fi
echo
[ -x /usr/local/libexec/bluezd-le/hcsecd ] ||
	echo "No Bluetooth Low Energy: run rebuild.sh of freebsd-ax201-bluetooth for it."
echo "Done. Log out and back in to KDE, the Bluetooth icon should appear in the tray."
echo "Log: grep bluezd /var/log/messages      Undo: sh uninstall.sh"
