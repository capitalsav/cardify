"""API schemas (Pydantic), one module per resource, mirroring app/models/."""

from app.schemas.card import CardContent, GeneratedCard
from app.schemas.user import UserCreate, UserLogin, UserRead

__all__ = ["CardContent", "GeneratedCard", "UserCreate", "UserLogin", "UserRead"]
