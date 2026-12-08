"""冒烟测试：MOCK 模式下走一遍 上传→生成→编辑→审核 流程（不启动浏览器）。"""
import io
import os
import struct
import zlib

os.environ["AI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def tiny_png() -> bytes:
    raw = b"\x00\xff\xff\xff"
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


c = TestClient(app)
assert c.get("/").status_code == 200
print("meta:", c.get("/api/meta").json())

r = c.post("/api/products", files=[("files", ("a.png", io.BytesIO(tiny_png()), "image/png"))],
           data={"platforms": "taobao,pinduoduo", "hint": "95%棉"})
assert r.status_code == 200, r.text
p = r.json()
print("generated:", p["name"], list(p["listings"]), p["status"])

p["listings"]["taobao"]["title"] = "全网第一好穿的牛仔裤"
p["skus"] = [{"color": "浅蓝", "size": "M", "price": 99, "stock": 10, "sku_code": ""}]
p = c.put(f"/api/products/{p['id']}", json=p).json()
print("compliance:", p["compliance_issues"])
assert c.post(f"/api/products/{p['id']}/approve").status_code == 400

p["listings"]["taobao"]["title"] = "高腰直筒牛仔裤女宽松显瘦"
c.put(f"/api/products/{p['id']}", json=p)
assert c.post(f"/api/products/{p['id']}/approve").json()["status"] == "approved"
assert c.post(f"/api/products/{p['id']}/publish", json={"platforms": ["jd"]}).status_code == 400
c.delete(f"/api/products/{p['id']}")
print("SMOKE TEST OK")
