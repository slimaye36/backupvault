# BackupVault Phase 7 Test Plan

## Automated tests

Run from the `backend` directory:

```bash
pip install -r requirements.txt
pytest -q
```

The suite covers:

- health endpoint
- security response headers
- unauthenticated access rejection
- JWT expiry/version/JTI claims
- extension-based categorization
- case-insensitive extensions
- unknown extensions
- filename/path sanitization
- filenames without extensions

## Integration test checklist

These require a running PostgreSQL test database and Azure Blob Storage test account/container. They should be executed against a disposable test environment, never the production storage account.

### Authentication

- Register valid user
- Reject duplicate email
- Reject passwords shorter than 8 characters
- Login with valid credentials
- Reject invalid password
- Reject disabled account
- Verify `/api/auth/me`
- Logout invalidates the previous token
- Change password invalidates existing tokens
- Old password no longer works after change
- Forgot-password response does not reveal whether an account exists
- Reset token is single-use
- Reset token expires
- Reset password invalidates existing sessions

### Authorization / RBAC

- User cannot access `/api/admin/*`
- Admin can access admin endpoints
- User cannot access another user's file by ID
- User cannot download another user's file
- User cannot delete another user's file
- Disabled user cannot use an existing token
- Admin cannot disable their own account

### Uploads

- Multiple files can be authorized independently
- 5 GB exactly is accepted
- Anything over 5 GB is rejected with HTTP 413
- Extension determines category
- Filename path traversal is sanitized
- Uploaded blob must exist before completion
- Uploaded blob size must match recorded size
- Failed/mismatched uploads are not marked completed
- SAS upload URL is short-lived
- SAS download URL is short-lived

### File management

- Completed files appear only for their owner
- Category filtering works
- User deletion removes the Azure blob and DB metadata
- Admin can list/download/delete files
- Missing Azure blob during delete is handled safely

### Audit logging

Verify records are created for registration, successful/failed login, logout, password operations, upload authorization/completion, download authorization, file deletion, admin password reset, user status changes, and admin file operations.

Verify passwords, access tokens, and SAS URLs are never written to audit logs.

### Production smoke test

After deployment to the Ubuntu VM, verify:

1. HTTPS certificate is valid.
2. HTTP redirects to HTTPS.
3. `/health` returns healthy.
4. Production `/docs` and `/redoc` are disabled.
5. CORS accepts only the configured frontend origin.
6. Login/register/change-password/reset-password work.
7. A small file can upload directly to Azure.
8. The uploaded file can be downloaded.
9. The file can be deleted.
10. Admin operations work and are denied to normal users.
11. Nginx rate limits are active.
12. No secrets appear in Git, Docker logs, browser responses, or audit logs.
