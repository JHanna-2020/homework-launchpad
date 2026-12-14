"""Sign in with Google: verify the ID token the browser got from Google Identity Services.

Only the public client ID is needed (no client secret): Google signs the token with its own keys,
and we check the signature, audience (our client ID), issuer, expiry and that the email is verified.
"""
import os

import jwt
from jwt import PyJWKClient

GOOGLE_CERTS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ["https://accounts.google.com", "accounts.google.com"]

_jwks = PyJWKClient(GOOGLE_CERTS_URL, cache_keys=True, lifespan=3600)


def client_id() -> str | None:
    return os.getenv("GOOGLE_CLIENT_ID", "").strip() or None


class GoogleAuthError(Exception):
    pass


def verify_google_token(credential: str) -> dict:
    """Return the verified claims ({"email", "sub", ...}) or raise GoogleAuthError."""
    cid = client_id()
    if cid is None:
        raise GoogleAuthError("Google sign-in isn't set up")
    try:
        key = _jwks.get_signing_key_from_jwt(credential).key
        claims = jwt.decode(
            credential,
            key,
            algorithms=["RS256"],
            audience=cid,
            issuer=GOOGLE_ISSUERS,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
    except (jwt.PyJWTError, jwt.exceptions.PyJWKClientError) as err:
        raise GoogleAuthError("That Google sign-in couldn't be verified") from err
    email = claims.get("email")
    if not email or claims.get("email_verified") is not True:
        raise GoogleAuthError("Your Google email isn't verified")
    return claims
