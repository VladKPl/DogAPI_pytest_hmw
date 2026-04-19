from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UserOutSchema(StrictModel):
    id: UUID
    username: str = Field(min_length=1, max_length=64)
    is_active: bool = Field(default=True)


class UsersOutSchema(StrictModel):
    data: list[UserOutSchema] = Field(default_factory=list)
    count: int = Field(ge=0)


class ItemOutSchema(StrictModel):
    id: UUID
    title: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=500)
    user_id: UUID


class ItemsOutSchema(StrictModel):
    data: list[ItemOutSchema] = Field(default_factory=list)
    count: int = Field(ge=0)


class StatusResponseSchema(StrictModel):
    status: Literal["OK", "deleted"] = Field(...)


class ErrorResponseSchema(StrictModel):
    detail: str = Field(min_length=1)


class MethodNotAllowedResponseSchema(StrictModel):
    detail: Literal["Method Not Allowed"] = Field(...)


class ValidationErrorItemSchema(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: str = Field(min_length=1)
    loc: list[Any] = Field(min_length=1)
    msg: str = Field(min_length=1)
    input: Any | None = None


class ValidationErrorResponseSchema(StrictModel):
    detail: list[ValidationErrorItemSchema] = Field(min_length=1)
