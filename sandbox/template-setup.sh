#!/usr/bin/env bash
# Chạy BÊN TRONG sandbox dựng template (ach template-build), với user agent có sudo.
# Cài toolchain mà repo full_stack_ai_agent cần để executor và verifier chạy check:
# Python 3.14 qua uv, Node 24 + pnpm 12, PostgreSQL 18 (initdb/pg_ctl cho pytest), dbmate.
set -euo pipefail

PNPM_VERSION="${PNPM_VERSION:-12}"
DBMATE_VERSION="${DBMATE_VERSION:-2.35.1}"
export DEBIAN_FRONTEND=noninteractive

log() { printf '\n==> %s\n' "$*"; }

log "Hệ điều hành"
cat /etc/os-release | head -3

# Sandbox vừa khởi động có thể đang tự chạy apt: chờ nó xong thay vì tranh khóa.
wait_apt() {
  for _ in $(seq 1 300); do
    if ! pgrep -x apt-get >/dev/null && ! pgrep -x apt >/dev/null && ! pgrep -x dpkg >/dev/null; then return 0; fi
    sleep 2
  done
  echo "apt vẫn bận sau 10 phút" >&2; return 1
}
APT="sudo env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=600"

log "Gói hệ thống"
wait_apt
$APT update -qq
# Image Docker Hardened thiếu `hostname`/`logger`: postinst của ssl-cert (postgresql-common cần) gọi chúng.
$APT install -y -qq hostname bsdutils
$APT install -y -qq curl ca-certificates git gnupg lsb-release build-essential ripgrep iptables iproute2

log "PostgreSQL 18 (chỉ binary cho initdb/pg_ctl của test; image DHI có sẵn gói postgresql-18)"
# Không dùng repo PGDG + postgresql-common: gói postgresql-18 của repo DHI xung đột với postgresql-client-common
# của Debian. Gói DHI cài binary vào /usr/lib/postgresql/18/bin và không tạo cluster.
wait_apt
$APT install -y -qq postgresql-18
test -x /usr/lib/postgresql/18/bin/initdb

log "Node 24"
if ! command -v node >/dev/null || [[ "$(node -v)" != v24.* ]]; then
  curl -fsSL https://deb.nodesource.com/setup_24.x | sudo -E bash -
  wait_apt
  $APT install -y -qq nodejs
fi
log "pnpm ${PNPM_VERSION}"
sudo npm install --global "pnpm@${PNPM_VERSION}"

log "uv và Python 3.14 (cài dùng chung: user achapp/achrunner của verifier black-box cũng dùng được)"
curl -LsSf https://astral.sh/uv/install.sh | sudo env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh
sudo mkdir -p /opt/uv/python && sudo chmod 755 /opt/uv /opt/uv/python
sudo env UV_PYTHON_INSTALL_DIR=/opt/uv/python uv python install 3.14
export UV_PYTHON_INSTALL_DIR=/opt/uv/python

log "Verifier black-box: user achapp (chạy app candidate) và achrunner (chạy hidden test), không sudo"
for u in achapp achrunner; do
  id "$u" >/dev/null 2>&1 || sudo useradd --create-home --shell /bin/bash "$u"
  sudo gpasswd -d "$u" sudo >/dev/null 2>&1 || true
done
sudo chmod 700 /home/achrunner
sudo mkdir -p /opt/ach
sudo env UV_PYTHON_INSTALL_DIR=/opt/uv/python uv venv --python 3.14 /opt/ach-runner
sudo env UV_PYTHON_INSTALL_DIR=/opt/uv/python uv pip install --python /opt/ach-runner/bin/python \
  "pytest>=9" "httpx>=0.29" "pytest-timeout>=2"
sudo chmod -R a+rX /opt/ach-runner /opt/ach

log "dbmate ${DBMATE_VERSION}"
arch="$(dpkg --print-architecture)"
sudo curl -fsSL -o /usr/local/bin/dbmate \
  "https://github.com/amacneil/dbmate/releases/download/v${DBMATE_VERSION}/dbmate-linux-${arch}"
sudo chmod +x /usr/local/bin/dbmate

log "PATH và biến môi trường bền vững"
sudo tee -a /etc/sandbox-persistent.sh >/dev/null <<'EOF'
export PATH="/usr/local/bin:$HOME/.local/bin:/usr/lib/postgresql/18/bin:$PATH"
export UV_PYTHON_INSTALL_DIR=/opt/uv/python
export UV_LINK_MODE=copy
export NEXT_TELEMETRY_DISABLED=1
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
EOF

log "Phiên bản"
echo "python: $(uv python find 3.14)"
echo "runner: $(/opt/ach-runner/bin/pytest --version 2>&1 | head -1)"
echo "uv:     $(uv --version)"
echo "node:   $(node -v)"
echo "pnpm:   $(pnpm -v)"
echo "pg:     $(/usr/lib/postgresql/18/bin/initdb --version)"
echo "dbmate: $(dbmate --version)"
echo "claude: $(command -v claude >/dev/null && claude --version || echo 'không có')"
