"""极简 SQLite 存储：商品整体以 JSON 存，方便统一模型随时演进。"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from .config import settings
from .models import Product


@contextmanager
def _conn():
    conn = sqlite3.connect(settings.db_path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with _conn() as c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS products ("
            "id TEXT PRIMARY KEY, data TEXT NOT NULL, updated_at TEXT)"
        )
        c.execute(
            "CREATE TABLE IF NOT EXISTS publish_logs ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, product_id TEXT, platform TEXT,"
            " ok INTEGER, message TEXT, screenshot TEXT, created_at TEXT)"
        )


def save_product(p: Product) -> Product:
    now = datetime.now().isoformat(timespec="seconds")
    p.updated_at = now
    if not p.created_at:
        p.created_at = now
    with _conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO products (id, data, updated_at) VALUES (?, ?, ?)",
            (p.id, p.model_dump_json(), now),
        )
    return p


def get_product(pid: str) -> Product | None:
    with _conn() as c:
        row = c.execute("SELECT data FROM products WHERE id=?", (pid,)).fetchone()
    return Product.model_validate_json(row[0]) if row else None


def list_products() -> list[Product]:
    with _conn() as c:
        rows = c.execute("SELECT data FROM products ORDER BY updated_at DESC").fetchall()
    return [Product.model_validate_json(r[0]) for r in rows]


def delete_product(pid: str) -> None:
    with _conn() as c:
        c.execute("DELETE FROM products WHERE id=?", (pid,))


def add_publish_log(product_id: str, platform: str, ok: bool, message: str, screenshot: str = "") -> None:
    with _conn() as c:
        c.execute(
            "INSERT INTO publish_logs (product_id, platform, ok, message, screenshot, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (product_id, platform, int(ok), message, screenshot, datetime.now().isoformat(timespec="seconds")),
        )


def get_publish_logs(product_id: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT platform, ok, message, screenshot, created_at FROM publish_logs"
            " WHERE product_id=? ORDER BY id DESC",
            (product_id,),
        ).fetchall()
    return [dict(zip(["platform", "ok", "message", "screenshot", "created_at"], r)) for r in rows]


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)
