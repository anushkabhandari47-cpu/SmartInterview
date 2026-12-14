import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
import logging
import sqlalchemy

from app.models.user import User
from app.models.pending_registration import PendingRegistration
from app.models.candidate import CandidateProfile
from app.schemas.auth import UserRegister
from app.core.security import hash_password, verify_password
from app.services.email_service import EmailService

logger = logging.getLogger("smartinterview.auth")


class AuthService:
    @staticmethod
    def get_user_by_email(db: Session, email: str) -> Optional[User]:
        return db.query(User).filter(User.email == email.lower().strip()).first()

    @staticmethod
    def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
        return db.query(User).filter(User.id == user_id).first()

    @staticmethod
    def request_registration_code(db: Session, user_in: UserRegister) -> None:
        """Stage a registration and send a 6-digit email verification code."""
        clean_email = user_in.email.lower().strip()
        existing = AuthService.get_user_by_email(db, clean_email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email is already registered. Please sign in or reset your password."
            )

        code = f"{secrets.randbelow(1_000_000):06d}"
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)

        pending = db.query(PendingRegistration).filter(PendingRegistration.email == clean_email).first()
        if pending:
            pending.name = user_in.name.strip()
            pending.hashed_password = hash_password(user_in.password)
            pending.role = user_in.role or "candidate"
            pending.verification_code = hash_password(code)
            pending.expires_at = expires_at
        else:
            pending = PendingRegistration(
                email=clean_email,
                name=user_in.name.strip(),
                hashed_password=hash_password(user_in.password),
                role=user_in.role or "candidate",
                verification_code=hash_password(code),
                expires_at=expires_at,
            )
            db.add(pending)
        try:
            db.commit()
        except sqlalchemy.exc.IntegrityError as exc:
            db.rollback()
            logger.warning("IntegrityError during registration request: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )

        EmailService.send_registration_code(clean_email, user_in.name.strip(), code)

    @staticmethod
    def resend_registration_code(db: Session, email: str) -> None:
        """Resend a new verification code for a pending registration."""
        clean_email = email.lower().strip()
        pending = db.query(PendingRegistration).filter(PendingRegistration.email == clean_email).first()
        if not pending:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No pending registration found for this email. Please register again."
            )

        code = f"{secrets.randbelow(1_000_000):06d}"
        pending.verification_code = hash_password(code)
        pending.expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
        try:
            db.commit()
        except sqlalchemy.exc.IntegrityError as exc:
            db.rollback()
            logger.warning("IntegrityError during registration request: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )

        EmailService.send_registration_code(clean_email, pending.name, code)

    @staticmethod
    def confirm_registration(db: Session, email: str, code: str) -> User:
        """Verify the 6-digit code, create the user account, and send a sweet welcome email."""
        clean_email = email.lower().strip()
        pending = db.query(PendingRegistration).filter(PendingRegistration.email == clean_email).first()
        if not pending:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No pending registration found for this email. Please start registration again."
            )

        expires = pending.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > expires:
            db.delete(pending)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification code has expired. Please request a new code."
            )

        if not verify_password(code, pending.verification_code):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid verification code. Please check your email and enter the 6-digit code."
            )

        # Check again if user already exists
        existing = AuthService.get_user_by_email(db, clean_email)
        if existing:
            db.delete(pending)
            db.commit()
        raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email is already registered. Please sign in."
            )

        # Create verified User
        db_user = User(
            name=pending.name,
            email=pending.email,
            hashed_password=pending.hashed_password,
            role=pending.role or "candidate",
            welcome_email_sent=False,
        )
        db.add(db_user)
        try:
            db.commit()
        except sqlalchemy.exc.IntegrityError as exc:
            db.rollback()
            logger.warning("IntegrityError during registration request: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )
        db.refresh(db_user)

        # Create CandidateProfile
        profile = CandidateProfile(
            user_id=db_user.id,
            full_name=db_user.name,
            email=db_user.email,
            skills=[],
            experience_years=0.0,
            resume_status="not_uploaded"
        )
        db.add(profile)

        # Delete pending registration entry
        db.delete(pending)
        db_user.welcome_email_sent = True
        try:
            db.commit()
        except sqlalchemy.exc.IntegrityError as exc:
            db.rollback()
            logger.warning("IntegrityError during registration request: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )

        # Send sweet welcoming email to user's registered inbox asynchronously
        try:
            EmailService.send_welcome_email_async(db_user.email, db_user.name)
        except Exception as e:
            logger.warning("Could not dispatch welcome email: %s", e)

        return db_user

    @staticmethod
    def register_user(db: Session, user_in: UserRegister) -> User:
        """Direct registration (backward compatibility for test scripts / direct API)."""
        clean_email = user_in.email.lower().strip()
        existing = AuthService.get_user_by_email(db, clean_email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email is already registered"
            )

        hashed = hash_password(user_in.password)
        db_user = User(
            name=user_in.name.strip(),
            email=clean_email,
            hashed_password=hashed,
            role=user_in.role or "candidate",
            welcome_email_sent=True,
        )
        db.add(db_user)
        try:
            db.commit()
        except sqlalchemy.exc.IntegrityError as exc:
            db.rollback()
            logger.warning("IntegrityError during registration request: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )
        db.refresh(db_user)

        # Create linked candidate profile
        profile = CandidateProfile(
            user_id=db_user.id,
            full_name=db_user.name,
            email=db_user.email,
            skills=[],
            experience_years=0.0,
            resume_status="not_uploaded"
        )
        db.add(profile)
        try:
            db.commit()
        except sqlalchemy.exc.IntegrityError as exc:
            db.rollback()
            logger.warning("IntegrityError during registration request: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )

        # Dispatch welcome email asynchronously
        try:
            EmailService.send_welcome_email_async(db_user.email, db_user.name)
        except Exception as e:
            logger.warning("Could not dispatch welcome email: %s", e)

        return db_user

    @staticmethod
    def authenticate_user(db: Session, email: str, password: str) -> User:
        clean_email = email.lower().strip()
        user = AuthService.get_user_by_email(db, clean_email)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found. Don't have an account? Create one."
            )
        if not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect password. Please try again or reset your password."
            )
        
        # Ensure welcome email is delivered upon first login if not yet sent
        if not getattr(user, "welcome_email_sent", False):
            EmailService.send_welcome_email(user.email, user.name)
            user.welcome_email_sent = True
        try:
            db.commit()
        except sqlalchemy.exc.IntegrityError as exc:
            db.rollback()
            logger.warning("IntegrityError during registration request: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )

        return user

    @staticmethod
    def send_password_reset_code(db: Session, email: str) -> None:
        clean_email = email.lower().strip()
        user = AuthService.get_user_by_email(db, clean_email)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found with this email. Please check your email or register."
            )

        code = f"{secrets.randbelow(1_000_000):06d}"
        user.reset_token = hash_password(code)
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
        user.reset_code_verified = False
        try:
            db.commit()
        except sqlalchemy.exc.IntegrityError as exc:
            db.rollback()
            logger.warning("IntegrityError during registration request: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )

        sent = EmailService.send_password_reset_code(user.email, user.name, code)
        if not sent:
            AuthService._clear_password_reset(db, user)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to deliver password reset email. Please configure SMTP correctly.",
            )

    @staticmethod
    def verify_password_reset_code(db: Session, email: str, code: str) -> None:
        clean_email = email.lower().strip()
        user = AuthService.get_user_by_email(db, clean_email)
        if not user or not user.reset_token or not user.reset_token_expires_at:
            raise HTTPException(status_code=400, detail="Invalid or expired verification code.")

        expires = user.reset_token_expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > expires:
            AuthService._clear_password_reset(db, user)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification code has expired. Request a new code."
            )

        if not verify_password(code, user.reset_token):
            raise HTTPException(status_code=400, detail="Invalid verification code. Please check your email.")

        user.reset_code_verified = True
        try:
            db.commit()
        except sqlalchemy.exc.IntegrityError as exc:
            db.rollback()
            logger.warning("IntegrityError during registration request: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )

    @staticmethod
    def reset_password(db: Session, email: str, new_password: str) -> User:
        clean_email = email.lower().strip()
        user = AuthService.get_user_by_email(db, clean_email)
        if not user or not user.reset_code_verified or not user.reset_token_expires_at:
            raise HTTPException(status_code=400, detail="Please verify the email code before resetting the password.")

        expires = user.reset_token_expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > expires:
            AuthService._clear_password_reset(db, user)
            raise HTTPException(status_code=400, detail="Verification code has expired. Request a new code.")

        # Reject old password reuse
        if verify_password(new_password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="New password cannot be the same as your old password. Please choose a password you have never used before."
            )

        hashed = hash_password(new_password)
        user.hashed_password = hashed
        AuthService._clear_password_reset(db, user, commit=False)
        try:
            db.commit()
        except sqlalchemy.exc.IntegrityError as exc:
            db.rollback()
            logger.warning("IntegrityError during registration request: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )
        db.refresh(user)
        return user

    @staticmethod
    def _clear_password_reset(db: Session, user: User, commit: bool = True) -> None:
        user.reset_token = None
        user.reset_token_expires_at = None
        user.reset_code_verified = False
        if commit:
            try:
                db.commit()
            except sqlalchemy.exc.IntegrityError as exc:
                db.rollback()
                logger.warning("IntegrityError during registration request: %s", exc)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )

    @staticmethod
    def create_or_update_admin(db: Session, email: str, password: str, name: str = "System Administrator") -> User:
        """Create a new admin user or promote existing user to admin role."""
        clean_email = email.lower().strip()
        user = AuthService.get_user_by_email(db, clean_email)
        hashed = hash_password(password)
        if user:
            user.role = "admin"
            user.hashed_password = hashed
            if name:
                user.name = name.strip()

            try:
                db.commit()
            except sqlalchemy.exc.IntegrityError as exc:
                db.rollback()
                logger.warning("IntegrityError while updating admin account: %s", exc)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Could not update admin account due to a database integrity error."
                )

            db.refresh(user)
            logger.info("Updated existing user %s to admin role.", clean_email)
            return user
        
        admin_user = User(
            name=name.strip(),
            email=clean_email,
            hashed_password=hashed,
            role="admin",
            welcome_email_sent=True,
        )
        db.add(admin_user)
        try:
            db.commit()
        except sqlalchemy.exc.IntegrityError as exc:
            db.rollback()
            logger.warning("IntegrityError during registration request: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )
        db.refresh(admin_user)

        # Create CandidateProfile for admin if not already existing
        existing_profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == admin_user.id).first()
        if not existing_profile:
            profile = CandidateProfile(
                user_id=admin_user.id,
                full_name=admin_user.name,
                email=admin_user.email,
                skills=[],
                experience_years=0.0,
                resume_status="not_uploaded"
            )
            db.add(profile)
            try:
                db.commit()
            except sqlalchemy.exc.IntegrityError as exc:
                db.rollback()
            logger.warning("IntegrityError during registration request: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A registration request is already pending for this email."
            )
        logger.info("Created new admin user %s.", clean_email)
        return admin_user

    @staticmethod
    def seed_admin_if_configured(db: Session) -> Optional[User]:
        """Seed default admin if ADMIN_EMAIL & ADMIN_PASSWORD env vars are configured."""
        from app.core.config import ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_NAME
        if ADMIN_EMAIL and ADMIN_PASSWORD:
            return AuthService.create_or_update_admin(
                db=db,
                email=ADMIN_EMAIL,
                password=ADMIN_PASSWORD,
                name=ADMIN_NAME or "System Administrator"
            )
        return None
