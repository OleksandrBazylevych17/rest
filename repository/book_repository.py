from uuid import UUID

from sqlalchemy import and_, or_, select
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
        cursor_value: str | int | UUID | None = None,
        cursor_id: UUID | None = None,
    ) -> tuple[list[Book], bool, str]:
        primary_sort = sort_by or "id"
        query = select(Book)

        if status_filter is not None:
            query = query.where(Book.status == status_filter.value)

        if author is not None:
            normalized_author = author.strip()
            query = query.where(Book.author.ilike(normalized_author))

        sort_column = getattr(Book, primary_sort)
        is_desc = sort_order == "desc"

        if cursor_value is not None and cursor_id is not None:
            if primary_sort == "id":
                comparator = Book.id < cursor_id if is_desc else Book.id > cursor_id
                query = query.where(comparator)
            else:
                if is_desc:
                    query = query.where(
                        or_(
                            sort_column < cursor_value,
                            and_(sort_column == cursor_value, Book.id < cursor_id),
                        )
                    )
                else:
                    query = query.where(
                        or_(
                            sort_column > cursor_value,
                            and_(sort_column == cursor_value, Book.id > cursor_id),
                        )
                    )

        primary_order = sort_column.desc() if is_desc else sort_column.asc()
        secondary_order = Book.id.desc() if is_desc else Book.id.asc()
        query = query.order_by(primary_order, secondary_order)

        items = db.scalars(query.limit(limit + 1)).all()
        has_more = len(items) > limit
        return items[:limit], has_more, primary_sort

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
