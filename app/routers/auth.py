from datetime import datetime
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status, Body
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token, decode_access_token
from app.models.user import User, UserLoginHistory

logger = logging.getLogger("smartinterview.auth")
from app.schemas.auth import (
    UserRegister,
    UserLogin,
    UserResponse,
    Token,
    ForgotPasswordRequest,
    VerifyPasswordResetCodeRequest,
    ResetPasswordRequest,
    VerifyRegistrationCodeRequest,
    ResendRegistrationCodeRequest,
    MessageResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)


def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    """Dependency to retrieve currently authenticated user from Bearer token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception

    payload = decode_access_token(token)
    if payload is None or "sub" not in payload:
        raise credentials_exception

    user_id_str = payload.get("sub")
    try:
        user_id = int(user_id_str)
    except (ValueError, TypeError):
        raise credentials_exception

    user = AuthService.get_user_by_id(db, user_id=user_id)
    if user is None:
        raise credentials_exception
    return user


def get_current_admin(
    current_user: User = Depends(get_current_user)
) -> User:
    """Dependency to enforce admin role access on protected routes."""
    if not current_user or (current_user.role or "").lower() != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Admin privileges required",
        )
    return current_user


@router.post("/register-request", response_model=MessageResponse)
def register_request(user_in: UserRegister, db: Session = Depends(get_db)):
    """Stage registration and send a 6-digit email verification code."""
    AuthService.request_registration_code(db, user_in)
    return MessageResponse(
        message="Verification code sent to your email. Please check your inbox and enter the 6-digit code."
    )


@router.post("/verify-registration-code", response_model=Token, status_code=status.HTTP_201_CREATED)
def verify_registration_code(req: VerifyRegistrationCodeRequest, db: Session = Depends(get_db)):
    """Verify code, complete candidate registration, and return access token."""
    user = AuthService.confirm_registration(db, email=req.email, code=req.code)
    access_token = create_access_token(
        subject=user.id,
        extra_claims={"email": user.email, "role": user.role}
    )
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse.model_validate(user)
    )


@router.post("/resend-registration-code", response_model=MessageResponse)
def resend_registration_code(req: ResendRegistrationCodeRequest, db: Session = Depends(get_db)):
    """Resend a new verification code for a pending candidate registration."""
    AuthService.resend_registration_code(db, email=req.email)
    return MessageResponse(
        message="A new verification code was sent to your email address."
    )


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    """Register a new candidate/user with hashed password and return access token."""
    user = AuthService.register_user(db, user_in)
    access_token = create_access_token(
        subject=user.id,
        extra_claims={"email": user.email, "role": user.role}
    )
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse.model_validate(user)
    )



@router.post("/login", response_model=Token)
def login_json(credentials: UserLogin, request: Request, db: Session = Depends(get_db)):
    """Authenticate user with email and password via JSON payload."""
    user = AuthService.authenticate_user(db, email=credentials.email, password=credentials.password)
    user.last_login_at = datetime.now()
    try:
        login_rec = UserLoginHistory(
            user_id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            ip_address=request.client.host if request and request.client else None,
            user_agent=request.headers.get("user-agent") if request else None,
            logged_in_at=datetime.now(),
        )
        db.add(login_rec)
        db.commit()
        db.refresh(user)
    except Exception as e:
        logger.warning("Could not record login history: %s", e)
        db.commit()

    access_token = create_access_token(
        subject=user.id,
        extra_claims={"email": user.email, "role": user.role}
    )
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse.model_validate(user)
    )


@router.post("/token", response_model=Token)
def login_form(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """OAuth2 compatible token login for Swagger UI documentation."""
    user = AuthService.authenticate_user(db, email=form_data.username, password=form_data.password)
    user.last_login_at = datetime.now()
    try:
        login_rec = UserLoginHistory(
            user_id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            ip_address=request.client.host if request and request.client else None,
            user_agent=request.headers.get("user-agent") if request else None,
            logged_in_at=datetime.now(),
        )
        db.add(login_rec)
        db.commit()
        db.refresh(user)
    except Exception as e:
        logger.warning("Could not record login history: %s", e)
        db.commit()

    access_token = create_access_token(
        subject=user.id,
        extra_claims={"email": user.email, "role": user.role}
    )
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse.model_validate(user)
    )


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(req: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Send a secure, short-lived password reset verification code."""
    AuthService.send_password_reset_code(db, email=req.email)
    return MessageResponse(
        message="A verification code was sent to your registered email address."
    )


@router.post("/verify-reset-code", response_model=MessageResponse)
def verify_reset_code(req: VerifyPasswordResetCodeRequest, db: Session = Depends(get_db)):
    AuthService.verify_password_reset_code(db, email=req.email, code=req.code)
    return MessageResponse(message="Verification code accepted. You may now set a new password.")


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)):
    """Update the password after successful verification of the email code."""
    AuthService.reset_password(db, email=req.email, new_password=req.new_password)
    return MessageResponse(
        message="Your password has been reset successfully. You can now log in with your new password."
    )


@router.get("/me", response_model=UserResponse)
def read_current_user(current_user: User = Depends(get_current_user)):
    """Get current authenticated user profile."""
    return UserResponse.model_validate(current_user)
