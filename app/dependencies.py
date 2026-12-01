from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.models import User
from app.services.sessions import get_user_by_session_token


class LoginRequired(Exception):
    pass


async def get_current_user_or_none(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> User | None:
    token = request.cookies.get(settings.session_cookie_name)

    if not token:
        return None

    return await get_user_by_session_token(session, token)


async def get_current_user(
    user: Annotated[User | None, Depends(get_current_user_or_none)],
) -> User:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated.",
        )
    return user


async def get_page_user(
    user: Annotated[User | None, Depends(get_current_user_or_none)],
) -> User:
    if user is None:
        raise LoginRequired()
    return user