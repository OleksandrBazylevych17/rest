import re
from typing import Protocol

from bson.errors import InvalidId
from motor.motor_asyncio import AsyncIOMotorCollection
from pydantic_mongo import PydanticObjectId
from pymongo import ASCENDING, DESCENDING

from database import mongo_database
from schemas.book import BookCreate, BookResponse, BookStatus, BookUpdate


class BookRepository(Protocol):
    async def list_books(
        self,
        status_filter: BookStatus | None = None,
        author: str | None = None,
        sort_by: str = "title",
        sort_order: str = "asc",
        limit: int = 10,
        offset: int = 0,
    ) -> tuple[list[BookResponse], int]:
        ...

    async def get_book(self, book_id: str) -> BookResponse | None:
        ...

    async def add_book(self, payload: BookCreate) -> BookResponse:
        ...

    async def update_book(self, book_id: str, payload: BookUpdate) -> BookResponse | None:
        ...

    async def delete_book(self, book_id: str) -> bool:
        ...


class MongoBookRepository:
    def __init__(self, collection: AsyncIOMotorCollection) -> None:
        self.collection = collection

    @staticmethod
    def _build_filters(status_filter: BookStatus | None, author: str | None) -> dict[str, object]:
        filters: dict[str, object] = {}
        if status_filter is not None:
            filters["status"] = status_filter.value
        if author is not None:
            filters["author"] = {"$regex": f"^{re.escape(author.strip())}$", "$options": "i"}
        return filters

    @staticmethod
    def _parse_id(book_id: str) -> PydanticObjectId:
        try:
            return PydanticObjectId(book_id)
        except InvalidId as error:
            raise ValueError("Invalid book id.") from error

    async def list_books(
        self,
        status_filter: BookStatus | None = None,
        author: str | None = None,
        sort_by: str = "title",
        sort_order: str = "asc",
        limit: int = 10,
        offset: int = 0,
    ) -> tuple[list[BookResponse], int]:
        filters = self._build_filters(status_filter=status_filter, author=author)
        direction = DESCENDING if sort_order == "desc" else ASCENDING
        sort_field = "_id" if sort_by == "id" else sort_by

        total = await self.collection.count_documents(filters)
        cursor = self.collection.find(filters).sort([(sort_field, direction), ("_id", direction)]).skip(offset).limit(limit)
        documents = await cursor.to_list(length=limit)
        return [BookResponse.model_validate(document) for document in documents], total

    async def get_book(self, book_id: str) -> BookResponse | None:
        document = await self.collection.find_one({"_id": self._parse_id(book_id)})
        if document is None:
            return None
        return BookResponse.model_validate(document)

    async def add_book(self, payload: BookCreate) -> BookResponse:
        document = payload.model_dump()
        result = await self.collection.insert_one(document)
        created_document = {**document, "_id": result.inserted_id}
        return BookResponse.model_validate(created_document)

    async def update_book(self, book_id: str, payload: BookUpdate) -> BookResponse | None:
        updates = payload.model_dump()
        result = await self.collection.update_one(
            {"_id": self._parse_id(book_id)},
            {"$set": updates},
        )
        if result.matched_count == 0:
            return None
        return await self.get_book(book_id)

    async def delete_book(self, book_id: str) -> bool:
        response = await self.collection.delete_one({"_id": self._parse_id(book_id)})
        return response.deleted_count > 0


def get_book_repository() -> BookRepository:
    database = mongo_database.get_database()
    return MongoBookRepository(database["books"])
