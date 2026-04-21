from uuid import UUID, uuid4

from fastapi import HTTPException, status

from repository.book_repository import book_repository
from schemas.book import BookCreate, BookResponse, BookStatus


class BookService:
    async def get_books(
        self,
        status_filter: BookStatus | None = None,
        author: str | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
    ) -> list[BookResponse]:
        books = await book_repository.list_books(
            status_filter=status_filter,
            author=author,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return [BookResponse.model_validate(book) for book in books]

    async def get_book_by_id(
        self,
        book_id: UUID,
        status_filter: BookStatus | None = None,
        author: str | None = None,
    ) -> BookResponse:
        book = await book_repository.get_book(book_id)
        if book is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found.",
            )

        if status_filter is not None and book["status"] != status_filter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found.",
            )

        if author is not None and book["author"].casefold() != author.strip().casefold():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found.",
            )

        return BookResponse.model_validate(book)

    async def create_book(self, payload: BookCreate) -> BookResponse:
        book_data = payload.model_dump()
        book_data["id"] = uuid4()
        created_book = await book_repository.add_book(book_data)
        return BookResponse.model_validate(created_book)

    async def delete_book(self, book_id: UUID) -> None:
        await book_repository.delete_book(book_id)


book_service = BookService()
