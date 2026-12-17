from hashlib import sha256
from hmac import compare_digest
from time import time

from fastapi import HTTPException, Request

from app.core.config import Grant, get_settings


def identity(request: Request) -> Grant:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() == "bearer" and len(token) >= 32:
        digest = sha256(token.encode()).hexdigest()
        for grant in get_settings().access_grants:
            if compare_digest(digest, grant.digest) and grant.expires > time():
                return grant
    raise HTTPException(401, "Valid bearer token required")


def authorize(grant: Grant, repo: str) -> None:
    if repo.lower() not in {r.lower() for r in grant.repositories}:
        raise HTTPException(403, "Repository access denied")
