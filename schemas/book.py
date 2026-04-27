from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator
from pydantic_mongo import PydanticObjectId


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


class BookUpdate(BookBase):
    pass


class BookResponse(BookBase):
    id: PydanticObjectId = Field(validation_alias="_id", serialization_alias="id")

    model_config = ConfigDict(populate_by_name=True)

    @field_serializer("id")
    def serialize_id(self, value: PydanticObjectId) -> str:
        return str(value)


class BooksPage(BaseModel):
    items: list[BookResponse]
    limit: int
    offset: int
    total: int
