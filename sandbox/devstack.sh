#!/usr/bin/env bash
# ach-devstack: chạy app thật (backend + frontend) trong sandbox để executor/critic tự kiểm UI bằng
# Playwright MCP hoặc Chrome DevTools MCP. Do harness cài vào /opt/ach/devstack lúc tạo sandbox.
#
#   ach-devstack start [thư mục repo]   # mặc định: gốc git của thư mục hiện tại
#   ach-devstack status | logs | stop
#
# Backend chạy bằng launcher của harness (/opt/ach/blackbox_app.py): PostgreSQL tạm, Redis/storage/mailer giả,
# model chat giả (trả lời "Trợ lý ACH (giả lập) trả lời: <tin nhắn>"). Không cần mạng hay API key.
#   Frontend: http://127.0.0.1:3000   Backend: http://127.0.0.1:8765   Thư đã gửi: GET http://127.0.0.1:8765/__ach/mailbox
# Đây là công cụ tự kiểm, không phải bằng chứng: nghiệm thu do verifier của host quay video từ hidden e2e.
set -euo pipefail
source /etc/sandbox-persistent.sh 2>/dev/null || true

STATE=/tmp/ach-devstack
mkdir -p "$STATE"
cmd="${1:-start}"

stop() {
  for n in frontend backend; do
    if [ -f "$STATE/$n.pid" ]; then
      kill -- "-$(cat "$STATE/$n.pid")" 2>/dev/null || kill "$(cat "$STATE/$n.pid")" 2>/dev/null || true
      rm -f "$STATE/$n.pid"
    fi
  done
  # Phòng khi pid file lạc (lần chạy bị ngắt): dọn theo dòng lệnh.
  pkill -f 'blackbox_app.py --port 8765' 2>/dev/null || true
  pkill -f 'next dev -p 3000' 2>/dev/null || true
  pkill -f 'next-server' 2>/dev/null || true
  sleep 1
}

wait_http() {
  local url="$1" pidf="$2" end=$((SECONDS + ${3:-180}))
  while [ $SECONDS -lt $end ]; do
    kill -0 "$(cat "$pidf")" 2>/dev/null || return 1
    curl -fs --max-time 5 -o /dev/null "$url" && return 0
    sleep 1
  done
  return 1
}

case "$cmd" in
  start)
    src="${2:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
    src="$(cd "$src" && pwd)"
    if [ ! -w "$src/backend" ]; then
      # Cây chỉ đọc (critic: /ach/candidate): chép sang chỗ ghi được.
      rm -rf "$HOME/devstack-src"
      mkdir -p "$HOME/devstack-src"
      tar -C "$src" --exclude=node_modules --exclude=.venv --exclude=.next -cf - . | tar -C "$HOME/devstack-src" -xf -
      src="$HOME/devstack-src"
    fi
    stop
    echo "==> backend ($src/backend)"
    (cd "$src/backend" && uv sync --frozen >"$STATE/backend-setup.log" 2>&1) \
      || { tail -n 40 "$STATE/backend-setup.log"; exit 1; }
    # Tiến trình nền phải tự giữ log/stdin riêng (không giữ stdout của phiên gọi); $! là chính server (setsid exec).
    cd "$src/backend"
    setsid nohup uv run --frozen --no-sync python /opt/ach/blackbox_app.py --port 8765 \
      >"$STATE/backend.log" 2>&1 </dev/null &
    echo $! >"$STATE/backend.pid"
    echo "==> frontend ($src/frontend)"
    (cd "$src/frontend" && pnpm install --frozen-lockfile --ignore-scripts >"$STATE/frontend-setup.log" 2>&1) \
      || { tail -n 40 "$STATE/frontend-setup.log"; exit 1; }
    cd "$src/frontend"
    BACKEND_URL=http://127.0.0.1:8765 NEXT_TELEMETRY_DISABLED=1 setsid nohup \
      ./node_modules/.bin/next dev -p 3000 -H 127.0.0.1 >"$STATE/frontend.log" 2>&1 </dev/null &
    echo $! >"$STATE/frontend.pid"
    wait_http http://127.0.0.1:8765/health "$STATE/backend.pid" 180 \
      || { echo "backend không lên:"; tail -n 60 "$STATE/backend.log"; exit 1; }
    wait_http http://127.0.0.1:3000/login "$STATE/frontend.pid" 300 \
      || { echo "frontend không lên:"; tail -n 60 "$STATE/frontend.log"; exit 1; }
    echo "Sẵn sàng. Frontend http://127.0.0.1:3000  Backend http://127.0.0.1:8765  Mailbox /__ach/mailbox"
    echo "Log: $STATE/{backend,frontend}.log   Dừng: ach-devstack stop"
    ;;
  status)
    for n in backend frontend; do
      if [ -f "$STATE/$n.pid" ] && kill -0 "$(cat "$STATE/$n.pid")" 2>/dev/null; then echo "$n: chạy"; else echo "$n: dừng"; fi
    done
    ;;
  logs) tail -n 80 "$STATE/backend.log" "$STATE/frontend.log" ;;
  stop) stop; echo "đã dừng" ;;
  *) echo "dùng: ach-devstack start [repo] | status | logs | stop" >&2; exit 2 ;;
esac
