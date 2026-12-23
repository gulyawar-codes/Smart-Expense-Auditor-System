from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

MAX_EMAIL_LENGTH = 180


class LoginRequest(BaseModel):
    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={"example": {"email": "e102@company.com"}},
    )

    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def strip_and_validate_email(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                raise ValueError("Email is required")
            if len(stripped) > MAX_EMAIL_LENGTH:
                raise ValueError(f"Email must be at most {MAX_EMAIL_LENGTH} characters")
            return stripped
        return value


class LoginResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 102,
                "name": "Rahul Mehta",
                "email": "e102@company.com",
                "grade": "JUNIOR",
                "department": "Sales",
                "role": "EMPLOYEE",
            }
        }
    )

    id: int
    name: str
    email: EmailStr
    grade: str
    department: str
    role: str
