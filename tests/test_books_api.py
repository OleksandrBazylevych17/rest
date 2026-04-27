from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from pydantic_mongo import PydanticObjectId

from dependencies import get_redis_client
from main import app
from repository.book_repository import BookRepository, get_book_repository
from schemas.book import BookCreate, BookResponse, BookStatus, BookUpdate


class InMemoryBookRepository(BookRepository):
    def __init__(self) -> None:
        self.books: list[dict[str, object]] = []

    async def list_books(
        self,
        status_filter: BookStatus | None = None,
        author: str | None = None,
        sort_by: str = "title",
        sort_order: str = "asc",
        limit: int = 10,
        offset: int = 0,
    ) -> tuple[list[BookResponse], int]:
        filtered_books = self.books

        if status_filter is not None:
            filtered_books = [book for book in filtered_books if book["status"] == status_filter.value]

        if author is not None:
            normalized_author = author.strip().casefold()
            filtered_books = [book for book in filtered_books if str(book["author"]).casefold() == normalized_author]

        reverse = sort_order == "desc"
        sort_key = "_id" if sort_by == "id" else sort_by
        filtered_books = sorted(filtered_books, key=lambda book: (book[sort_key], book["_id"]), reverse=reverse)

        total = len(filtered_books)
        page = filtered_books[offset : offset + limit]
        return [BookResponse.model_validate(book) for book in page], total

    async def get_book(self, book_id: str) -> BookResponse | None:
        for book in self.books:
            if str(book["_id"]) == book_id:
                return BookResponse.model_validate(book)
        return None

    async def add_book(self, payload: BookCreate) -> BookResponse:
        book = payload.model_dump()
        book["_id"] = PydanticObjectId()
        self.books.append(book)
        return BookResponse.model_validate(book)

    async def update_book(self, book_id: str, payload: BookUpdate) -> BookResponse | None:
        for index, book in enumerate(self.books):
            if str(book["_id"]) == book_id:
                updated = payload.model_dump()
                updated["_id"] = book["_id"]
                self.books[index] = updated
                return BookResponse.model_validate(updated)
        return None

    async def delete_book(self, book_id: str) -> bool:
        initial_length = len(self.books)
        self.books = [book for book in self.books if str(book["_id"]) != book_id]
        return len(self.books) != initial_length


class FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, dict[str, float]] = {}
        self.expirations: dict[str, int] = {}

    async def zremrangebyscore(self, key: str, min: float, max: float) -> int:
        bucket = self.data.get(key, {})
        removable = [member for member, score in bucket.items() if min <= score <= max]
        for member in removable:
            bucket.pop(member, None)
        if not bucket:
            self.data.pop(key, None)
        return len(removable)

    async def zcard(self, key: str) -> int:
        return len(self.data.get(key, {}))

    async def zadd(self, key: str, mapping: dict[str, float]) -> int:
        bucket = self.data.setdefault(key, {})
        for member, score in mapping.items():
            bucket[member] = score
        return len(mapping)

    async def expire(self, key: str, seconds: int) -> bool:
        self.expirations[key] = seconds
        return True


@pytest.fixture(autouse=True)
def override_dependencies() -> Generator[None, None, None]:
    repository = InMemoryBookRepository()
    fake_redis = FakeRedis()
    app.dependency_overrides[get_book_repository] = lambda: repository
    app.dependency_overrides[get_redis_client] = lambda: fake_redis
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def auth_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/auth/token",
        data={"username": "admin", "password": "password"},
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_token_endpoint_returns_access_and_refresh_tokens(client: TestClient) -> None:
    response = client.post(
        "/auth/token",
        data={"username": "admin", "password": "password"},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str)
    assert isinstance(body["refresh_token"], str)


def test_refresh_endpoint_returns_new_token_pair(client: TestClient) -> None:
    token_response = client.post(
        "/auth/token",
        data={"username": "admin", "password": "password"},
    )
    refresh_token = token_response.json()["refresh_token"]

    response = client.post("/auth/refresh", json={"refresh_token": refresh_token})

    body = response.json()
    assert response.status_code == 200
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str)
    assert isinstance(body["refresh_token"], str)


def test_anonymous_rate_limit_allows_request_before_limit(client: TestClient) -> None:
    response = client.post(
        "/auth/token",
        data={"username": "admin", "password": "password"},
    )

    assert response.status_code == 200


def test_anonymous_rate_limit_returns_429_when_limit_reached(client: TestClient) -> None:
    client.post("/auth/token", data={"username": "admin", "password": "password"})
    client.post("/auth/token", data={"username": "admin", "password": "password"})

    response = client.post("/auth/token", data={"username": "admin", "password": "password"})

    assert response.status_code == 429
    assert response.json()["detail"] == "Too many requests."


def test_books_endpoints_require_access_token(client: TestClient) -> None:
    response = client.get("/books")

    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"


def test_refresh_token_cannot_be_used_as_access_token(client: TestClient) -> None:
    token_response = client.post(
        "/auth/token",
        data={"username": "admin", "password": "password"},
    )
    refresh_token = token_response.json()["refresh_token"]

    response = client.get("/books", headers={"Authorization": f"Bearer {refresh_token}"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Could not validate credentials."


def test_authenticated_rate_limit_allows_request_before_limit(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.get("/books", headers=auth_headers)

    assert response.status_code == 200


def test_authenticated_rate_limit_returns_429_when_limit_reached(client: TestClient, auth_headers: dict[str, str]) -> None:
    for _ in range(10):
        response = client.get("/books", headers=auth_headers)
        assert response.status_code == 200

    response = client.get("/books", headers=auth_headers)

    assert response.status_code == 429
    assert response.json()["detail"] == "Too many requests."


def test_create_book_returns_created_book_with_object_id(client: TestClient, auth_headers: dict[str, str]) -> None:
    payload = {
        "title": "Clean Code",
        "author": "Robert C. Martin",
        "description": "A handbook of agile software craftsmanship.",
        "status": "available",
        "year": 2008,
    }

    response = client.post("/books", json=payload, headers=auth_headers)

    body = response.json()
    assert response.status_code == 201
    assert body["title"] == payload["title"]
    assert body["author"] == payload["author"]
    assert body["status"] == payload["status"]
    assert body["year"] == payload["year"]
    assert isinstance(body["id"], str)


def test_get_all_books_supports_filters_sorting_and_limit_offset_pagination(
    client: TestClient,
    auth_headers: dict[str, str],
) -> None:
    client.post(
        "/books",
        json={
            "title": "B Title",
            "author": "Author A",
            "description": "Second title.",
            "status": "available",
            "year": 2021,
        },
        headers=auth_headers,
    )
    client.post(
        "/books",
        json={
            "title": "A Title",
            "author": "Author A",
            "description": "First title.",
            "status": "available",
            "year": 2019,
        },
        headers=auth_headers,
    )
    client.post(
        "/books",
        json={
            "title": "C Title",
            "author": "Author B",
            "description": "Third title.",
            "status": "borrowed",
            "year": 2022,
        },
        headers=auth_headers,
    )

    response = client.get(
        "/books",
        params={
            "status": "available",
            "author": "Author A",
            "sort_by": "title",
            "limit": 10,
            "offset": 0,
        },
        headers=auth_headers,
    )

    body = response.json()
    assert response.status_code == 200
    assert body["limit"] == 10
    assert body["offset"] == 0
    assert body["total"] == 2
    assert [item["title"] for item in body["items"]] == ["A Title", "B Title"]


def test_get_all_books_supports_offset_pagination(client: TestClient, auth_headers: dict[str, str]) -> None:
    for index in range(3):
        client.post(
            "/books",
            json={
                "title": f"Book {index}",
                "author": "Author",
                "description": f"Description {index}",
                "status": "available",
                "year": 2020 + index,
            },
            headers=auth_headers,
        )

    response = client.get("/books", params={"sort_by": "year", "limit": 2, "offset": 1}, headers=auth_headers)

    body = response.json()
    assert response.status_code == 200
    assert body["limit"] == 2
    assert body["offset"] == 1
    assert body["total"] == 3
    assert [item["title"] for item in body["items"]] == ["Book 1", "Book 2"]


def test_get_book_by_id_returns_book(client: TestClient, auth_headers: dict[str, str]) -> None:
    create_response = client.post(
        "/books",
        json={
            "title": "Domain-Driven Design",
            "author": "Eric Evans",
            "description": "Strategic design reference.",
            "status": "available",
            "year": 2003,
        },
        headers=auth_headers,
    )
    book_id = create_response.json()["id"]

    response = client.get(f"/books/{book_id}", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["id"] == book_id


def test_get_book_by_id_honors_filters(client: TestClient, auth_headers: dict[str, str]) -> None:
    create_response = client.post(
        "/books",
        json={
            "title": "Refactoring",
            "author": "Martin Fowler",
            "description": "Improving the design of existing code.",
            "status": "borrowed",
            "year": 1999,
        },
        headers=auth_headers,
    )
    book_id = create_response.json()["id"]

    response = client.get(f"/books/{book_id}", params={"status": "available"}, headers=auth_headers)

    assert response.status_code == 404


def test_update_book_replaces_existing_book(client: TestClient, auth_headers: dict[str, str]) -> None:
    create_response = client.post(
        "/books",
        json={
            "title": "Refactoring",
            "author": "Martin Fowler",
            "description": "Improving the design of existing code.",
            "status": "borrowed",
            "year": 1999,
        },
        headers=auth_headers,
    )
    book_id = create_response.json()["id"]

    response = client.put(
        f"/books/{book_id}",
        json={
            "title": "Refactoring 2nd Edition",
            "author": "Martin Fowler",
            "description": "Updated edition.",
            "status": "available",
            "year": 2018,
        },
        headers=auth_headers,
    )

    body = response.json()
    assert response.status_code == 200
    assert body["id"] == book_id
    assert body["title"] == "Refactoring 2nd Edition"
    assert body["status"] == "available"


def test_delete_book_is_idempotent(client: TestClient, auth_headers: dict[str, str]) -> None:
    create_response = client.post(
        "/books",
        json={
            "title": "Patterns of Enterprise Application Architecture",
            "author": "Martin Fowler",
            "description": "Enterprise patterns.",
            "status": "available",
            "year": 2002,
        },
        headers=auth_headers,
    )
    book_id = create_response.json()["id"]

    first_response = client.delete(f"/books/{book_id}", headers=auth_headers)
    second_response = client.delete(f"/books/{book_id}", headers=auth_headers)

    assert first_response.status_code == 204
    assert second_response.status_code == 204


def test_returns_404_for_missing_book(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.get(f"/books/{PydanticObjectId()}", headers=auth_headers)

    assert response.status_code == 404
    assert response.json()["detail"] == "Book not found."


def test_returns_422_for_invalid_payload(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.post(
        "/books",
        json={
            "title": "   ",
            "author": " ",
            "description": "",
            "status": "invalid",
            "year": 3000,
        },
        headers=auth_headers,
    )

    assert response.status_code == 422
