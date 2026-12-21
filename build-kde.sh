#!/bin/sh
# Builds bluez-qt (with a small FreeBSD patch) and bluedevil, installs them to
# /usr/local. Run as root from the repository directory.
#
# The versions must match your installed KDE. By default they are taken from
# pkg; override with KF_VER=6.32.0 PLASMA_VER=6.8.3 sh build-kde.sh
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-/tmp/bluezd-build}
KF_VER=${KF_VER:-$(pkg query %v kf6-kcoreaddons | sed 's/_.*//')}
PLASMA_VER=${PLASMA_VER:-$(pkg query %v plasma6-plasma-workspace | sed 's/_.*//')}
KF_SHORT=${KF_VER%.*}
JOBS=${JOBS:-$(sysctl -n hw.ncpu)}

echo "KDE Frameworks $KF_VER, Plasma $PLASMA_VER, work dir $WORK"
pkg install -y cmake ninja pkgconf kf6-extra-cmake-modules
mkdir -p "$WORK"; cd "$WORK"
fetch_kde() { [ -f "$2" ] || fetch "https://download.kde.org/stable/$1/$2"; tar xf "$2"; }
build() {
	d=$1; shift
	cmake -S "$d" -B "$d/build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
	    -DCMAKE_INSTALL_PREFIX=/usr/local -DBUILD_TESTING=OFF \
	    -DKF_IGNORE_PLATFORM_CHECK=ON "$@"
	idprio 31 ninja -C "$d/build" -j "$JOBS"
	ninja -C "$d/build" install
}

# bluez-qt: rfkill is Linux-only; on FreeBSD skip it and report the radio as unblocked
fetch_kde frameworks/$KF_SHORT bluez-qt-$KF_VER.tar.xz
(cd bluez-qt-$KF_VER && patch -N -p0 < "$REPO/patches/bluez-qt-rfkill.patch" || true)
build bluez-qt-$KF_VER

# bluedevil (the tray applet, pairing wizard and System Settings page), unmodified
fetch_kde plasma/$PLASMA_VER bluedevil-$PLASMA_VER.tar.xz
build bluedevil-$PLASMA_VER
ldconfig -m /usr/local/lib
update-mime-database /usr/local/share/mime >/dev/null 2>&1 || true
echo "Done. Now run: sh install.sh"
