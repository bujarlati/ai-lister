"""发布器注册表 + 单线程任务队列（同一时间只跑一个浏览器任务，避免登录态冲突和风控）。"""
from __future__ import annotations

import queue
import threading
import traceback

from .. import db
from ..models import ProductStatus
from .base import Publisher, PublishResult
from .taobao_rpa import TaobaoRpaPublisher

PUBLISHERS: dict[str, Publisher] = {
    "taobao": TaobaoRpaPublisher(),
    # "tmall": TmallRpaPublisher(),
    # "pinduoduo": PddRpaPublisher(),
    # "amazon": AmazonSpApiPublisher(),
}

_q: queue.Queue = queue.Queue()
_worker: threading.Thread | None = None


def supported_platforms() -> list[str]:
    return list(PUBLISHERS)


def _run():
    while True:
        product_id, platform = _q.get()
        try:
            p = db.get_product(product_id)
            if not p:
                continue
            listing = p.listings.get(platform)
            pub = PUBLISHERS.get(platform)
            if not listing or not pub:
                res = PublishResult(ok=False, message="无该平台文案或暂不支持该平台")
            else:
                res = pub.publish(p, listing)
        except Exception as e:
            traceback.print_exc()
            res = PublishResult(ok=False, message=f"任务异常：{e}")
        p = db.get_product(product_id)
        if p:
            p.publish_results[platform] = res.model_dump()
            if all(p.publish_results.get(k, {}).get("status") != "queued" for k in p.publish_results):
                p.status = ProductStatus.done
            db.save_product(p)
        db.add_publish_log(product_id, platform, res.ok, res.message, res.screenshot)
        _q.task_done()


def enqueue(product_id: str, platforms: list[str]) -> None:
    global _worker
    if _worker is None or not _worker.is_alive():
        _worker = threading.Thread(target=_run, daemon=True)
        _worker.start()
    for pf in platforms:
        _q.put((product_id, pf))
