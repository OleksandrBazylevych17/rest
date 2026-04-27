from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from dependencies import rate_limit_anonymous
from schemas.auth import RefreshTokenRequest, TokenResponse
from services.auth_service import auth_service


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/token", response_model=TokenResponse, status_code=status.HTTP_200_OK)
async def create_access_token(
    _: None = Depends(rate_limit_anonymous),
    form_data: OAuth2PasswordRequestForm = Depends(),
) -> TokenResponse:
    subject = auth_service.authenticate_user(form_data.username, form_data.password)
    access_token, refresh_token = auth_service.create_token_pair(subject)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/refresh", response_model=TokenResponse, status_code=status.HTTP_200_OK)
async def refresh_access_token(
    payload: RefreshTokenRequest,
    _: None = Depends(rate_limit_anonymous),
) -> TokenResponse:
    access_token, refresh_token = auth_service.refresh_access_token(payload.refresh_token)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)
