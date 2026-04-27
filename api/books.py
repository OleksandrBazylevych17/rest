from flask import current_app, request
from flask_restful import Resource
from flasgger import swag_from
from pydantic import ValidationError

from repository.book_repository import BookRepository
from schemas.book import BookCreate, BookStatus, BookUpdate
from services.book_service import ServiceError, book_service


def _get_repository() -> BookRepository:
    repository_factory = current_app.config["BOOK_REPOSITORY_FACTORY"]
    return repository_factory()


def _service_error_payload(error: ServiceError) -> tuple[dict[str, str], int]:
    return {"detail": error.detail}, error.status_code


def _parse_book_payload(model_class: type[BookCreate] | type[BookUpdate]) -> BookCreate | BookUpdate:
    payload = request.get_json(silent=True)
    if payload is None:
        raise ServiceError(status_code=400, detail="Request body must be valid JSON.")

    try:
        return model_class.model_validate(payload)
    except ValidationError as error:
        raise ServiceError(
            status_code=422,
            detail=error.errors(include_url=False, include_context=False),
        ) from error


def _parse_status(value: str | None) -> BookStatus | None:
    if value is None:
        return None

    try:
        return BookStatus(value)
    except ValueError as error:
        raise ServiceError(status_code=422, detail="Invalid status filter.") from error


def _parse_int_arg(name: str, default: int, minimum: int, maximum: int | None = None) -> int:
    raw_value = request.args.get(name)
    if raw_value is None:
        return default

    try:
        value = int(raw_value)
    except ValueError as error:
        raise ServiceError(status_code=422, detail=f"Invalid {name}.") from error

    if value < minimum or (maximum is not None and value > maximum):
        raise ServiceError(status_code=422, detail=f"Invalid {name}.")
    return value


class BookListResource(Resource):
    @swag_from(
        {
            "tags": ["books"],
            "parameters": [
                {"name": "status", "in": "query", "type": "string", "enum": ["available", "borrowed"]},
                {"name": "author", "in": "query", "type": "string"},
                {"name": "sort_by", "in": "query", "type": "string", "enum": ["id", "title", "year"], "default": "title"},
                {"name": "sort_order", "in": "query", "type": "string", "enum": ["asc", "desc"], "default": "asc"},
                {"name": "limit", "in": "query", "type": "integer", "default": 10},
                {"name": "offset", "in": "query", "type": "integer", "default": 0},
            ],
            "responses": {
                200: {"description": "Paginated list of books", "schema": {"$ref": "#/definitions/BooksPage"}},
                422: {"description": "Validation error", "schema": {"$ref": "#/definitions/Error"}},
            },
        }
    )
    def get(self) -> tuple[dict[str, object], int]:
        try:
            repository = _get_repository()
            status_filter = _parse_status(request.args.get("status"))
            author = request.args.get("author")
            sort_by = request.args.get("sort_by", "title")
            sort_order = request.args.get("sort_order", "asc")
            limit = _parse_int_arg("limit", default=10, minimum=1, maximum=100)
            offset = _parse_int_arg("offset", default=0, minimum=0)

            if sort_by not in {"id", "title", "year"}:
                raise ServiceError(status_code=422, detail="Invalid sort_by.")
            if sort_order not in {"asc", "desc"}:
                raise ServiceError(status_code=422, detail="Invalid sort_order.")
            if author is not None and not author.strip():
                raise ServiceError(status_code=422, detail="Invalid author.")

            page = book_service.get_books(
                repository=repository,
                status_filter=status_filter,
                author=author,
                sort_by=sort_by,
                sort_order=sort_order,
                limit=limit,
                offset=offset,
            )
            return page.model_dump(mode="json"), 200
        except ServiceError as error:
            return _service_error_payload(error)

    @swag_from(
        {
            "tags": ["books"],
            "parameters": [
                {
                    "name": "body",
                    "in": "body",
                    "required": True,
                    "schema": {"$ref": "#/definitions/BookPayload"},
                }
            ],
            "responses": {
                201: {"description": "Created book", "schema": {"$ref": "#/definitions/Book"}},
                400: {"description": "Invalid JSON", "schema": {"$ref": "#/definitions/Error"}},
                422: {"description": "Validation error", "schema": {"$ref": "#/definitions/Error"}},
            },
        }
    )
    def post(self) -> tuple[dict[str, object], int]:
        try:
            repository = _get_repository()
            payload = _parse_book_payload(BookCreate)
            book = book_service.create_book(repository=repository, payload=payload)
            return book.model_dump(mode="json"), 201
        except ServiceError as error:
            return _service_error_payload(error)


class BookResource(Resource):
    @swag_from(
        {
            "tags": ["books"],
            "parameters": [
                {"name": "book_id", "in": "path", "type": "string", "required": True},
                {"name": "status", "in": "query", "type": "string", "enum": ["available", "borrowed"]},
                {"name": "author", "in": "query", "type": "string"},
            ],
            "responses": {
                200: {"description": "Book found", "schema": {"$ref": "#/definitions/Book"}},
                404: {"description": "Book not found", "schema": {"$ref": "#/definitions/Error"}},
                422: {"description": "Validation error", "schema": {"$ref": "#/definitions/Error"}},
            },
        }
    )
    def get(self, book_id: str) -> tuple[dict[str, object], int]:
        try:
            repository = _get_repository()
            status_filter = _parse_status(request.args.get("status"))
            author = request.args.get("author")
            if author is not None and not author.strip():
                raise ServiceError(status_code=422, detail="Invalid author.")

            book = book_service.get_book_by_id(
                repository=repository,
                book_id=book_id,
                status_filter=status_filter,
                author=author,
            )
            return book.model_dump(mode="json"), 200
        except ServiceError as error:
            return _service_error_payload(error)

    @swag_from(
        {
            "tags": ["books"],
            "parameters": [
                {"name": "book_id", "in": "path", "type": "string", "required": True},
                {
                    "name": "body",
                    "in": "body",
                    "required": True,
                    "schema": {"$ref": "#/definitions/BookPayload"},
                },
            ],
            "responses": {
                200: {"description": "Updated book", "schema": {"$ref": "#/definitions/Book"}},
                400: {"description": "Invalid JSON", "schema": {"$ref": "#/definitions/Error"}},
                404: {"description": "Book not found", "schema": {"$ref": "#/definitions/Error"}},
                422: {"description": "Validation error", "schema": {"$ref": "#/definitions/Error"}},
            },
        }
    )
    def put(self, book_id: str) -> tuple[dict[str, object], int]:
        try:
            repository = _get_repository()
            payload = _parse_book_payload(BookUpdate)
            book = book_service.update_book(repository=repository, book_id=book_id, payload=payload)
            return book.model_dump(mode="json"), 200
        except ServiceError as error:
            return _service_error_payload(error)

    @swag_from(
        {
            "tags": ["books"],
            "parameters": [
                {"name": "book_id", "in": "path", "type": "string", "required": True},
            ],
            "responses": {
                204: {"description": "Book deleted"},
                422: {"description": "Validation error", "schema": {"$ref": "#/definitions/Error"}},
            },
        }
    )
    def delete(self, book_id: str) -> tuple[str, int]:
        try:
            repository = _get_repository()
            book_service.delete_book(repository=repository, book_id=book_id)
            return "", 204
        except ServiceError as error:
            return _service_error_payload(error)
