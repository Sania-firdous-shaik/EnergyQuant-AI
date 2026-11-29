from base64 import b64decode, b64encode
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
import secrets

import jwt

SECRET = os.getenv("JWT_SECRET") or secrets.token_urlsafe(48)
if os.getenv("APP_ENV") == "production" and len(os.getenv("JWT_SECRET", "")) < 32:
    raise RuntimeError("Production requires a JWT_SECRET of at least 32 characters.")


def hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return b64encode(salt + digest).decode()


def verify(password, stored):
    return hmac.compare_digest(stored, hash_password(password, b64decode(stored)[:16]))


def issue(email):
    return jwt.encode({"sub": email, "exp": datetime.now(timezone.utc) + timedelta(hours=8),
                       "iss": "energyquant"}, SECRET, algorithm="HS256")


def decode(token):
    return jwt.decode(token, SECRET, algorithms=["HS256"], issuer="energyquant", options={"require": ["exp", "sub"]})["sub"]
