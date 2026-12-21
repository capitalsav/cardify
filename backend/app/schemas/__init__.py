"""API schemas (Pydantic), one module per resource, mirroring app/models/."""

from app.schemas.user import UserCreate, UserLogin, UserRead

__all__ = ["UserCreate", "UserLogin", "UserRead"]
