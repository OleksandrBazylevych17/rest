from collections.abc import Generator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app


@pytest.fixture(autouse=True)
def override_database() -> Generator[None, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_create_book_returns_created_book_with_uuid(client: TestClient) -> None:
    payload = {
        "title": "Clean Code",
        "author": "Robert C. Martin",
        "description": "A handbook of agile software craftsmanship.",
        "status": "available",
        "year": 2008,
    }

    response = client.post("/books", json=payload)

    body = response.json()
    assert response.status_code == 201
    assert body["title"] == payload["title"]
    assert body["author"] == payload["author"]
    assert body["status"] == payload["status"]
    assert body["year"] == payload["year"]
    assert isinstance(body["id"], str)


def test_get_all_books_supports_filters_sorting_and_pagination_metadata(client: TestClient) -> None:
    client.post(
        "/books",
        json={
            "title": "B Title",
            "author": "Author A",
            "description": "Second title.",
            "status": "available",
            "year": 2021,
        },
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
    )

    response = client.get(
        "/books",
        params={
            "status": "available",
            "author": "Author A",
            "sort_by": "title",
            "limit": 10,
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["limit"] == 10
    assert body["next_cursor"] is None
    assert [item["title"] for item in body["items"]] == ["A Title", "B Title"]


def test_get_all_books_supports_cursor_pagination(client: TestClient) -> None:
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
        )

    first_page = client.get("/books", params={"sort_by": "year", "limit": 2})

    first_body = first_page.json()
    assert first_page.status_code == 200
    assert first_body["limit"] == 2
    assert len(first_body["items"]) == 2
    assert [item["title"] for item in first_body["items"]] == ["Book 0", "Book 1"]
    assert first_body["next_cursor"] is not None

    second_page = client.get(
        "/books",
        params={"sort_by": "year", "limit": 2, "cursor": first_body["next_cursor"]},
    )

    second_body = second_page.json()
    assert second_page.status_code == 200
    assert second_body["limit"] == 2
    assert [item["title"] for item in second_body["items"]] == ["Book 2"]
    assert second_body["next_cursor"] is None


def test_get_all_books_rejects_cursor_with_different_sorting(client: TestClient) -> None:
    for index in range(2):
        client.post(
            "/books",
            json={
                "title": f"Book {index}",
                "author": "Author",
                "description": f"Description {index}",
                "status": "available",
                "year": 2020 + index,
            },
        )

    first_page = client.get("/books", params={"sort_by": "year", "limit": 1})
    cursor = first_page.json()["next_cursor"]

    response = client.get("/books", params={"sort_by": "title", "limit": 1, "cursor": cursor})

    assert response.status_code == 400
    assert response.json()["detail"] == "Cursor does not match current sorting parameters."


def test_get_book_by_id_returns_book(client: TestClient) -> None:
    create_response = client.post(
        "/books",
        json={
            "title": "Domain-Driven Design",
            "author": "Eric Evans",
            "description": "Strategic design reference.",
            "status": "available",
            "year": 2003,
        },
    )
    book_id = create_response.json()["id"]

    response = client.get(f"/books/{book_id}")

    assert response.status_code == 200
    assert response.json()["id"] == book_id


def test_get_book_by_id_honors_filters(client: TestClient) -> None:
    create_response = client.post(
        "/books",
        json={
            "title": "Refactoring",
            "author": "Martin Fowler",
            "description": "Improving the design of existing code.",
            "status": "borrowed",
            "year": 1999,
        },
    )
    book_id = create_response.json()["id"]

    response = client.get(f"/books/{book_id}", params={"status": "available"})

    assert response.status_code == 404


def test_delete_book_is_idempotent(client: TestClient) -> None:
    create_response = client.post(
        "/books",
        json={
            "title": "Patterns of Enterprise Application Architecture",
            "author": "Martin Fowler",
            "description": "Enterprise patterns.",
            "status": "available",
            "year": 2002,
        },
    )
    book_id = create_response.json()["id"]

    first_response = client.delete(f"/books/{book_id}")
    second_response = client.delete(f"/books/{book_id}")

    assert first_response.status_code == 204
    assert second_response.status_code == 204


def test_returns_404_for_missing_book(client: TestClient) -> None:
    response = client.get(f"/books/{uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Book not found."


def test_returns_422_for_invalid_payload(client: TestClient) -> None:
    response = client.post(
        "/books",
        json={
            "title": "   ",
            "author": " ",
            "description": "",
            "status": "invalid",
            "year": 3000,
        },
    )

    assert response.status_code == 422
