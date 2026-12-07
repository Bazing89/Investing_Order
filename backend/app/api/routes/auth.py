from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select

from app.api.deps import DbSession
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas import LoginRequest, Token, UserCreate, UserRead
from app.services.accounts import is_closed

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(data: UserCreate, db: DbSession) -> User:
    # emails are stored lowercase so the same email can't sign up twice with different casing
    email = data.email.lower()

    # check first so a duplicate gets a clean 409 instead of a db error
    if await db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=data.email.lower(),
        # argon2 is slow, so it runs in a thread instead of blocking other requests
        hashed_password=await run_in_threadpool(hash_password, data.password),
        name=data.name,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


# same error for an unknown email and a wrong password so accounts can't be probed
@router.post("/login", response_model=Token)
async def login(data: LoginRequest, db: DbSession) -> Token:
    user = await db.scalar(select(User).where(User.email == data.email.lower()))

    password_ok = user is not None and await run_in_threadpool(
        verify_password, data.password, user.hashed_password
    )

    if not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # only said after the right password, so it can't be used to find out who left
    if is_closed(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account was closed when you left the company. Ask an admin if you "
            "need it reopened.",
        )

    return Token(access_token=create_access_token(str(user.user_id)))
