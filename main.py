from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.books import router as books_router
from database import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Library API", lifespan=lifespan)
app.include_router(books_router)
