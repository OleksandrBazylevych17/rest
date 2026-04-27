import os

from pymongo import MongoClient
from pymongo.database import Database


MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://mongo_admin:password@localhost:27017")
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "library")


class MongoDatabase:
    def __init__(self) -> None:
        self.client: MongoClient | None = None
        self.database: Database | None = None

    def connect(self) -> None:
        if self.client is None:
            self.client = MongoClient(MONGODB_URL)
            self.database = self.client[MONGODB_DB_NAME]

    def ensure_connected(self) -> None:
        if self.database is None:
            self.connect()

    def disconnect(self) -> None:
        if self.client is not None:
            self.client.close()
        self.client = None
        self.database = None

    def get_database(self) -> Database:
        self.ensure_connected()
        if self.database is None:
            raise RuntimeError("MongoDB connection is not initialized.")
        return self.database


mongo_database = MongoDatabase()
