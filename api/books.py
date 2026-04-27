from fastapi import APIRouter, Depends, Query, Response, status

from dependencies import rate_limit_authenticated
from repository.book_repository import BookRepository, get_book_repository
from schemas.book import BookCreate, BookResponse, BookStatus, BooksPage, BookUpdate
from services.book_service import book_service


router = APIRouter(prefix="/books", tags=["books"], dependencies=[Depends(rate_limit_authenticated)])


@router.get("", response_model=BooksPage, status_code=status.HTTP_200_OK)
async def get_books(
    status_filter: BookStatus | None = Query(default=None, alias="status"),
    author: str | None = Query(default=None, min_length=1),
    sort_by: str = Query(default="title", pattern="^(id|title|year)$"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    repository: BookRepository = Depends(get_book_repository),
) -> BooksPage:
    return await book_service.get_books(
        repository=repository,
        status_filter=status_filter,
        author=author,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )


@router.get("/{book_id}", response_model=BookResponse, status_code=status.HTTP_200_OK)
async def get_book_by_id(
    book_id: str,
    status_filter: BookStatus | None = Query(default=None, alias="status"),
    author: str | None = Query(default=None, min_length=1),
    repository: BookRepository = Depends(get_book_repository),
) -> BookResponse:
    return await book_service.get_book_by_id(
        repository=repository,
        book_id=book_id,
        status_filter=status_filter,
        author=author,
    )


@router.post("", response_model=BookResponse, status_code=status.HTTP_201_CREATED)
async def create_book(
    payload: BookCreate,
    repository: BookRepository = Depends(get_book_repository),
) -> BookResponse:
    return await book_service.create_book(repository=repository, payload=payload)


@router.put("/{book_id}", response_model=BookResponse, status_code=status.HTTP_200_OK)
async def update_book(
    book_id: str,
    payload: BookUpdate,
    repository: BookRepository = Depends(get_book_repository),
) -> BookResponse:
    return await book_service.update_book(repository=repository, book_id=book_id, payload=payload)


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_book(
    book_id: str,
    repository: BookRepository = Depends(get_book_repository),
) -> Response:
    await book_service.delete_book(repository=repository, book_id=book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
