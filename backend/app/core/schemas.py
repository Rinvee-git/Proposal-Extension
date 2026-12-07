from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class View(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    uuid: str
    created_at: datetime
    updated_at: datetime


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class SectionSpec(BaseModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,47}$")
    label: str = Field(min_length=1, max_length=100)


class PlaceholderSchema(BaseModel):
    sections: list[SectionSpec] = Field(min_length=1, max_length=30)


class DocumentView(View):
    kind: str
    original_name: str
    mime_type: str
    size_bytes: int
    sha256: str


class TemplateView(View):
    name: str
    version: str
    placeholder_schema: PlaceholderSchema
    is_active: bool
