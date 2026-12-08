"""广告法违禁词等合规检查（示例词表，按需扩充）。"""
from .models import Product

BANNED_WORDS = [
    "最", "第一", "唯一", "顶级", "极致", "极品", "国家级", "世界级", "全网首发", "首个",
    "100%", "绝对", "万能", "永久", "无敌", "根治", "特效", "官方推荐", "销量冠军", "史无前例",
]
# "最" 单字误报多，允许的常见组合
ALLOW_PHRASES = ["最近", "最后"]


def find_banned(text: str) -> list[str]:
    cleaned = text
    for a in ALLOW_PHRASES:
        cleaned = cleaned.replace(a, "")
    return [w for w in BANNED_WORDS if w in cleaned]


def check_product(p: Product) -> list[str]:
    issues = []
    for platform, l in p.listings.items():
        for field, text in (
            ("标题", l.title),
            ("卖点", " ".join(l.selling_points)),
            ("详情", l.description),
        ):
            hits = find_banned(text)
            if hits:
                issues.append(f"[{platform}] {field} 含违禁词：{'、'.join(hits)}")
    return issues
