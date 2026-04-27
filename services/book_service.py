from fastapi import HTTPException, status
from pydantic import ValidationError

from repository.book_repository import BookRepository
from schemas.book import BookCreate, BookResponse, BookStatus, BooksPage, BookUpdate


class BookService:
    async def get_books(
        self,
        repository: BookRepository,
        status_filter: BookStatus | None = None,
        author: str | None = None,
        sort_by: str = "title",
        sort_order: str = "asc",
        limit: int = 10,
        offset: int = 0,
    ) -> BooksPage:
        books, total = await repository.list_books(
            status_filter=status_filter,
            author=author,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
        )
        return BooksPage(items=books, limit=limit, offset=offset, total=total)

    async def get_book_by_id(
        self,
        repository: BookRepository,
        book_id: str,
        status_filter: BookStatus | None = None,
        author: str | None = None,
    ) -> BookResponse:
        try:
            book = await repository.get_book(book_id=book_id)
        except (ValidationError, ValueError) as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid book id.",
            ) from error

        if book is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found.",
            )

        if status_filter is not None and book.status != status_filter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found.",
            )

        if author is not None and book.author.casefold() != author.strip().casefold():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found.",
            )

        return book

    async def create_book(self, repository: BookRepository, payload: BookCreate) -> BookResponse:
        return await repository.add_book(payload=payload)

    async def update_book(self, repository: BookRepository, book_id: str, payload: BookUpdate) -> BookResponse:
        try:
            book = await repository.update_book(book_id=book_id, payload=payload)
        except (ValidationError, ValueError) as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid book id.",
            ) from error

        if book is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found.",
            )
        return book

    async def delete_book(self, repository: BookRepository, book_id: str) -> None:
        try:
            deleted = await repository.delete_book(book_id=book_id)
        except (ValidationError, ValueError) as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid book id.",
            ) from error

        if not deleted:
            return


book_service = BookService()
