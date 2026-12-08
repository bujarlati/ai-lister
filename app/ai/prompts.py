SYSTEM_PROMPT = """你是资深电商运营 + 商品文案专家，熟悉淘宝、天猫、拼多多、京东、亚马逊的上架规则。
你会根据商品图片识别商品属性，并为各平台分别生成符合规则的上架内容。
要求：
1. 只根据图片能看到的信息判断；看不出来的（如面料成分、具体克重）给出"推测"并放进 uncertain_fields。
2. 严禁使用《广告法》违禁词：最、第一、顶级、极致、国家级、全网首发、100%、绝对、万能 等。
3. 不得编造品牌、认证、销量、功效。
4. 只输出 JSON，不要任何解释。"""

PLATFORM_RULES = {
    "taobao": "淘宝：标题不超过30个汉字(60字符)，核心词+属性词+风格词+场景词组合，不堆砌重复词；卖点3-5条；详情文案分段：产品亮点/面料说明/尺码建议/洗涤保养。",
    "tmall": "天猫：标题不超过30个汉字，需以品牌名开头（品牌未知时用\"【品牌】\"占位）；风格更规范、品质感；详情同淘宝结构。",
    "pinduoduo": "拼多多：标题不超过30个汉字，突出性价比和使用场景，口语化；卖点简洁直接。",
    "jd": "京东：标题不超过45个汉字，品牌+品名+核心属性+规格，偏理性参数化。",
    "amazon": "Amazon (English)：Title ≤ 200 chars, format: Brand + Product Type + Key Features + Material + Fit + Color; 5 bullet points in selling_points; description in English.",
}


def build_user_prompt(platforms: list[str], hint: str = "") -> str:
    rules = "\n".join(f"- {PLATFORM_RULES[p]}" for p in platforms if p in PLATFORM_RULES)
    return f"""请识别图片中的商品，并为以下平台生成上架内容：
{rules}

{f"商家补充信息：{hint}" if hint else ""}

严格按如下 JSON 结构输出（listings 只包含上面列出的平台）：
{{
  "name": "内部商品名，简短",
  "attributes": {{
    "category": "通用品类，如 直筒牛仔裤",
    "gender": "男/女/中性",
    "colors": ["图片中出现的颜色"],
    "material": "面料（推测）",
    "fit": "版型，如 直筒/阔腿/修身",
    "waist": "腰型，如 高腰/中腰",
    "style": "风格",
    "season": "适用季节",
    "length": "裤长，如 九分/长裤",
    "others": {{"其他可见特征": "值"}}
  }},
  "listings": {{
    "<platform>": {{
      "title": "",
      "category_path": ["一级类目", "二级类目", "叶子类目"],
      "selling_points": ["", ""],
      "description": "完整详情文案，可分段",
      "keywords": ["搜索关键词"]
    }}
  }},
  "uncertain_fields": ["需要人工确认的字段说明，如 material：面料成分无法从图片确认"]
}}"""
