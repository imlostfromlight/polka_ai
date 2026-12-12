"""HTTP API and the built React page, served by one process."""

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from engine import Engine

app = FastAPI(title="metrix: куда поставить товар")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

started = time.time()
engine = Engine()
print(f"Модель готова за {time.time() - started:.1f} с")


class ShopIn(BaseModel):
    type: str = "магазин у дома"
    area_m2: float | None = None
    checkouts: float | None = None
    district: str
    locality: str = "город"
    is_key_account: bool = False
    is_new: bool = False
    outlet_id: str | None = None
    edited: bool = False
    products: dict[str, float] = Field(default_factory=dict, description="sku_id -> штук в месяц")


@app.middleware("http")
async def timing(request, call_next):
    t = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Compute-Ms"] = f"{(time.perf_counter() - t) * 1000:.1f}"
    return response


@app.get("/api/meta")
def meta():
    return engine.meta()


@app.get("/api/shop/{outlet_id}")
def shop(outlet_id: str):
    try:
        return engine.shop(outlet_id)
    except KeyError:
        raise HTTPException(404, f"Нет точки {outlet_id}")


@app.post("/api/recommend")
def recommend(shop: ShopIn):
    return engine.recommend(shop.model_dump())


@app.get("/api/districts")
def districts(sku_id: str | None = None):
    return engine.districts(sku_id)


@app.get("/api/rep/{rep_id}")
def rep(rep_id: str):
    try:
        return engine.rep(rep_id)
    except KeyError:
        raise HTTPException(404, f"Нет ТП {rep_id}")


DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def page(path: str):
        return FileResponse(DIST / "index.html")
