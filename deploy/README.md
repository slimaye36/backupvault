# Deploying BackupVault (Ubuntu + Nginx + HTTPS)

Architecture: Nginx runs directly on the Ubuntu host, terminates TLS, serves
the built frontend as static files, and reverse-proxies `/api/*` to the
backend container over loopback (`127.0.0.1:8012`). The backend container
uses `network_mode: host` and binds only to `127.0.0.1`, so it is never
reachable from outside the host directly - only through Nginx.

## 1. Prerequisites on the server
- Docker + Docker Compose plugin
- Nginx
- Certbot (`sudo apt install certbot python3-certbot-nginx`)
- A managed PostgreSQL instance and an Azure Storage account (this project
  does not run its own Postgres container in production - see `.env.example`)

## 2. Configure secrets
```bash
cp .env.example .env
# Edit .env: SECRET_KEY, DATABASE_URL (percent-encode special characters in
# the password - see the comment in .env.example), ALLOWED_ORIGINS,
# AZURE_STORAGE_ACCOUNT_KEY, TRUST_PROXY_HEADERS=true.
```
`.env` is gitignored. Never commit it. The backend refuses to start with
`ENVIRONMENT=production` if any of these are left at insecure defaults - see
`backend/app/config/settings.py`.

## 3. Run database migrations
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
DATABASE_URL=... alembic upgrade head   # use the same DATABASE_URL as .env
```

## 4. Start the backend
```bash
docker compose up -d --build
docker compose ps        # should show healthy
curl -s http://127.0.0.1:8012/health
```

## 5. Build and deploy the frontend
```bash
cd frontend
npm ci
VITE_API_URL="" npm run build     # empty = same-origin, proxied by Nginx
sudo mkdir -p /var/www/backupvault
sudo rsync -a --delete dist/ /var/www/backupvault/
```
Leaving `VITE_API_URL` empty is intentional and required for this topology:
the frontend calls relative `/api/...` paths, and Nginx forwards those to the
backend on the same origin. Setting it to an absolute URL would bypass Nginx
and hit whatever host that URL points to directly.

## 6. Nginx + TLS
```bash
sudo cp deploy/nginx/backupvault.conf /etc/nginx/sites-available/backupvault
# Edit the two `server_name`/`ssl_certificate*` placeholders to your domain
sudo ln -s /etc/nginx/sites-available/backupvault /etc/nginx/sites-enabled/backupvault
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d your-domain.example.com
```
Certbot rewrites the `ssl_certificate`/`ssl_certificate_key` lines and sets
up auto-renewal; no further action needed.

## 7. Verify
- `https://your-domain.example.com` loads the app
- Login/register works (confirms `/api/auth/*` is proxied correctly)
- `docker compose logs -f backend` shows real client IPs in audit logs, not
  `127.0.0.1` - if it shows `127.0.0.1` for every request, `TRUST_PROXY_HEADERS`
  or the Nginx `X-Forwarded-For` header isn't wired up correctly.

## Notes / limitations
- The backend's in-process rate limiter (and Nginx's `limit_req` zones) are
  per-instance. If you ever scale the backend to multiple replicas, move
  rate limiting to a shared store (e.g. Redis) or rely solely on Nginx in
  front of a load balancer.
- Rotate `AZURE_STORAGE_ACCOUNT_KEY` and any database password periodically;
  neither the app nor Nginx cache them beyond the process's memory.
