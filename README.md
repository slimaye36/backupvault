# BackupVault

Personal cloud backup website.

## Phase 1
Project foundation, PostgreSQL models, authentication, roles, configuration, Docker Compose, and initial tests.

## Stack
- Frontend: React + Vite + TypeScript
- Backend: FastAPI + SQLAlchemy + Alembic
- Database: PostgreSQL
- Storage: Azure Blob Storage (Phase 2)

## Phase 6 security notes

Phase 6 adds session invalidation, audit logging, password change/reset, security headers, CORS tightening and basic API rate limiting.

For production, do not expose Azure keys or the password-reset token. The current development reset flow returns a reset token only when `ENVIRONMENT=development` so the flow can be tested before an email provider is configured.
