import os

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from redis.asyncio import Redis


MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://mongo_admin:password@localhost:27017")
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "library")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")


class MongoDatabase:
    def __init__(self) -> None:
        self.client: AsyncIOMotorClient | None = None
        self.database: AsyncIOMotorDatabase | None = None

    async def connect(self) -> None:
        self.client = AsyncIOMotorClient(MONGODB_URL)
        self.database = self.client[MONGODB_DB_NAME]

    async def disconnect(self) -> None:
        if self.client is not None:
            self.client.close()
        self.client = None
        self.database = None

    def get_database(self) -> AsyncIOMotorDatabase:
        if self.database is None:
            raise RuntimeError("MongoDB connection is not initialized.")
        return self.database


mongo_database = MongoDatabase()


class RedisCache:
    def __init__(self) -> None:
        self.client: Redis | None = None

    async def connect(self) -> None:
        self.client = Redis.from_url(REDIS_URL, decode_responses=True)

    async def disconnect(self) -> None:
        if self.client is not None:
            await self.client.aclose()
        self.client = None

    def get_client(self) -> Redis:
        if self.client is None:
            raise RuntimeError("Redis connection is not initialized.")
        return self.client


redis_cache = RedisCache()
