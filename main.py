from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.auth import router as auth_router
from api.books import router as books_router
from database import mongo_database


@asynccontextmanager
async def lifespan(_: FastAPI):
    await mongo_database.connect()
    yield
    await mongo_database.disconnect()


app = FastAPI(title="Library API", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(books_router)
