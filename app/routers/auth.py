from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import COOKIE_SECURE, TOKEN_HOURS
from app.database import get_db
from app.dependencies import get_current_user
from app.models import EmailCode, User
from app.schemas import ResendCode, UserCreate, UserLogin, UserOut, VerifyCode
from app.services.email import send_code
from app.services.limits import (
    limit_by_ip,
    login_limit,
    resend_limit,
    signup_limit,
    verify_limit,
)
from app.services.otp import code_matches, generate_code, hash_code
from app.services.security import (
    DUMMY_HASH,
    create_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

CODE_LIFETIME = timedelta(minutes=10)
RESEND_WAIT = timedelta(seconds=60)
MAX_ATTEMPTS = 5


def find_user(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))


def issue_code(db: Session, user: User, tasks: BackgroundTasks) -> None:
    code = generate_code()
    db.merge(
        EmailCode(
            user_id=user.id,
            code_hash=hash_code(user.id, code),
            expires_at=datetime.now(timezone.utc) + CODE_LIFETIME,
            attempts=0,
        )
    )
    db.commit()
        # Sent after the response, so a slow email service does not hold up the user
    tasks.add_task(send_code, user.email, code)


def set_login_cookie(response: Response, user: User) -> None:
    response.set_cookie(
        key="access_token",
        value=create_token(user.id),
        max_age=TOKEN_HOURS * 3600,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
    )


@router.post(
    "/signup",
    response_model=UserOut,
    status_code=201,
    dependencies=[limit_by_ip(signup_limit)],
)
def signup(
    data: UserCreate, tasks: BackgroundTasks, db: Session = Depends(get_db)
):
    user = User(
        email=data.email.lower(),
        password_hash=hash_password(data.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered")
    issue_code(db, user, tasks)
    return user


@router.post(
    "/verify", response_model=UserOut, dependencies=[limit_by_ip(verify_limit)]
)
def verify(data: VerifyCode, response: Response, db: Session = Depends(get_db)):
    invalid = HTTPException(status_code=400, detail="Invalid or expired code")
    user = find_user(db, data.email)
    if user is None or user.is_verified:
        raise invalid

    record = db.get(EmailCode, user.id, with_for_update=True)
    if (
        record is None
        or record.attempts >= MAX_ATTEMPTS
        or record.expires_at < datetime.now(timezone.utc)
    ):
        raise invalid

    if not code_matches(user.id, data.code, record.code_hash):
        record.attempts += 1
        db.commit()
        raise invalid

    user.is_verified = True
    db.delete(record)
    db.commit()
    set_login_cookie(response, user)
    return user


@router.post("/resend", dependencies=[limit_by_ip(resend_limit)])
def resend(
    data: ResendCode, tasks: BackgroundTasks, db: Session = Depends(get_db)
):
    user = find_user(db, data.email)
    if user is not None and not user.is_verified:
        record = db.get(EmailCode, user.id)
        now = datetime.now(timezone.utc)
        if record is None or now >= record.expires_at - CODE_LIFETIME + RESEND_WAIT:
            issue_code(db, user, tasks)
    return {"message": "If this account needs verifying, a code is on its way."}


@router.post("/login", response_model=UserOut, dependencies=[limit_by_ip(login_limit)])
def login(data: UserLogin, response: Response, db: Session = Depends(get_db)):
    user = find_user(db, data.email)
    saved_hash = user.password_hash if user else DUMMY_HASH
    password_ok = verify_password(data.password, saved_hash)
    if user is None or not password_ok:
        raise HTTPException(status_code=401, detail="Wrong email or password")
    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Email not verified")
    set_login_cookie(response, user)
    return user


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(
        "access_token", httponly=True, secure=COOKIE_SECURE, samesite="lax"
    )
    return {"message": "Logged out"}