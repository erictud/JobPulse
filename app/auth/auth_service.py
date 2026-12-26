# import datetime and timedelta to calculate session expiration dates
from datetime import datetime, timedelta
# import os and re for configuration and basic email validation
import os
import re

# import password hashing and cookie signing helpers
from app.auth.security import (
    generate_session_token,
    hash_password,
    sign_cookie_value,
    unsign_cookie_value,
    verify_password,
)
# import user and session repositories
from app.database.repositories import SessionRepository, UserRepository
# import .env loader so SECRET_KEY and ADMIN_EMAIL are available automatically
from app.services.email_service import load_env_file


# basic regular expression for validating user email addresses
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# validate and normalize an email string
def validate_email_address(raw_email):
    email = str(raw_email or "").strip().lower()
    if email == "" or not EMAIL_PATTERN.match(email):
        raise ValueError("Please enter a valid email address.")
    return email


# validate password minimum length and optional confirmation field
def validate_password_strength(password, confirm_password=None):
    pwd = str(password or "")
    if len(pwd) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    if confirm_password is not None and pwd != str(confirm_password):
        raise ValueError("Passwords do not match.")
    return pwd


# service handling user registration, login sessions, and account settings
class AuthService:
    def __init__(self, db_path=None, session_days=7, env_path=".env"):
        load_env_file(env_path)
        self.db_path = db_path
        self.session_days = session_days
        self.users = UserRepository(db_path=db_path)
        self.sessions = SessionRepository(db_path=db_path)

    # create a default administrator account if configured or if no admin exists yet
    def ensure_default_admin(self):
        existing_users = self.users.list_users()
        for u in existing_users:
            if u["role"] == "admin":
                return u

        admin_email = os.environ.get("ADMIN_EMAIL", "admin@jobpulse.local").strip().lower()
        admin_password = os.environ.get("ADMIN_PASSWORD", "Admin123!")
        admin_name = os.environ.get("ADMIN_NAME", "JobPulse Admin").strip()

        existing = self.users.get_by_email(admin_email)
        if existing is not None:
            return self.users.set_role(existing["id"], "admin")

        return self.users.create_user(
            email=admin_email,
            full_name=admin_name or "JobPulse Admin",
            password_hash=hash_password(admin_password),
            role="admin",
            email_alerts_enabled=True,
        )

    # register a new user account after validating all fields
    def register_user(
        self,
        email,
        full_name,
        password,
        confirm_password=None,
        role="user",
        email_alerts_enabled=True,
    ):
        clean_email = validate_email_address(email)
        clean_name = str(full_name or "").strip()
        if len(clean_name) < 2:
            raise ValueError("Full name must be at least 2 characters long.")
        validate_password_strength(password, confirm_password=confirm_password)

        if self.users.get_by_email(clean_email) is not None:
            raise ValueError("An account with this email address already exists.")

        if role not in ("user", "admin"):
            role = "user"

        pwd_hash = hash_password(password)
        return self.users.create_user(
            email=clean_email,
            full_name=clean_name,
            password_hash=pwd_hash,
            role=role,
            email_alerts_enabled=email_alerts_enabled,
        )

    # authenticate credentials and issue a signed session cookie token
    def login_user(self, email, password):
        clean_email = str(email or "").strip().lower()
        user_model = self.users.get_model_by_email(clean_email)
        if user_model is None or not verify_password(password, user_model.password_hash):
            raise ValueError("Invalid email address or password.")
        if not user_model.is_active:
            raise ValueError("This user account has been deactivated by an administrator.")

        raw_token = generate_session_token()
        expires_dt = datetime.now() + timedelta(days=self.session_days)
        expires_str = expires_dt.strftime("%Y-%m-%d %H:%M:%S")
        self.sessions.create_session(
            user_id=user_model.id,
            session_token=raw_token,
            expires_at=expires_str,
        )
        signed_cookie = sign_cookie_value(raw_token)
        return {
            "user": user_model.to_dict(),
            "session_token": raw_token,
            "cookie_value": signed_cookie,
            "expires_at": expires_str,
        }

    # resolve the logged-in user dictionary from a signed session cookie value
    def get_user_from_cookie(self, cookie_value):
        raw_token = unsign_cookie_value(cookie_value)
        if raw_token is None:
            return None
        return self.sessions.get_user_by_token(raw_token)

    # destroy an active login session given the signed cookie value
    def logout_cookie(self, cookie_value):
        raw_token = unsign_cookie_value(cookie_value)
        if raw_token is None:
            return False
        return self.sessions.delete_session(raw_token)

    # update account profile details (full name, email, and email alert toggle)
    def update_account(self, user_id, full_name, email, email_alerts_enabled=True):
        current = self.users.get_by_id(user_id)
        if current is None:
            raise ValueError("User account not found.")

        clean_name = str(full_name or "").strip()
        if len(clean_name) < 2:
            raise ValueError("Full name must be at least 2 characters long.")
        clean_email = validate_email_address(email)

        other = self.users.get_by_email(clean_email)
        if other is not None and other["id"] != int(user_id):
            raise ValueError("Another account is already using that email address.")

        return self.users.update_profile(
            user_id=user_id,
            full_name=clean_name,
            email=clean_email,
            email_alerts_enabled=bool(email_alerts_enabled),
        )

    # verify the user's current password and store a new hashed password
    def change_password(self, user_id, current_password, new_password, confirm_password=None):
        user_model = self.users.get_model_by_id(user_id)
        if user_model is None:
            raise ValueError("User account not found.")
        if not verify_password(current_password, user_model.password_hash):
            raise ValueError("Current password is incorrect.")

        validate_password_strength(new_password, confirm_password=confirm_password)
        new_hash = hash_password(new_password)
        return self.users.update_password(user_id, new_hash)
