#!/usr/bin/env bash
# Install (or update) the web app and the bot as services of the Pi user (no sudo needed to restart them).
# Run from the project folder:  bash deploy/install-user-services.sh
# The bot moves from the system service scan-new-programs-rasp to a user service of the same name. Only one
# copy may poll Telegram (bot.py also refuses to start twice), so the user bot is enabled only once the
# system service is off.
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
UNIT_DIR="$HOME/.config/systemd/user"
cd "$APP_DIR"

.venv/bin/pip install -r requirements.txt -q
mkdir -p "$UNIT_DIR"
sed -e "s|__DIR__|$APP_DIR|g" deploy/scan-new-programs-web.service > "$UNIT_DIR/scan-new-programs-web.service"
sed -e "s|__DIR__|$APP_DIR|g" deploy/scan-new-programs-rasp.user.service > "$UNIT_DIR/scan-new-programs-rasp.service"
systemctl --user daemon-reload
loginctl show-user "$USER" -p Linger 2>/dev/null | grep -q yes || echo "!! Run once: sudo loginctl enable-linger $USER"

if ! grep -q '^HUB_SECRET=.' .env 2>/dev/null; then
  echo "!! HUB_SECRET is not in .env yet: Pineapple Hub writes it when it registers the app (restart the hub)."
fi
systemctl --user enable scan-new-programs-web >/dev/null
systemctl --user restart scan-new-programs-web
echo "==> Web app: scan-new-programs-web user service on 127.0.0.1:${WEB_PORT:-8003}"

if systemctl is-active --quiet scan-new-programs-rasp 2>/dev/null || systemctl is-enabled --quiet scan-new-programs-rasp 2>/dev/null; then
  echo "!! The bot still runs as the system service. To move it (then updates need no sudo):"
  echo "   sudo systemctl disable --now scan-new-programs-rasp && bash deploy/install-user-services.sh"
  exit 0
fi
systemctl --user enable scan-new-programs-rasp >/dev/null
systemctl --user restart scan-new-programs-rasp
sleep 3
systemctl --user is-active --quiet scan-new-programs-rasp && echo "==> Bot running as the scan-new-programs-rasp user service" \
  || { echo "!! The bot did not start: journalctl --user -u scan-new-programs-rasp -n 50"; exit 1; }
