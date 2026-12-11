from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import STATIC_DIR, TEMPLATES_DIR
from app.db.database import get_db
from app.db.repositories import RepositoryError
from app.routers import auth, campaigns, customers, dashboard, orders, products, system, users


@asynccontextmanager
async def lifespan(_app: FastAPI):
    get_db().init_db()
    yield


app = FastAPI(
    title="App bán hàng - Gemini",
    description="Ứng dụng Quản lý Bán hàng, Sản phẩm, Khách hàng & Marketing (SQLite).",
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(RepositoryError)
async def repository_error_handler(_request: Request, exc: RepositoryError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message},
    )


if not STATIC_DIR.exists():
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(dashboard.router)
app.include_router(orders.router)
app.include_router(products.router)
app.include_router(customers.router)
app.include_router(campaigns.router)
app.include_router(system.router)


@app.get("/", response_class=HTMLResponse)
def serve_spa():
    index_path = TEMPLATES_DIR / "index.html"
    return HTMLResponse(content=index_path.read_text(encoding="utf-8"))
