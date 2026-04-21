from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from repository.book_repository import book_repository
from schemas.book import BookCreate, BookResponse, BookStatus, BooksPage


class BookService:
    def get_books(
        self,
        db: Session,
        status_filter: BookStatus | None = None,
        author: str | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
        limit: int = 10,
        offset: int = 0,
    ) -> BooksPage:
        books, total = book_repository.list_books(
            db=db,
            status_filter=status_filter,
            author=author,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
        )
        return BooksPage(
            items=[BookResponse.model_validate(book) for book in books],
            total=total,
            limit=limit,
            offset=offset,
        )

    def get_book_by_id(
        self,
        db: Session,
        book_id: UUID,
        status_filter: BookStatus | None = None,
        author: str | None = None,
    ) -> BookResponse:
        book = book_repository.get_book(db=db, book_id=book_id)
        if book is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found.",
            )

        if status_filter is not None and book.status != status_filter.value:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found.",
            )

        if author is not None and book.author.casefold() != author.strip().casefold():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Book not found.",
            )

        return BookResponse.model_validate(book)

    def create_book(self, db: Session, payload: BookCreate) -> BookResponse:
        created_book = book_repository.add_book(db=db, book_data=payload.model_dump())
        return BookResponse.model_validate(created_book)

    def delete_book(self, db: Session, book_id: UUID) -> None:
        book_repository.delete_book(db=db, book_id=book_id)


book_service = BookService()
