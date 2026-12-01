import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import OperationalError

import src.models
from src.database import Base, engine
from src.demo import seed_demo
from src.routers import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        for attempt in range(10):
            try:
                async with engine.begin() as connection:
                    await connection.run_sync(Base.metadata.create_all)
                break
            except (OSError, OperationalError):
                if attempt == 9:
                    raise
                await asyncio.sleep(2)
        await seed_demo()
        yield
    finally:
        await engine.dispose()


app = FastAPI(title="Библиотека № 17", lifespan=lifespan)
app.include_router(router)


@app.get("/health", include_in_schema=False)
async def health():
    return {"status": "ok"}


web_app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
web_app.mount("/api", app)
dist = Path(__file__).parent / "dist"
if dist.is_dir():
    @web_app.get("/", include_in_schema=False)
    @web_app.get("/index.html", include_in_schema=False)
    @web_app.get("/catalog", include_in_schema=False)
    @web_app.get("/catalog/{book_id:uuid}", include_in_schema=False)
    @web_app.get("/login", include_in_schema=False)
    @web_app.get("/reader", include_in_schema=False)
    @web_app.get("/reader/loans", include_in_schema=False)
    @web_app.get("/staff", include_in_schema=False)
    @web_app.get("/staff/{section}", include_in_schema=False)
    async def frontend_index():
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    web_app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
