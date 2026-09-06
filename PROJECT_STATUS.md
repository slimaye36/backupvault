# BackupVault Project Status

## Phase 1 — Foundation + Authentication
- Complete
- Email verification implemented with single-use, hashed, expiring verification tokens
- Production SMTP delivery implemented for verification and password-reset emails
- Login now requires an active, verified account
- Account deletion implemented, including Azure blob deletion before database deletion
- One-time `python -m app.cli bootstrap-admin` command implemented; public registration remains USER-only
- Existing pre-verification accounts are preserved as verified by migration 0003; all newly registered accounts require verification

## Phase 2 — Azure Blob Storage + Upload Authorization
- Complete

## Phase 3 — Multi-file Uploads + Categorization
- Complete

## Phase 4 — User Dashboard + File Management
- Complete

## Phase 5 — Admin Dashboard
- Complete

## Phase 6 — Security Hardening
- Complete
- Argon2-based password hashing retained through `pwdlib`
- JWTs now include token version, expiry, issue time and unique JTI
- Logout, password changes, admin password resets and account status changes invalidate existing sessions
- Authenticated ownership and admin RBAC checks retained
- Audit logging added for authentication, password, upload, download, delete and admin actions
- Admin audit-log view added
- User self-service password change added
- Forgot/reset-password flow added with single-use, hashed, expiring reset tokens
- Development-only reset token response added for testing; production must connect the reset flow to an email provider and must not expose the token through the API
- CORS tightened to configured origins
- Security response headers added
- Basic backend rate limiting added; deployment phase should also apply Nginx rate limits
- Production Swagger/ReDoc disabled
- Azure SAS URLs remain short-lived and private
- File maximum remains 5 GB and categorization remains extension-based
- Corrected file/user API identifiers to match the PostgreSQL integer schema used by the current database migration

### Remaining before public deployment
- Configure production secrets and PostgreSQL credentials
- Configure real frontend domain in CORS settings
- Configure production SMTP delivery for verification/password reset
- Configure the first administrator with the bootstrap command
- Apply Nginx request/rate limits and HTTPS
- Add production Docker/health/restart configuration
- Add comprehensive integration tests against PostgreSQL/Azure test resources
- Optional future enhancement: client-side streaming SHA-256 checksum calculation

## Phase 7 — Testing
- In progress
- Phase 1 account-flow unit/static validation added
- Python source compilation verified
- Test discovery/import path fixed with `backend/pytest.ini`
- Added additional file-rule edge-case tests
- Frontend 204-response handling fixed for password-change/reset APIs
- React reset-password routing moved into a separate component to keep hook usage valid
- Full dependency-backed integration test run still requires the project's Python/npm dependencies and PostgreSQL/Azure test resources

## Phase 8 — Ubuntu / Nginx / HTTPS Deployment
- Not started
