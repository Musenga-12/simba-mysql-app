import uuid

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, EmailStr, Field

from auth_utils import create_token, get_bearer_user, hash_password, normalize_user, verify_password
from db import execute, fetch_one

router = APIRouter()


class RegisterBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str = Field(min_length=1)
    phone: str = ""


class LoginBody(BaseModel):
    email: EmailStr
    password: str


class ProfileBody(BaseModel):
    full_name: str = ""
    phone: str = ""
    address: str = ""
    city: str = "Kigali"


def auth_response(user):
    token = create_token(user["id"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user["id"], "email": user["email"]},
        "profile": user,
    }


@router.post("/register")
def register(body: RegisterBody):
    email = body.email.lower().strip()
    existing = fetch_one("SELECT id FROM users WHERE email = %s", (email,))
    if existing:
        raise HTTPException(status_code=409, detail="Email is already registered")

    user_id = str(uuid.uuid4())
    execute(
        """
        INSERT INTO users (id, email, password_hash, full_name, role, phone, city)
        VALUES (%s, %s, %s, %s, 'buyer', %s, 'Kigali')
        """,
        (user_id, email, hash_password(body.password), body.full_name.strip(), body.phone.strip()),
    )
    user = fetch_one(
        """
        SELECT id, email, full_name, role, phone, address, city, created_at
        FROM users
        WHERE id = %s
        """,
        (user_id,),
    )
    return auth_response(normalize_user(user))


@router.post("/login")
def login(body: LoginBody):
    user = fetch_one(
        """
        SELECT id, email, password_hash, full_name, role, phone, address, city, created_at
        FROM users
        WHERE email = %s
        """,
        (body.email.lower().strip(),),
    )
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return auth_response(normalize_user(user))


@router.get("/me")
def me(authorization: str | None = Header(default=None)):
    return get_bearer_user(authorization)


@router.put("/profile")
def update_profile(body: ProfileBody, authorization: str | None = Header(default=None)):
    user = get_bearer_user(authorization)
    execute(
        """
        UPDATE users
        SET full_name = %s, phone = %s, address = %s, city = %s
        WHERE id = %s
        """,
        (
            body.full_name.strip(),
            body.phone.strip(),
            body.address.strip(),
            body.city.strip() or "Kigali",
            user["id"],
        ),
    )
    updated = fetch_one(
        """
        SELECT id, email, full_name, role, phone, address, city, created_at
        FROM users
        WHERE id = %s
        """,
        (user["id"],),
    )
    return normalize_user(updated)
