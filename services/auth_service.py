import os
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import HTTPException, status


JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "super-secret-key")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
API_USERNAME = os.getenv("API_USERNAME", "admin")
API_PASSWORD = os.getenv("API_PASSWORD", "password")


class AuthService:
    @staticmethod
    def authenticate_user(username: str, password: str) -> str:
        if username != API_USERNAME or password != API_PASSWORD:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return username

    @staticmethod
    def _build_token(subject: str, token_type: str, expires_delta: timedelta) -> str:
        now = datetime.now(UTC)
        payload = {
            "sub": subject,
            "type": token_type,
            "iat": int(now.timestamp()),
            "exp": int((now + expires_delta).timestamp()),
        }
        return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)

    def create_token_pair(self, subject: str) -> tuple[str, str]:
        access_token = self._build_token(
            subject=subject,
            token_type="access",
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        )
        refresh_token = self._build_token(
            subject=subject,
            token_type="refresh",
            expires_delta=timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
        )
        return access_token, refresh_token

    def refresh_access_token(self, refresh_token: str) -> tuple[str, str]:
        payload = self.decode_token(refresh_token, expected_type="refresh")
        subject = payload["sub"]
        return self.create_token_pair(subject)

    @staticmethod
    def decode_token(token: str, expected_type: str) -> dict[str, object]:
        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        except jwt.InvalidTokenError as error:
            raise credentials_exception from error

        subject = payload.get("sub")
        token_type = payload.get("type")
        if not subject or token_type != expected_type:
            raise credentials_exception
        return payload


auth_service = AuthService()
