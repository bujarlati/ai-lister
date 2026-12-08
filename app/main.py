from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db
from .ai.generator import generate_for_product
from .compliance import check_product
from .config import BASE_DIR, settings
from .models import Platform, Product, ProductStatus
from .publishers import enqueue, supported_platforms

app = FastAPI(title="AI 多平台上架助手")
db.init_db()

STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")
app.mount("/data", StaticFiles(directory=settings.data_dir), name="data")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {
        "mock_ai": settings.mock_ai,
        "model": settings.ai_model,
        "all_platforms": [p.value for p in Platform],
        "publishable_platforms": supported_platforms(),
    }


@app.get("/api/products")
def products():
    return [p.model_dump() for p in db.list_products()]


@app.get("/api/products/{pid}")
def product(pid: str):
    p = db.get_product(pid)
    if not p:
        raise HTTPException(404)
    return {**p.model_dump(), "logs": db.get_publish_logs(pid)}


@app.post("/api/products")
async def create_product(
    files: list[UploadFile] = File(...),
    platforms: str = Form("taobao,tmall,pinduoduo"),
    hint: str = Form(""),
):
    pid = uuid.uuid4().hex[:12]
    folder = settings.upload_dir / pid
    folder.mkdir(parents=True, exist_ok=True)
    images = []
    for i, f in enumerate(files):
        ext = Path(f.filename or "").suffix.lower() or ".jpg"
        dest = folder / f"{i:02d}{ext}"
        dest.write_bytes(await f.read())
        images.append(str(dest.relative_to(BASE_DIR)).replace("\\", "/"))

    p = Product(id=pid, images=images)
    db.save_product(p)
    pf = [x.strip() for x in platforms.split(",") if x.strip()]
    try:
        p = generate_for_product(p, pf, hint)
    except Exception as e:
        db.save_product(p)
        raise HTTPException(502, f"AI 生成失败：{e}（商品已保存，可稍后重新生成）")
    db.save_product(p)
    return p.model_dump()


class RegenerateReq(BaseModel):
    platforms: list[str]
    hint: str = ""


@app.post("/api/products/{pid}/regenerate")
def regenerate(pid: str, req: RegenerateReq):
    p = db.get_product(pid)
    if not p:
        raise HTTPException(404)
    try:
        p = generate_for_product(p, req.platforms, req.hint)
    except Exception as e:
        raise HTTPException(502, f"AI 生成失败：{e}")
    return db.save_product(p).model_dump()


@app.put("/api/products/{pid}")
def update_product(pid: str, body: dict):
    old = db.get_product(pid)
    if not old:
        raise HTTPException(404)
    body["id"] = pid
    body.pop("logs", None)
    p = Product.model_validate({**old.model_dump(), **body})
    p.compliance_issues = check_product(p)
    return db.save_product(p).model_dump()


@app.post("/api/products/{pid}/approve")
def approve(pid: str):
    p = db.get_product(pid)
    if not p:
        raise HTTPException(404)
    p.compliance_issues = check_product(p)
    if p.compliance_issues:
        raise HTTPException(400, "存在违禁词，请修改后再审核通过：" + "；".join(p.compliance_issues))
    p.status = ProductStatus.approved
    return db.save_product(p).model_dump()


class PublishReq(BaseModel):
    platforms: list[str]


@app.post("/api/products/{pid}/publish")
def publish(pid: str, req: PublishReq):
    p = db.get_product(pid)
    if not p:
        raise HTTPException(404)
    if p.status not in (ProductStatus.approved, ProductStatus.done):
        raise HTTPException(400, "请先人工审核通过")
    bad = [x for x in req.platforms if x not in supported_platforms()]
    if bad:
        raise HTTPException(400, f"暂不支持自动上架：{bad}")
    for pf in req.platforms:
        p.publish_results[pf] = {"status": "queued", "ok": False, "message": "排队中"}
    p.status = ProductStatus.publishing
    db.save_product(p)
    enqueue(pid, req.platforms)
    return {"queued": req.platforms}


@app.delete("/api/products/{pid}")
def delete(pid: str):
    db.delete_product(pid)
    return {"ok": True}
