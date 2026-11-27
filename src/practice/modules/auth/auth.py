from fastapi import HTTPException, APIRouter, Depends, status
import jwt
import time
from typing import Annotated
import hashlib
import secrets
import asyncio
from loguru import logger
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError


from practice.config import config
from practice.modules.auth.schemas import LoginRequest
from practice.modules.users.service import get_user_service, UserService
router = APIRouter()

def generate_jwt(payload: dict, secret: str, alg: str) -> str:
    return

password_hasher = PasswordHasher()
DUMMY_HASH = password_hasher.hash(secrets.token_urlsafe(32))

@router.post("/login")
async def login(
    request: LoginRequest,
    user_service: Annotated[UserService, Depends(get_user_service)],
):
    user = await user_service.get_user_by_username(username=request.username)
    stored_hash = user.password_hash if user is not None else None

    try:
        password_ok = await asyncio.to_thread(
            password_hasher.verify,
            stored_hash if stored_hash is not None else DUMMY_HASH,
            request.password.get_secret_value(),
        )
    except VerifyMismatchError:
        password_ok = False
    except (InvalidHashError, VerificationError):
        logger.error("Argon2 password verification failed")
        password_ok = False

    if stored_hash is None or not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    payload = {
        'sub': str(user.user_id), 
        'role': user.role, 
        'exp': time.time() + config.jwt.access_token_ttl_seconds
    }
    access_token = jwt.encode(
        payload=payload,
        key=config.jwt.signing_key,
        algorithm=config.jwt.algorithm
    )

    return {
        'access_token': access_token
    }

@router.post('/refresh')
async def refresh(refresh_token: str):
    try:
        hashed_refresh_token = hashlib.sha256(bytes.fromhex(refresh_token)).digest()
    except ValueError:
        raise HTTPException(status_code=400)
    user_id = refresh_storage.get(hashed_refresh_token, None)
    if user_id is None:
        raise HTTPException(status_code=400)
    user = users.get(user_id, None)
    if user is None:
        raise HTTPException(status_code=400)
    payload = {
        'sub': str(user.user_id), 
        'role': user.role, 
        'exp': time.time() + config.jwt.access_token_ttl_seconds
    }
    access_token = generate_jwt(
        payload=payload, secret=config.jwt.signing_key, alg=config.jwt.algorithm
    )
    return {"access_token": access_token}
    


