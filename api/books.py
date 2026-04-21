from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from schemas.book import BookCreate, BookResponse, BookStatus
from services.book_service import book_service


router = APIRouter(prefix="/books", tags=["books"])


@router.get("", response_model=list[BookResponse], status_code=status.HTTP_200_OK)
async def get_books(
    status_filter: BookStatus | None = Query(default=None, alias="status"),
    author: str | None = Query(default=None, min_length=1),
    sort_by: str | None = Query(default=None, pattern="^(title|year)$"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
) -> list[BookResponse]:
    return await book_service.get_books(
        status_filter=status_filter,
        author=author,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/{book_id}", response_model=BookResponse, status_code=status.HTTP_200_OK)
async def get_book_by_id(
    book_id: UUID,
    status_filter: BookStatus | None = Query(default=None, alias="status"),
    author: str | None = Query(default=None, min_length=1),
) -> BookResponse:
    return await book_service.get_book_by_id(
        book_id=book_id,
        status_filter=status_filter,
        author=author,
    )


@router.post("", response_model=BookResponse, status_code=status.HTTP_201_CREATED)
async def create_book(payload: BookCreate) -> BookResponse:
    return await book_service.create_book(payload)


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_book(book_id: UUID) -> Response:
    await book_service.delete_book(book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
