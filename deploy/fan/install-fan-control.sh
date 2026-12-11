#!/bin/sh
set -eu

board=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$board/../.." && pwd)
config=/etc/robot

if [ "$(id -u)" -ne 0 ] || [ "$root" != /home/wonderduck/wonderduck ]; then
    echo "Run as root from /home/wonderduck/wonderduck/deploy/fan." >&2
    exit 1
fi

case "${1:-}" in
    rk3566-exp-v1.1)
        hardware=$board/rk3566-exp-v1.1.json
        unit=$board/wonderduck-fan-rk3566.service
        group=robot
        ;;
    rk3566-exp-v1.1-pin12)
        hardware=$board/rk3566-exp-v1.1-pin12.json
        unit=$board/wonderduck-fan-rk3566.service
        group=robot
        ;;
    unoq-exp-b)
        hardware=$board/unoq-exp-b.json
        unit=$board/wonderduck-fan-unoq.service
        group=arduino
        ;;
    *)
        echo "Usage: $0 rk3566-exp-v1.1|rk3566-exp-v1.1-pin12|unoq-exp-b" >&2
        echo "RK3566 EXP V1.0 pin 16 is grounded and must not use this controller." >&2
        exit 2
        ;;
esac

python3 -B "$root/scripts/fan_control.py" --config "$hardware" --check-hardware

install -d -m 02770 -o root -g "$group" "$config/studio-data"
install -m 0644 "$hardware" "$config/fan-control.json"

settings="$config/studio-data/fan.json"
if [ ! -e "$settings" ]; then
    migrated=false
    if [ "${1:-}" = unoq-exp-b ]; then
        for legacy in "$config/unoq-fan.json" "$config/studio-data/unoq-fan.json"; do
            if [ -f "$legacy" ]; then
                install -m 0664 -o root -g "$group" "$legacy" "$settings"
                migrated=true
                break
            fi
        done
    fi
    if [ "$migrated" = false ]; then
        umask 002
        printf '{\n  "always_on": false,\n  "threshold_c": 75\n}\n' > "$settings"
    fi
fi
chown root:"$group" "$settings"
chmod 0664 "$settings"

install -m 0644 "$unit" /etc/systemd/system/wonderduck-fan.service
systemctl disable --now wonderduck-unoq-exp-b-fan.service >/dev/null 2>&1 || true
systemctl daemon-reload
systemctl enable --now wonderduck-fan.service
