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
            "offset": 0,
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 2
    assert body["limit"] == 10
    assert body["offset"] == 0
    assert [item["title"] for item in body["items"]] == ["A Title", "B Title"]


def test_get_all_books_supports_limit_offset_pagination(client: TestClient) -> None:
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

    response = client.get("/books", params={"sort_by": "year", "limit": 1, "offset": 1})

    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 3
    assert body["limit"] == 1
    assert body["offset"] == 1
    assert len(body["items"]) == 1
    assert body["items"][0]["title"] == "Book 1"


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
