from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.dependencies import get_current_user, get_current_user_or_none
from app.models import User
from app.schemas.auth import LoginInput, RegisterInput, UserPublic
from app.services.sessions import (
    InvalidCredentialsError,
    AccountLockedError,
    authenticate_user,
    create_user_session,
    delete_user_session,
)
from app.services.users import EmailAlreadyRegisteredError, register_user
from app.templating import templates

from datetime import datetime, UTC


router = APIRouter(tags=["Authentication"])

OptionalUser = Annotated[User | None, Depends(get_current_user_or_none)]
DbSession = Annotated[AsyncSession, Depends(get_session)]


def render(
    request: Request,
    name: str,
    title: str,
    status_code: int = 200,
    **context,
):
    return templates.TemplateResponse(
        request=request,
        name=name,
        status_code=status_code,
        context={"page_title": title, "user": None, **context},
    )


async def start_session(session: AsyncSession, user: User) -> RedirectResponse:
    token = await create_user_session(session, user)
    response = RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_lifetime_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )
    return response


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request, user: OptionalUser):
    if user is not None:
        return RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
    return render(request, "register.html", "Register")


@router.post("/register")
async def register(
    request: Request,
    session: DbSession,
    display_name: Annotated[str, Form()] = "",
    email: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
):
    form = {"display_name": display_name, "email": email}

    try:
        data = RegisterInput(
            display_name=display_name,
            email=email,
            password=password,
        )
    except ValidationError:
        return render(
            request,
            "register.html",
            "Register",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            error=(
                "Check your details: the name must be 1-100 characters, "
                "the email must be valid, and the password must be "
                "15-128 characters."
            ),
            form=form,
        )

    try:
        user = await register_user(session, data)
    except EmailAlreadyRegisteredError:
        return render(
            request,
            "register.html",
            "Register",
            status.HTTP_409_CONFLICT,
            error="An account with this email already exists.",
            form=form,
        )

    return await start_session(session, user)


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, user: OptionalUser):
    if user is not None:
        return RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
    return render(request, "login.html", "Log in")


@router.post("/login")
async def login(
    request: Request,
    session: DbSession,
    email: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
):
    form = {"email": email}

    try:
        data = LoginInput(email=email, password=password)
        user = await authenticate_user(session, data)
    except AccountLockedError as exc:
        now = datetime.now(UTC)
        remaining_seconds = max(0, int((exc.locked_until - now).total_seconds()))
        return render(
            request,
            "login.html",
            "Log in",
            status.HTTP_429_TOO_MANY_REQUESTS,
            lockout_seconds=remaining_seconds,
            form=form,
        )
    except (ValidationError, InvalidCredentialsError):
        return render(
            request,
            "login.html",
            "Log in",
            status.HTTP_401_UNAUTHORIZED,
            error="Invalid email or password.",
            form=form,
        )

    return await start_session(session, user)


@router.post("/logout")
async def logout(request: Request, session: DbSession):
    token = request.cookies.get(settings.session_cookie_name)

    if token:
        await delete_user_session(session, token)

    response = RedirectResponse("/login", status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
    )
    return response


@router.get("/me", response_model=UserPublic)
async def me(current_user: Annotated[User, Depends(get_current_user)]):
    return current_user