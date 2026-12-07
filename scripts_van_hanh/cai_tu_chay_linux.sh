#!/usr/bin/env bash
# Cai 3 dich vu (AI 8001, Backend 8000, Web 5173) tu chay khi may chu Linux khoi dong.
# Chay: bash cai_tu_chay_linux.sh <dia-chi-IP-cua-web>
set -euo pipefail

IP="${1:?Thieu dia chi IP, vi du: bash cai_tu_chay_linux.sh 100.67.52.6}"
APP="$HOME/tingia/app"
BIN="$HOME/anaconda3/envs/tingia311/bin"
LOG="$HOME/tingia/logs"
DV="$HOME/.config/systemd/user"

for f in "$BIN/python" "$BIN/node" "$APP/frontend/frontend/node_modules/vite/bin/vite.js"; do
    [ -e "$f" ] || { echo "Khong thay $f"; exit 1; }
done
mkdir -p "$LOG" "$DV"

tao() { # ten, thu muc, lenh
    cat > "$DV/tingia-$1.service" <<EOF
[Unit]
Description=TinGia $1
StartLimitIntervalSec=0

[Service]
WorkingDirectory=$2
Environment=PATH=$BIN:/usr/local/bin:/usr/bin:/bin
ExecStart=$3
Restart=always
RestartSec=10
StandardOutput=append:$LOG/$1.log
StandardError=append:$LOG/$1.log

[Install]
WantedBy=default.target
EOF
}

tao ai "$APP/ai_service" "$BIN/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001"
tao backend "$APP/backend" "$BIN/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
tao web "$APP/frontend/frontend" "$BIN/node node_modules/vite/bin/vite.js --host $IP --port 5173 --strictPort"

# Tat cac tien trinh dang chay bang nohup de nhuong cong
pkill -f "uvicorn app.main:app --host 127.0.0.1 --port 800[01]" || true
pkill -f "$APP/frontend/frontend/node_modules/.bin/vite" || true
sleep 3

systemctl --user daemon-reload
systemctl --user enable tingia-ai tingia-backend tingia-web
systemctl --user restart tingia-ai tingia-backend tingia-web

echo "Can mat khau sudo de dich vu chay ca khi chua dang nhap:"
sudo loginctl enable-linger "$USER"

echo "Cho AI service nap mo hinh (90 giay)..."
sleep 90
systemctl --user --no-pager is-active tingia-ai tingia-backend tingia-web || true
loginctl show-user "$USER" --property=Linger
curl -s localhost:8001/health; echo
curl -s localhost:8000/health/db; echo
curl -s -o /dev/null -w "web %{http_code}\n" "http://$IP:5173/"
