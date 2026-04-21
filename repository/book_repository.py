from copy import deepcopy
from typing import Any
from uuid import UUID

from models.book_store import BOOKS
from schemas.book import BookStatus


class BookRepository:
    async def list_books(
        self,
        status_filter: BookStatus | None = None,
        author: str | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
    ) -> list[dict[str, Any]]:
        items = [deepcopy(book) for book in BOOKS]

        if status_filter is not None:
            items = [book for book in items if book["status"] == status_filter]

        if author is not None:
            normalized_author = author.strip().casefold()
            items = [
                book for book in items if book["author"].casefold() == normalized_author
            ]

        if sort_by is not None:
            reverse = sort_order == "desc"
            items.sort(key=lambda book: book[sort_by], reverse=reverse)

        return items

    async def get_book(self, book_id: UUID) -> dict[str, Any] | None:
        for book in BOOKS:
            if book["id"] == book_id:
                return deepcopy(book)
        return None

    async def add_book(self, book_data: dict[str, Any]) -> dict[str, Any]:
        BOOKS.append(book_data)
        return deepcopy(book_data)

    async def delete_book(self, book_id: UUID) -> None:
        for index, book in enumerate(BOOKS):
            if book["id"] == book_id:
                BOOKS.pop(index)
                break


book_repository = BookRepository()
