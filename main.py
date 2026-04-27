from flask import Flask
from flasgger import Swagger
from flask_restful import Api

from api.books import BookListResource, BookResource
from database import mongo_database
from repository.book_repository import get_book_repository


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["BOOK_REPOSITORY_FACTORY"] = get_book_repository
    app.config["SWAGGER"] = {
        "title": "Library API",
        "uiversion": 3,
    }

    Swagger(app, template=_swagger_template())
    api = Api(app)
    api.add_resource(BookListResource, "/books")
    api.add_resource(BookResource, "/books/<string:book_id>")

    @app.before_request
    def connect_mongo() -> None:
        mongo_database.ensure_connected()

    @app.teardown_appcontext
    def close_mongo(_: BaseException | None) -> None:
        mongo_database.disconnect()

    return app


def _swagger_template() -> dict[str, object]:
    return {
        "swagger": "2.0",
        "info": {
            "title": "Library API",
            "version": "1.0.0",
            "description": "Library CRUD API built with Flask-RESTful and MongoDB.",
        },
        "basePath": "/",
        "schemes": ["http"],
        "definitions": {
            "BookPayload": {
                "type": "object",
                "required": ["title", "author", "description", "status", "year"],
                "properties": {
                    "title": {"type": "string"},
                    "author": {"type": "string"},
                    "description": {"type": "string"},
                    "status": {"type": "string", "enum": ["available", "borrowed"]},
                    "year": {"type": "integer"},
                },
            },
            "Book": {
                "allOf": [
                    {"$ref": "#/definitions/BookPayload"},
                    {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                        },
                    },
                ]
            },
            "BooksPage": {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {"$ref": "#/definitions/Book"},
                    },
                    "limit": {"type": "integer"},
                    "offset": {"type": "integer"},
                    "total": {"type": "integer"},
                },
            },
            "Error": {
                "type": "object",
                "properties": {
                    "detail": {"type": "string"},
                },
            },
        },
    }


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
