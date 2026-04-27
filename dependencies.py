from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from services.auth_service import auth_service


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


async def get_current_subject(token: str = Depends(oauth2_scheme)) -> str:
    payload = auth_service.decode_token(token, expected_type="access")
    return str(payload["sub"])
