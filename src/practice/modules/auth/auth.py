from fastapi import HTTPException, APIRouter, Depends
import jwt
import time
from typing import Annotated
import hashlib
import secrets

from sqlalchemy.ext.asyncio import AsyncSession

from practice.config import config
from practice.infrastructure.db.engine import get_session

router = APIRouter()

def generate_jwt(payload: dict, secret: str, alg: str) -> str:
    return jwt.encode(
        payload=payload,
        key=secret,
        algorithm=alg
    )

@router.post('/login')
async def login(
    request: GetToken,
    session: Annotated[AsyncSession, Depends(get_session)]
):
    user = users.get(request.user_id, None)
    if user is None:
        raise HTTPException(status_code=400)
    if user.hashed_pass != hashlib.sha256(request.password.encode()).digest().hex():
        raise HTTPException(status_code=400, detail={"msg": "invalid password"})
    payload = {
        'sub': str(user.user_id), 
        'role': user.role, 
        'exp': time.time() + config.jwt.access_token_ttl_seconds
    }
    access_token = generate_jwt(
        payload=payload, 
        secret=config.jwt.signing_key,
        alg=config.jwt.algorithm,
    )
    refresh_token = secrets.token_bytes(32)
    refresh_storage[hashlib.sha256(refresh_token).digest()] = user.user_id
    return {
        'access_token': access_token,
        'refresh_token': refresh_token.hex()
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
    


