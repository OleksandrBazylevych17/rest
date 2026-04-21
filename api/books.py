from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from database import get_db
from schemas.book import BookCreate, BookResponse, BookStatus, BooksPage
from services.book_service import book_service


router = APIRouter(prefix="/books", tags=["books"])


@router.get("", response_model=BooksPage, status_code=status.HTTP_200_OK)
def get_books(
    status_filter: BookStatus | None = Query(default=None, alias="status"),
    author: str | None = Query(default=None, min_length=1),
    sort_by: str | None = Query(default=None, pattern="^(title|year)$"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    limit: int = Query(default=10, ge=1, le=100),
    cursor: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> BooksPage:
    return book_service.get_books(
        db=db,
        status_filter=status_filter,
        author=author,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        cursor=cursor,
    )


@router.get("/{book_id}", response_model=BookResponse, status_code=status.HTTP_200_OK)
def get_book_by_id(
    book_id: UUID,
    status_filter: BookStatus | None = Query(default=None, alias="status"),
    author: str | None = Query(default=None, min_length=1),
    db: Session = Depends(get_db),
) -> BookResponse:
    return book_service.get_book_by_id(
        db=db,
        book_id=book_id,
        status_filter=status_filter,
        author=author,
    )


@router.post("", response_model=BookResponse, status_code=status.HTTP_201_CREATED)
def create_book(payload: BookCreate, db: Session = Depends(get_db)) -> BookResponse:
    return book_service.create_book(db=db, payload=payload)


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(book_id: UUID, db: Session = Depends(get_db)) -> Response:
    book_service.delete_book(db=db, book_id=book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
