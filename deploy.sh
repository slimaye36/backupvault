#!/usr/bin/env bash
set -Eeuo pipefail

APP_DIR="${HOME}/backupvault"
FRONTEND_DIR="${APP_DIR}/frontend"
LIVE_DIR="/var/www/backupvault"
BACKUP_PREFIX="/var/www/backupvault.backup"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
STAGE_DIR="/var/www/backupvault.new.${TIMESTAMP}"
BACKUP_DIR="${BACKUP_PREFIX}.${TIMESTAMP}"
BACKEND_HEALTH_URL="http://127.0.0.1:8012/health"

OLD_DIR=""
SWAPPED=0

cleanup() {
    if [[ -d "${STAGE_DIR}" ]]; then
        sudo rm -rf "${STAGE_DIR}" || true
    fi
    if [[ "${SWAPPED}" -eq 1 && -n "${OLD_DIR}" && -d "${OLD_DIR}" ]]; then
        echo
        echo "Deployment failed after frontend swap. Restoring previous frontend..."
        sudo rm -rf "${LIVE_DIR}" || true
        sudo mv "${OLD_DIR}" "${LIVE_DIR}" || true
        sudo chown -R www-data:www-data "${LIVE_DIR}" || true
        sudo nginx -t >/dev/null 2>&1 && sudo systemctl reload nginx || true
    fi
}
trap cleanup EXIT

echo "========================================"
echo " BackupVault Deployment"
echo " ${TIMESTAMP}"
echo "========================================"
echo

if [[ ! -d "${APP_DIR}" || ! -f "${APP_DIR}/docker-compose.yml" ]]; then
    echo "ERROR: BackupVault project not found at ${APP_DIR}"
    exit 1
fi

if [[ ! -f "${FRONTEND_DIR}/package.json" ]]; then
    echo "ERROR: frontend/package.json not found."
    exit 1
fi

cd "${APP_DIR}"

echo "[1/7] Preparing frontend build..."
if [[ -d "${FRONTEND_DIR}/dist" ]]; then
    sudo chown -R "$(id -u):$(id -g)" "${FRONTEND_DIR}/dist"
fi
if [[ -f "${FRONTEND_DIR}/tsconfig.tsbuildinfo" ]]; then
    sudo chown "$(id -u):$(id -g)" "${FRONTEND_DIR}/tsconfig.tsbuildinfo"
fi

echo "[2/7] Building frontend..."
cd "${FRONTEND_DIR}"
npm run build

[[ -f "${FRONTEND_DIR}/dist/index.html" ]] || {
    echo "ERROR: frontend build did not produce dist/index.html"
    exit 1
}

echo "[3/7] Building backend Docker image..."
cd "${APP_DIR}"
docker compose build backend

echo "[4/7] Validating Nginx..."
sudo nginx -t

echo "[5/7] Staging frontend..."
sudo rm -rf "${STAGE_DIR}"
sudo mkdir -p "${STAGE_DIR}"
sudo cp -a "${FRONTEND_DIR}/dist/." "${STAGE_DIR}/"
sudo chown -R www-data:www-data "${STAGE_DIR}"
[[ -f "${STAGE_DIR}/index.html" ]] || {
    echo "ERROR: staged frontend is missing index.html"
    exit 1
}

echo "[6/7] Publishing frontend..."
if [[ -d "${LIVE_DIR}" ]]; then
    OLD_DIR="${BACKUP_DIR}"
    sudo mv "${LIVE_DIR}" "${OLD_DIR}"
fi
sudo mv "${STAGE_DIR}" "${LIVE_DIR}"
SWAPPED=1
sudo chown -R www-data:www-data "${LIVE_DIR}"

echo "[7/7] Starting backend and reloading Nginx..."
docker compose up -d backend
sudo systemctl reload nginx

echo "Checking backend health..."
HEALTH_OK=0
for attempt in {1..15}; do
    if curl -fsS --max-time 3 "${BACKEND_HEALTH_URL}" >/dev/null 2>&1; then
        HEALTH_OK=1
        break
    fi
    sleep 2
done

if [[ "${HEALTH_OK}" -ne 1 ]]; then
    echo "ERROR: backend health check failed."
    docker compose ps
    docker compose logs --tail=80 backend
    exit 1
fi

echo "Cleaning frontend backups (keeping 3)..."
mapfile -t OLD_BACKUPS < <(
    sudo find /var/www -maxdepth 1 -type d -name 'backupvault.backup.*' -printf '%T@ %p\n' 2>/dev/null |
    sort -nr | awk '{print $2}' | tail -n +4
)
for backup in "${OLD_BACKUPS[@]}"; do
    [[ -n "${backup}" ]] && sudo rm -rf "${backup}"
done

SWAPPED=0

echo
echo "========================================"
echo " Deployment successful"
echo "========================================"
docker compose ps
echo
echo "Refresh the browser with Ctrl+Shift+R."
