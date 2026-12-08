from __future__ import annotations

from abc import ABC, abstractmethod

from pydantic import BaseModel

from ..models import PlatformListing, Product


class PublishResult(BaseModel):
    ok: bool
    message: str = ""
    screenshot: str = ""
    item_url: str = ""


class Publisher(ABC):
    """执行层接口。以后拿到官方 API 权限，只需新增一个 API 实现，上层不用改。"""

    platform: str = ""
    mode: str = ""  # "rpa" / "api"

    @abstractmethod
    def publish(self, product: Product, listing: PlatformListing) -> PublishResult: ...
