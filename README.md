# BackupVault

BackupVault is a self-hosted personal file backup and storage application designed to provide secure file uploads, cloud-backed storage, file management, and administration through a web interface.

## Features

- User registration and authentication
- JWT-based authentication
- Password reset flow
- File upload authorization and completion workflow
- File categorization
- File listing and management
- Secure Azure Blob Storage integration
- Download links with the original filename
- File deletion
- Admin user management
  - View users
  - Enable/disable users
  - Reset user passwords
  - Delete users and their stored files
- Audit logging for administrative actions
- React/Vite frontend
- FastAPI backend
- PostgreSQL database
- Docker-based backend deployment
- Nginx reverse proxy for production
- Single-command production deployment with `deploy.sh`

## Architecture

```text
                         Internet
                            │
                            ▼
                    ┌─────────────────┐
                    │      Nginx      │
                    │ Reverse Proxy   │
                    └────────┬────────┘
                             │
                ┌────────────┴────────────┐
                │                         │
                ▼                         ▼
       ┌─────────────────┐       ┌─────────────────┐
       │ React / Vite    │       │ FastAPI Backend │
       │ Static Frontend │       │ Docker          │
       └─────────────────┘       └────────┬────────┘
                                         │
                         ┌───────────────┼───────────────┐
                         │               │               │
                         ▼               ▼               ▼
                  PostgreSQL      Azure Blob Storage   Audit Log
```

## Technology Stack

### Frontend

- React
- TypeScript
- Vite

### Backend

- Python
- FastAPI
- SQLAlchemy
- Pydantic
- JWT authentication

### Infrastructure

- Docker / Docker Compose
- Nginx
- PostgreSQL
- Azure Blob Storage
- Linux

## Project Structure

```text
backupvault/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── admin.py
│   │   │   ├── auth.py
│   │   │   └── files.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── storage/
│   │   │   └── azure_blob.py
│   │   └── main.py
│   └── tests/
│
├── frontend/
│   ├── src/
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
│
├── deploy/
│   └── nginx/
│       └── backupvault.conf
│
├── deploy.sh
├── docker-compose.yml
├── .env
└── README.md
```

## Production Deployment

The current production setup deliberately keeps the frontend and backend deployment paths separate:

- **Frontend:** React is built with Vite and published to `/var/www/backupvault`
- **Backend:** FastAPI runs in Docker on `127.0.0.1:8012`
- **Nginx:** Serves the frontend and reverse-proxies `/api/` requests to FastAPI

### First-time setup

Clone the repository:

```bash
git clone <repository-url>
cd backupvault
```

Create the environment file:

```bash
cp .env.example .env
```

Edit `.env` with the required production configuration.

Install frontend dependencies:

```bash
cd frontend
npm ci
cd ..
```

Make the deployment script executable:

```bash
chmod +x deploy.sh
```

Deploy:

```bash
./deploy.sh
```

## Normal Deployment Workflow

After making source-code changes, use:

```bash
cd ~/backupvault
./deploy.sh
```

The deployment script:

1. Builds the frontend.
2. Builds the backend Docker image.
3. Validates the Nginx configuration.
4. Stages the new frontend.
5. Atomically publishes the frontend.
6. Starts the updated backend.
7. Reloads Nginx.
8. Checks the backend health endpoint.
9. Keeps recent frontend backups for rollback.

The script intentionally does **not** use:

```bash
docker compose down -v
```

because persistent application data must not be removed during a normal deployment.

## Backend Commands

Check containers:

```bash
docker compose ps
```

View backend logs:

```bash
docker compose logs --tail=100 backend
```

Follow backend logs:

```bash
docker compose logs -f backend
```

Restart the backend without rebuilding:

```bash
docker compose restart backend
```

Rebuild manually:

```bash
docker compose up -d --build backend
```

## Frontend Development

From the frontend directory:

```bash
cd frontend
npm ci
npm run dev
```

Create a production build:

```bash
npm run build
```

The production build is generated in:

```text
frontend/dist/
```

In production, `deploy.sh` publishes this build to:

```text
/var/www/backupvault/
```

## Environment Variables

Production secrets should be stored in `.env` and must never be committed to Git.

Typical configuration includes:

- Database connection
- JWT/authentication configuration
- Azure Storage account information
- Azure Blob container information
- Application environment
- Password-reset configuration
- CORS / application URL configuration

Use `.env.example` to document required variables without exposing credentials.

## Security

Before exposing BackupVault to the Internet:

- Use HTTPS.
- Keep production secrets out of Git.
- Use strong database credentials.
- Use a strong JWT secret.
- Restrict Azure Storage access appropriately.
- Use least-privilege credentials where possible.
- Keep the server and Docker images updated.
- Do not expose PostgreSQL publicly unless required.
- Do not commit `.env`, private keys, certificates, or access tokens.
- Review Nginx security headers and TLS configuration.
- Regularly review audit logs.

## Data and Storage

BackupVault uses PostgreSQL for application metadata and Azure Blob Storage for uploaded file content.

Deleting a user through the admin interface is destructive: the user's database records and stored files are removed.

Do not use destructive Docker commands such as:

```bash
docker compose down -v
```

unless you intentionally want to remove Docker-managed persistent volumes.

## Testing

Backend Python compilation:

```bash
python3 -m py_compile $(find backend/app -name '*.py')
```

Frontend build:

```bash
cd frontend
npm run build
```

For production troubleshooting, check:

```bash
docker compose ps
docker compose logs --tail=100 backend
sudo nginx -t
```

## Troubleshooting

### Frontend changes are not visible

The frontend is served from `/var/www/backupvault`, not directly from `frontend/src`.

Run:

```bash
./deploy.sh
```

Then perform a hard browser refresh:

```text
Ctrl + Shift + R
```

### Backend returns HTTP 500

Check:

```bash
docker compose logs --tail=100 backend
```

### Nginx configuration issue

Run:

```bash
sudo nginx -t
```

If valid:

```bash
sudo systemctl reload nginx
```

### Check backend health

```bash
curl http://127.0.0.1:8012/health
```

## Git Workflow

Before committing:

```bash
git status
git diff
```

Add changes:

```bash
git add .
```

Commit:

```bash
git commit -m "Describe the change"
```

Push:

```bash
git push
```

Recommended commit messages should describe the actual change, for example:

```text
Fix file list serialization
Add admin user deletion
Improve password reset validation
Add production deployment script
```

## License

Add the project's chosen license here before publishing the repository publicly.

## Disclaimer

BackupVault is a self-hosted application. The operator is responsible for securing the server, protecting credentials, configuring backups, maintaining dependencies, and validating the security of the production deployment.
