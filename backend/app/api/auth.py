from datetime import datetime, timedelta, timezone
import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import create_access_token, hash_password, verify_password
from app.auth.dependencies import get_current_user
from app.config.settings import settings
from app.db import get_db
from app.models import AuditAction, EmailVerificationToken, PasswordResetToken, User, UserRole
from app.schemas.auth import (
    ChangePasswordRequest,
    EmailRequest,
    LoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
    VerifyEmailRequest,
)
from app.services.audit import write_audit
from app.services.email import send_password_reset_email, send_verification_email

router = APIRouter(prefix="/api/auth", tags=["authentication"])


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _new_verification_token(db: Session, user_id: int) -> str:
    now = datetime.now(timezone.utc)
    db.query(EmailVerificationToken).filter(
        EmailVerificationToken.user_id == user_id,
        EmailVerificationToken.used_at.is_(None),
    ).update({"used_at": now})
    raw = secrets.token_urlsafe(48)
    db.add(EmailVerificationToken(
        user_id=user_id,
        token_hash=_hash_token(raw),
        expires_at=now + timedelta(minutes=settings.email_verification_expire_minutes),
    ))
    return raw


def _new_reset_token(db: Session, user_id: int) -> str:
    now = datetime.now(timezone.utc)
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user_id,
        PasswordResetToken.used_at.is_(None),
    ).update({"used_at": now})
    raw = secrets.token_urlsafe(48)
    db.add(PasswordResetToken(
        user_id=user_id,
        token_hash=_hash_token(raw),
        expires_at=now + timedelta(minutes=settings.password_reset_expire_minutes),
    ))
    return raw


@router.post("/register", response_model=UserResponse, status_code=201)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    user = User(email=email, password_hash=hash_password(payload.password), role=UserRole.USER, is_verified=False)
    db.add(user)
    db.flush()
    raw = _new_verification_token(db, user.id)
    write_audit(db, AuditAction.REGISTER, request, user_id=user.id, target_user_id=user.id)
    db.commit()
    db.refresh(user)

    try:
        send_verification_email(user.email, raw)
    except Exception:
        # The account remains safely unverified; the user can request a new link.
        raise HTTPException(status_code=503, detail="Account created, but the verification email could not be sent. Please try again.")
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.password_hash):
        write_audit(db, AuditAction.LOGIN_FAILURE, request, details={"email": email})
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        write_audit(db, AuditAction.LOGIN_FAILURE, request, user_id=user.id, details={"reason": "disabled_account"})
        db.commit()
        raise HTTPException(status_code=403, detail="Account is disabled")
    if not user.is_verified:
        write_audit(db, AuditAction.LOGIN_FAILURE, request, user_id=user.id, details={"reason": "email_not_verified"})
        db.commit()
        raise HTTPException(status_code=403, detail="Email address is not verified")

    user.last_login_at = datetime.now(timezone.utc)
    write_audit(db, AuditAction.LOGIN_SUCCESS, request, user_id=user.id)
    db.commit()
    return TokenResponse(access_token=create_access_token(str(user.id), user.token_version))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    current_user.token_version += 1
    write_audit(db, AuditAction.LOGOUT, request, user_id=current_user.id)
    db.commit()


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/change-password", status_code=204)
def change_password(payload: ChangePasswordRequest, request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="New password must be different")
    current_user.password_hash = hash_password(payload.new_password)
    current_user.token_version += 1
    write_audit(db, AuditAction.PASSWORD_CHANGE, request, user_id=current_user.id)
    db.commit()


@router.post("/verify-email")
def verify_email(payload: VerifyEmailRequest, request: Request, db: Session = Depends(get_db)):
    token = payload.token
    record = db.scalar(select(EmailVerificationToken).where(
        EmailVerificationToken.token_hash == _hash_token(token),
        EmailVerificationToken.used_at.is_(None),
    ))
    now = datetime.now(timezone.utc)
    if not record or record.expires_at <= now:
        raise HTTPException(status_code=400, detail="Invalid or expired verification token")
    user = db.get(User, record.user_id)
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired verification token")
    user.is_verified = True
    record.used_at = now
    write_audit(db, AuditAction.EMAIL_VERIFIED, request, user_id=user.id)
    db.commit()
    return {"message": "Email address verified successfully"}


@router.post("/resend-verification")
def resend_verification(payload: EmailRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == email, User.is_active.is_(True)))
    if user and not user.is_verified:
        raw = _new_verification_token(db, user.id)
        write_audit(db, AuditAction.EMAIL_VERIFICATION_REQUEST, request, user_id=user.id)
        db.commit()
        try:
            send_verification_email(user.email, raw)
        except Exception:
            raise HTTPException(status_code=503, detail="Unable to send verification email. Please try again later.")
    else:
        db.commit()
    return {"message": "If the account exists and is not yet verified, a verification email has been sent."}


@router.post("/forgot-password")
def forgot_password(payload: PasswordResetRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == email, User.is_active.is_(True)))
    if user:
        raw = _new_reset_token(db, user.id)
        write_audit(db, AuditAction.PASSWORD_RESET_REQUEST, request, user_id=user.id, details={"account_found": True})
        db.commit()
        if settings.environment == "development":
            return {"message": "If the account exists, a reset link has been generated.", "reset_token": raw, "reset_url": f"{settings.password_reset_url}?token={raw}"}
        try:
            send_password_reset_email(user.email, raw)
        except Exception:
            raise HTTPException(status_code=503, detail="Unable to send password reset email. Please try again later.")
    else:
        write_audit(db, AuditAction.PASSWORD_RESET_REQUEST, request, details={"account_found": False})
        db.commit()
    return {"message": "If the account exists, a password reset link has been sent."}


@router.post("/reset-password", status_code=204)
def reset_password(payload: PasswordResetConfirmRequest, request: Request, db: Session = Depends(get_db)):
    record = db.scalar(select(PasswordResetToken).where(
        PasswordResetToken.token_hash == _hash_token(payload.token),
        PasswordResetToken.used_at.is_(None),
    ))
    now = datetime.now(timezone.utc)
    if not record or record.expires_at <= now:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")
    user = db.get(User, record.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")
    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    record.used_at = now
    write_audit(db, AuditAction.PASSWORD_RESET, request, user_id=user.id)
    db.commit()

# NOTE: Self-service account deletion (DELETE /api/auth/account) has been
# intentionally removed. Users are not permitted to delete their own
# accounts; only an administrator can remove a user, via
# DELETE /api/admin/users/{id} in app/api/admin.py.
