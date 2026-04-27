import time
import os

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from redis.asyncio import Redis

from database import redis_cache
from services.auth_service import auth_service


RATE_LIMITS = {
    "anonymous": (2, 60),
    "authenticated": (10, 60),
}
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")
optional_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)


def get_redis_client() -> Redis:
    return redis_cache.get_client()


async def get_current_subject(token: str = Depends(oauth2_scheme)) -> str:
    payload = auth_service.decode_token(token, expected_type="access")
    return str(payload["sub"])


async def get_optional_subject(token: str | None = Depends(optional_oauth2_scheme)) -> str | None:
    if token is None:
        return None
    payload = auth_service.decode_token(token, expected_type="access")
    return str(payload["sub"])


async def rate_limit(request: Request, user_id: str | None, redis_client: Redis) -> None:
    if not RATE_LIMIT_ENABLED:
        return

    identity = user_id or request.client.host
    limit_type = "authenticated" if user_id else "anonymous"
    limit, period = RATE_LIMITS[limit_type]
    key = f"rate_limit:{limit_type}:{request.url.path}:{identity}"

    now = int(time.time())
    window_start = now - period

    await redis_client.zremrangebyscore(key, min=0, max=window_start)
    request_count = await redis_client.zcard(key)
    if request_count >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests.",
        )

    member = f"{now}:{request_count + 1}"
    await redis_client.zadd(key, {member: now})
    await redis_client.expire(key, period)


async def rate_limit_authenticated(
    request: Request,
    user_id: str = Depends(get_current_subject),
    redis_client: Redis = Depends(get_redis_client),
) -> str:
    await rate_limit(request=request, user_id=user_id, redis_client=redis_client)
    return user_id


async def rate_limit_anonymous(
    request: Request,
    redis_client: Redis = Depends(get_redis_client),
) -> None:
    await rate_limit(request=request, user_id=None, redis_client=redis_client)
