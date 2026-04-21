from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BookStatus(StrEnum):
    AVAILABLE = "available"
    BORROWED = "borrowed"


class BookBase(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    author: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=2000)
    status: BookStatus
    year: int = Field(ge=0, le=2100)

    @field_validator("title", "author", "description")
    @classmethod
    def strip_and_validate(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Field must not be blank.")
        return normalized


class BookCreate(BookBase):
    pass


class BookResponse(BookBase):
    id: UUID

    model_config = ConfigDict(from_attributes=True)


class BooksPage(BaseModel):
    items: list[BookResponse]
    total: int
    limit: int
    offset: int
