import base64
import json
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from repository.book_repository import book_repository
from schemas.book import BookCreate, BookResponse, BookStatus, BooksPage


class BookService:
    @staticmethod
    def _encode_cursor(sort_field: str, sort_order: str, sort_value: str | int | UUID, book_id: UUID) -> str:
        payload = {
            "sort_field": sort_field,
            "sort_order": sort_order,
            "sort_value": str(sort_value),
            "book_id": str(book_id),
        }
        raw = json.dumps(payload, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).decode()

    @staticmethod
    def _decode_cursor(cursor: str | None) -> tuple[str | int | UUID | None, UUID | None, str | None, str | None]:
        if cursor is None:
            return None, None, None, None

        try:
            payload = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
            cursor_id = UUID(payload["book_id"])
            return payload["sort_value"], cursor_id, payload["sort_field"], payload["sort_order"]
        except (ValueError, KeyError, json.JSONDecodeError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid cursor.",
            ) from None

    def get_books(
        self,
        db: Session,
        status_filter: BookStatus | None = None,
        author: str | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
        limit: int = 10,
        cursor: str | None = None,
    ) -> BooksPage:
        cursor_value, cursor_id, cursor_field, cursor_order = self._decode_cursor(cursor)
        requested_sort_field = sort_by or "id"

        if cursor is not None and (cursor_field != requested_sort_field or cursor_order != sort_order):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cursor does not match current sorting parameters.",
            )

        if sort_by == "year" and cursor_value is not None:
            try:
                cursor_value = int(cursor_value)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid cursor.",
                ) from None

        books, has_more, actual_sort_field = book_repository.list_books(
            db=db,
            status_filter=status_filter,
            author=author,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            cursor_value=cursor_value,
            cursor_id=cursor_id,
        )
        next_cursor = None
        if has_more and books:
            last_book = books[-1]
            sort_value = getattr(last_book, actual_sort_field)
            next_cursor = self._encode_cursor(
                sort_field=actual_sort_field,
                sort_order=sort_order,
                sort_value=sort_value,
                book_id=last_book.id,
            )

        return BooksPage(
            items=[BookResponse.model_validate(book) for book in books],
            limit=limit,
            next_cursor=next_cursor,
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
