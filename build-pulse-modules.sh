#!/bin/sh
# Builds and installs the two PulseAudio modules in pulse/.  They use
# PulseAudio's internal headers, so its source is needed (nothing of it is
# built): sh build-pulse-modules.sh [unpacked pulseaudio-X.Y directory]
# Run it again after an upgrade of PulseAudio to another version.
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
V=$(pkg query %v pulseaudio | sed 's/[_,].*//')
[ -n "$V" ] || { echo "pulseaudio is not installed"; exit 1; }
PA=$1
if [ -z "$PA" ]; then
	[ -d /usr/ports/audio/pulseaudio ] || { echo "no ports tree; give the source directory of PulseAudio $V"; exit 1; }
	make -C /usr/ports/audio/pulseaudio extract
	PA=$(make -C /usr/ports/audio/pulseaudio -V WRKSRC)
fi
[ -f "$PA/src/pulsecore/module.h" ] || { echo "$PA is not PulseAudio's source"; exit 1; }
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
# what the headers want to know, instead of running PulseAudio's configure
cat > "$T/config.h" <<EOF
#define PACKAGE "pulseaudio"
#define PACKAGE_VERSION "$V"
#define PACKAGE_NAME "pulseaudio"
#define HAVE_PTHREAD 1
#define HAVE_ATOMIC_BUILTINS 1
#define HAVE_FAST_64BIT_OPERATIONS 1
#define OS_IS_FREEBSD 1
EOF
M=$DESTDIR/usr/local/lib/pulseaudio/modules
install -d "$M"
cd "$REPO"
for m in module-keep-app-device module-software-volume; do
	cc -shared -fPIC -O2 -I"$T" -I"$PA/src" -I/usr/local/include -o "$T/$m.so" "pulse/$m.c" \
	    -L/usr/local/lib/pulseaudio -L/usr/local/lib "-lpulsecore-$V" "-lpulsecommon-$V" -lpulse \
	    -Wl,-rpath,/usr/local/lib/pulseaudio
	install -m 755 "$T/$m.so" "$M/$m.so"
done
echo "Installed. They are loaded at the next login."
