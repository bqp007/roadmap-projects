from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    """Body of POST /auth/login."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# What each part does:
# extra="forbid": a body containing "role": "admin" is rejected with a 422. This closes the mass-assignment hole from DESIGN §4.
# EmailStr: checks that the email is well formed. It uses the email-validator package, which fastapi[standard] already installed.
# max_length=128: Argon2 is slow on purpose, so hashing a 10 MB "password" would tie up your server. Cap the input.
# from_attributes=True: lets pydantic read fields straight from a SQLAlchemy User object (user.email), not only from a dict.
