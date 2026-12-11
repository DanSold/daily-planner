from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.models import User, UserSession
from app.schemas.auth import LoginInput
from app.security import (
    DUMMY_PASSWORD_HASH,
    generate_session_token,
    hash_session_token,
    verify_password,
)


class InvalidCredentialsError(Exception):
    pass


class AccountLockedError(Exception):
    def __init__(self, locked_until: datetime):
        self.locked_until = locked_until
        super().__init__(f"Account locked until {locked_until}")


async def authenticate_user(
    session: AsyncSession,
    data: LoginInput,
) -> User:
    result = await session.execute(
        select(User)
        .where(User.email == str(data.email))
        .with_for_update()
    )
    user = result.scalar_one_or_none()
    now = datetime.now(UTC)

    # 1. Якщо юзера немає
    if user is None:
        await run_in_threadpool(
            verify_password,
            data.password,
            DUMMY_PASSWORD_HASH,
        )
        await session.rollback()
        raise InvalidCredentialsError()

    # 2. Якщо акаунт уже заблокований
    if (
        user.login_locked_until is not None
        and user.login_locked_until > now
    ):
        # ⚠️ КРИТИЧНО: зберігаємо значення в окрему змінну ДО rollback!
        locked_until_dt = user.login_locked_until

        await run_in_threadpool(
            verify_password,
            data.password,
            DUMMY_PASSWORD_HASH,
        )
        await session.rollback()
        # Передаємо збережену змінну, а не звертаємось до user після rollback
        raise AccountLockedError(locked_until_dt)

    # 3. Якщо час блокування минув — скидаємо блокування
    if user.login_locked_until is not None:
        user.failed_login_attempts = 0
        user.login_locked_until = None

    # 4. Перевірка пароля
    is_valid = await run_in_threadpool(
        verify_password,
        data.password,
        user.password_hash,
    )

    # 5. Якщо пароль неправильний
    if not is_valid:
        user.failed_login_attempts += 1

        if user.failed_login_attempts >= settings.login_max_failed_attempts:
            user.failed_login_attempts = 0
            lockout_time = now + timedelta(minutes=settings.login_lockout_minutes)
            user.login_locked_until = lockout_time
            await session.commit()
            raise AccountLockedError(lockout_time)

        await session.commit()
        raise InvalidCredentialsError()

    # 6. Успішний вхід
    user.failed_login_attempts = 0
    user.login_locked_until = None
    await session.commit()

    return user


async def create_user_session(
    session: AsyncSession,
    user: User,
) -> str:
    token = generate_session_token()

    session.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_session_token(token),
            expires_at=datetime.now(UTC)
            + timedelta(days=settings.session_lifetime_days),
        )
    )
    await session.commit()

    return token


async def get_user_by_session_token(
    session: AsyncSession,
    token: str,
) -> User | None:
    result = await session.execute(
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            UserSession.token_hash == hash_session_token(token),
            UserSession.expires_at > datetime.now(UTC),
        )
    )
    return result.scalar_one_or_none()


async def delete_user_session(
    session: AsyncSession,
    token: str,
) -> None:
    await session.execute(
        delete(UserSession).where(
            UserSession.token_hash == hash_session_token(token)
        )
    )
    await session.commit()