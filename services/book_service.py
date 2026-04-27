from pydantic import ValidationError

from repository.book_repository import BookRepository
from schemas.book import BookCreate, BookResponse, BookStatus, BooksPage, BookUpdate


class ServiceError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class BookService:
    def get_books(
        self,
        repository: BookRepository,
        status_filter: BookStatus | None = None,
        author: str | None = None,
        sort_by: str = "title",
        sort_order: str = "asc",
        limit: int = 10,
        offset: int = 0,
    ) -> BooksPage:
        books, total = repository.list_books(
            status_filter=status_filter,
            author=author,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
        )
        return BooksPage(items=books, limit=limit, offset=offset, total=total)

    def get_book_by_id(
        self,
        repository: BookRepository,
        book_id: str,
        status_filter: BookStatus | None = None,
        author: str | None = None,
    ) -> BookResponse:
        try:
            book = repository.get_book(book_id=book_id)
        except (ValidationError, ValueError) as error:
            raise ServiceError(status_code=422, detail="Invalid book id.") from error

        if book is None:
            raise ServiceError(status_code=404, detail="Book not found.")

        if status_filter is not None and book.status != status_filter:
            raise ServiceError(status_code=404, detail="Book not found.")

        if author is not None and book.author.casefold() != author.strip().casefold():
            raise ServiceError(status_code=404, detail="Book not found.")

        return book

    def create_book(self, repository: BookRepository, payload: BookCreate) -> BookResponse:
        return repository.add_book(payload=payload)

    def update_book(self, repository: BookRepository, book_id: str, payload: BookUpdate) -> BookResponse:
        try:
            book = repository.update_book(book_id=book_id, payload=payload)
        except (ValidationError, ValueError) as error:
            raise ServiceError(status_code=422, detail="Invalid book id.") from error

        if book is None:
            raise ServiceError(status_code=404, detail="Book not found.")
        return book

    def delete_book(self, repository: BookRepository, book_id: str) -> None:
        try:
            repository.delete_book(book_id=book_id)
        except (ValidationError, ValueError) as error:
            raise ServiceError(status_code=422, detail="Invalid book id.") from error


book_service = BookService()
