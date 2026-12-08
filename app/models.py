"""统一商品模型：AI 只产出这一份，各平台差异交给 publishers 适配层。"""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Platform(str, Enum):
    taobao = "taobao"
    tmall = "tmall"
    pinduoduo = "pinduoduo"
    jd = "jd"
    amazon = "amazon"


class ProductStatus(str, Enum):
    draft = "draft"            # 刚上传
    generated = "generated"    # AI 已生成，待审核
    approved = "approved"      # 人工已审核
    publishing = "publishing"
    done = "done"


class Sku(BaseModel):
    color: str = ""
    size: str = ""
    price: float = 0
    stock: int = 0
    sku_code: str = ""


class PlatformListing(BaseModel):
    """某个平台上的具体文案（标题、类目长度/风格规则各不相同）。"""
    title: str = ""
    category_path: list[str] = Field(default_factory=list)  # 如 ["女装", "休闲裤"]
    category_id: str = ""        # 平台类目 ID，人工或映射表补齐
    selling_points: list[str] = Field(default_factory=list)
    description: str = ""        # 详情文案（纯文本/简单 HTML）
    keywords: list[str] = Field(default_factory=list)
    extra: dict = Field(default_factory=dict)  # 平台特有字段，如天猫 brand_id


class ProductAttributes(BaseModel):
    category: str = ""           # 通用品类，如 "牛仔裤"
    gender: str = ""
    colors: list[str] = Field(default_factory=list)
    material: str = ""           # AI 推测，需人工确认
    fit: str = ""                # 版型
    waist: str = ""              # 腰型
    style: str = ""
    season: str = ""
    length: str = ""
    others: dict[str, str] = Field(default_factory=dict)


class Product(BaseModel):
    id: str
    name: str = ""               # 内部名称
    status: ProductStatus = ProductStatus.draft
    images: list[str] = Field(default_factory=list)   # 本地相对路径
    attributes: ProductAttributes = Field(default_factory=ProductAttributes)
    skus: list[Sku] = Field(default_factory=list)
    listings: dict[str, PlatformListing] = Field(default_factory=dict)  # key = Platform
    uncertain_fields: list[str] = Field(default_factory=list)  # AI 不确定、需人工重点确认
    compliance_issues: list[str] = Field(default_factory=list)
    publish_results: dict[str, dict] = Field(default_factory=dict)
    created_at: str = ""
    updated_at: str = ""
