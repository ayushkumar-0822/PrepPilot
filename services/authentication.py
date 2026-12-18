"""
User registration and login.

Passwords are never stored. We store:
  * a random 16-byte salt (different for every user), and
  * PBKDF2-HMAC-SHA256(password, salt, 200,000 iterations).
To check a login we hash the typed password with the stored salt and compare
the two hashes with hmac.compare_digest (constant-time comparison).
"""

import hashlib
import hmac
import re
import secrets

from database.db_manager import execute, fetch_one, transaction

PBKDF2_ITERATIONS = 200_000
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


class AuthError(Exception):
    """Raised with a user-friendly message when registration/login fails."""


def hash_password(password, salt=None):
    """Return (hash_hex, salt_hex). A new salt is generated if none is given."""
    if salt is None:
        salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(salt), PBKDF2_ITERATIONS)
    return digest.hex(), salt


def verify_password(password, stored_hash, salt):
    new_hash, _ = hash_password(password, salt)
    return hmac.compare_digest(new_hash, stored_hash)


def validate_password_strength(password):
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain at least one letter and one number."
    return None


def validate_registration(full_name, email, password, confirm_password, course, semester):
    """Return a list of error messages (empty list means the input is valid)."""
    errors = []
    if len(full_name.strip()) < 2:
        errors.append("Please enter your full name.")
    if not EMAIL_PATTERN.match(email.strip()):
        errors.append("Please enter a valid email address.")
    strength_error = validate_password_strength(password)
    if strength_error:
        errors.append(strength_error)
    if password != confirm_password:
        errors.append("Passwords do not match.")
    if not course.strip():
        errors.append("Please enter your course or degree.")
    if semester is None or not (1 <= int(semester) <= 12):
        errors.append("Semester must be between 1 and 12.")
    return errors


def register_user(full_name, email, password, confirm_password, course, semester,
                  load_sample_questions=True):
    """Create a new user. Returns the new user id or raises AuthError."""
    errors = validate_registration(full_name, email, password, confirm_password, course, semester)
    if errors:
        raise AuthError(" ".join(errors))

    email = email.strip().lower()
    if fetch_one("SELECT id FROM users WHERE email = ?", (email,)):
        raise AuthError("An account with this email already exists. Please log in.")

    password_hash, salt = hash_password(password)
    with transaction() as conn:
        cursor = conn.execute(
            "INSERT INTO users (full_name, email, password_hash, salt, course, semester) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (full_name.strip(), email, password_hash, salt, course.strip(), int(semester)),
        )
        user_id = cursor.lastrowid
        conn.execute("INSERT INTO user_settings (user_id) VALUES (?)", (user_id,))

    if load_sample_questions:
        # Imported here to avoid a circular import at module load time
        from services.question_service import load_sample_question_bank
        load_sample_question_bank(user_id)
    return user_id


def login_user(email, password):
    """Return the user row (dict) on success, otherwise raise AuthError."""
    user = fetch_one("SELECT * FROM users WHERE email = ?", (email.strip().lower(),))
    # The same message is used for both cases so attackers cannot discover registered emails
    if not user or not verify_password(password, user["password_hash"], user["salt"]):
        raise AuthError("Incorrect email or password.")
    return user


def get_user(user_id):
    return fetch_one("SELECT id, full_name, email, course, semester, created_at FROM users WHERE id = ?",
                     (user_id,))


def update_profile(user_id, full_name, course, semester):
    if len(full_name.strip()) < 2 or not course.strip():
        raise AuthError("Name and course cannot be empty.")
    execute("UPDATE users SET full_name = ?, course = ?, semester = ? WHERE id = ?",
            (full_name.strip(), course.strip(), int(semester), user_id))


def change_password(user_id, current_password, new_password, confirm_password):
    user = fetch_one("SELECT password_hash, salt FROM users WHERE id = ?", (user_id,))
    if not user or not verify_password(current_password, user["password_hash"], user["salt"]):
        raise AuthError("Current password is incorrect.")
    strength_error = validate_password_strength(new_password)
    if strength_error:
        raise AuthError(strength_error)
    if new_password != confirm_password:
        raise AuthError("New passwords do not match.")
    new_hash, new_salt = hash_password(new_password)
    execute("UPDATE users SET password_hash = ?, salt = ? WHERE id = ?", (new_hash, new_salt, user_id))
