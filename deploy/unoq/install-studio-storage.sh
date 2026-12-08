#!/bin/sh
set -eu

config=/etc/robot
active="$config/studio-data"
install -d -m 02770 -o root -g arduino "$active"
staging=$(mktemp -d "$config/.studio-storage.XXXXXX")
trap 'rm -f -- "$staging"/*; rmdir -- "$staging"' EXIT

for name in imu-accel.json imu-gyro-fixed.json unoq-fan.json; do
    legacy="$config/$name"
    file="$active/$name"
    if [ -L "$legacy" ]; then
        [ "$(readlink -- "$legacy")" = "$file" ]
        continue
    fi
    if [ -e "$legacy" ]; then
        [ -f "$legacy" ]
        if [ -e "$file" ] || [ -L "$file" ]; then
            [ ! -L "$file" ] && cmp -s -- "$legacy" "$file"
        else
            install -m 0644 -o root -g arduino "$legacy" "$staging/$name.data"
            mv -T -- "$staging/$name.data" "$file"
        fi
    fi
    ln -s -- "$file" "$staging/$name"
    mv -T -- "$staging/$name" "$legacy"
done
