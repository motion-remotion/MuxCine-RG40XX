#!/bin/sh
# HELP: MuxCine Media Frontend
# ICON: video
# GRID: MuxCine

. /opt/muos/script/var/func.sh

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_FILE="$APP_DIR/muxcine.log"

exec > "$LOG_FILE" 2>&1
echo "=== MuxCine Launch $(date) ==="

APP_BIN="python3"
SETUP_APP "$APP_BIN" ""
SETUP_SDL_ENVIRONMENT

if ! grep -q "nameserver" /etc/resolv.conf 2>/dev/null; then
    echo "nameserver 1.1.1.1" >> /etc/resolv.conf
    echo "nameserver 8.8.8.8" >> /etc/resolv.conf
fi

cd "$APP_DIR" || exit 1
"$APP_BIN" "$APP_DIR/main.py"