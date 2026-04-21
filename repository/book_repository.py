from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models.book import Book
from schemas.book import BookStatus


class BookRepository:
    def list_books(
        self,
        db: Session,
        status_filter: BookStatus | None = None,
        author: str | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
        limit: int = 10,
        offset: int = 0,
    ) -> tuple[list[Book], int]:
        query = select(Book)
        count_query = select(func.count()).select_from(Book)

        if status_filter is not None:
            query = query.where(Book.status == status_filter.value)
            count_query = count_query.where(Book.status == status_filter.value)

        if author is not None:
            normalized_author = author.strip()
            query = query.where(Book.author.ilike(normalized_author))
            count_query = count_query.where(Book.author.ilike(normalized_author))

        if sort_by is not None:
            sort_column = getattr(Book, sort_by)
            query = query.order_by(sort_column.desc() if sort_order == "desc" else sort_column.asc())

        total = db.scalar(count_query) or 0
        items = db.scalars(query.offset(offset).limit(limit)).all()
        return items, total

    def get_book(self, db: Session, book_id: UUID) -> Book | None:
        return db.get(Book, book_id)

    def add_book(self, db: Session, book_data: dict[str, object]) -> Book:
        book = Book(**book_data)
        db.add(book)
        db.commit()
        db.refresh(book)
        return book

    def delete_book(self, db: Session, book_id: UUID) -> None:
        book = db.get(Book, book_id)
        if book is None:
            return
        db.delete(book)
        db.commit()


book_repository = BookRepository()
