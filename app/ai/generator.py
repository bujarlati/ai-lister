from __future__ import annotations

from pathlib import Path

from ..compliance import check_product
from ..config import BASE_DIR, settings
from ..models import PlatformListing, Product, ProductAttributes, ProductStatus
from .prompts import SYSTEM_PROMPT, build_user_prompt
from .provider import get_provider

TITLE_LIMITS = {"taobao": 60, "tmall": 60, "pinduoduo": 60, "jd": 90}  # 按字节：汉字算 2


def _byte_len(s: str) -> int:
    return sum(2 if ord(ch) > 127 else 1 for ch in s)


def _mock_result(platforms: list[str]) -> dict:
    listing = {
        "title": "高腰直筒牛仔裤女春秋新款宽松显瘦垂感阔腿拖地长裤",
        "category_path": ["女装", "裤子", "牛仔裤"],
        "selling_points": ["高腰设计拉长腿部比例", "直筒版型包容腿型", "垂感面料舒适不闷"],
        "description": "【产品亮点】高腰直筒设计……\n【面料说明】棉混纺（以吊牌为准）\n【尺码建议】按平时尺码选择\n【洗涤保养】反面冷水手洗",
        "keywords": ["牛仔裤女", "直筒裤", "高腰"],
    }
    return {
        "name": "高腰直筒牛仔裤（MOCK）",
        "attributes": {
            "category": "直筒牛仔裤", "gender": "女", "colors": ["浅蓝"], "material": "棉混纺（推测）",
            "fit": "直筒", "waist": "高腰", "style": "休闲", "season": "春秋", "length": "长裤",
        },
        "listings": {p: listing for p in platforms},
        "uncertain_fields": ["material：面料成分无法从图片确认（当前为 MOCK 数据，配置 AI_API_KEY 后使用真实模型）"],
    }


def generate_for_product(product: Product, platforms: list[str], hint: str = "") -> Product:
    images = [BASE_DIR / p for p in product.images][:4]  # 控制 token 成本
    if settings.mock_ai:
        data = _mock_result(platforms)
    else:
        data = get_provider().chat_json(SYSTEM_PROMPT, build_user_prompt(platforms, hint), images)

    product.name = data.get("name") or product.name
    product.attributes = ProductAttributes.model_validate(data.get("attributes") or {})
    product.uncertain_fields = list(data.get("uncertain_fields") or [])
    for p, v in (data.get("listings") or {}).items():
        listing = PlatformListing.model_validate(v)
        limit = TITLE_LIMITS.get(p)
        if limit and _byte_len(listing.title) > limit:
            product.uncertain_fields.append(f"{p} 标题超长（{_byte_len(listing.title)}/{limit} 字节），请精简")
        product.listings[p] = listing

    product.compliance_issues = check_product(product)
    product.status = ProductStatus.generated
    return product
