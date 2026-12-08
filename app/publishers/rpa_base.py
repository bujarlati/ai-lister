"""Playwright RPA 通用能力：持久化登录态、多候选选择器、人类节奏、AI 自愈定位。"""
from __future__ import annotations

import json
import random
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import BrowserContext, Page, sync_playwright

from ..config import BASE_DIR, settings


def open_context(pw, platform: str) -> BrowserContext:
    """使用本机 Edge/Chrome + 独立用户目录，首次手动登录后登录态会保留。"""
    profile = Path(settings.browser_profile_dir) / platform
    profile.mkdir(parents=True, exist_ok=True)
    kwargs = dict(user_data_dir=str(profile), headless=False, viewport={"width": 1440, "height": 900})
    for channel in ("msedge", "chrome", None):
        try:
            return pw.chromium.launch_persistent_context(channel=channel, **kwargs) if channel \
                else pw.chromium.launch_persistent_context(**kwargs)
        except Exception:
            continue
    raise RuntimeError("无法启动浏览器：请安装 Edge/Chrome，或执行 playwright install chromium")


class RpaSession:
    def __init__(self, page: Page, platform: str, selectors: dict):
        self.page = page
        self.platform = platform
        self.selectors = selectors
        self.heal_log: list[str] = []

    # ---------- 节奏 ----------
    def human_wait(self, factor: float = 1.0):
        base = settings.rpa_action_delay_ms / 1000
        time.sleep(base * factor * random.uniform(0.7, 1.4))

    # ---------- 定位 ----------
    def locate(self, key: str, timeout_ms: int = 4000):
        """依次尝试候选选择器；都失败则调用 AI 自愈。"""
        candidates = self.selectors.get(key, [])
        for sel in candidates:
            loc = self.page.locator(sel).first
            try:
                loc.wait_for(state="visible", timeout=timeout_ms)
                return loc
            except Exception:
                continue
        healed = self._ai_heal(key)
        if healed:
            return self.page.locator(healed).first
        return None

    def _ai_heal(self, key: str) -> str | None:
        """把页面可交互元素的摘要发给大模型，让它挑出最可能的元素。成功后写回选择器文件。"""
        if settings.mock_ai:
            return None
        try:
            from ..ai.provider import get_provider

            elements = self.page.evaluate(
                """() => Array.from(document.querySelectorAll('input,textarea,button,[contenteditable=true]'))
                .filter(e => e.offsetParent !== null).slice(0, 150).map((e, i) => {
                    e.setAttribute('data-ai-idx', i);
                    const label = e.closest('[class*=form-item],[class*=formItem],label')?.innerText?.slice(0,40) || '';
                    return {i, tag: e.tagName, type: e.type||'', name: e.name||'', placeholder: e.placeholder||'',
                            text: (e.innerText||e.value||'').slice(0,30), label};
                })"""
            )
            data = get_provider().chat_json(
                "你是网页自动化助手，只输出 JSON。",
                f"页面上可交互元素如下：{json.dumps(elements, ensure_ascii=False)}\n"
                f"请找出用于『{key}』的元素，输出 {{\"i\": 序号}}，找不到输出 {{\"i\": -1}}。",
            )
            idx = int(data.get("i", -1))
            if idx < 0:
                return None
            sel = f"[data-ai-idx='{idx}']"
            self.heal_log.append(f"{key} -> AI 自愈定位到元素 #{idx}（请将稳定选择器补充到 selectors 配置）")
            return sel
        except Exception as e:  # 自愈失败不影响主流程
            self.heal_log.append(f"{key} AI 自愈失败：{e}")
            return None

    # ---------- 动作 ----------
    def fill(self, key: str, value: str) -> bool:
        if not value:
            return True
        loc = self.locate(key)
        if loc is None:
            return False
        loc.click()
        self.human_wait(0.5)
        try:
            loc.fill(value)
        except Exception:  # contenteditable 等
            self.page.keyboard.type(value, delay=30)
        self.human_wait()
        return True

    def upload(self, key: str, files: list[Path]) -> bool:
        if not files:
            return True
        loc = self.locate(key)
        if loc is None:
            return False
        loc.set_input_files([str(f) for f in files])
        self.human_wait(3)
        return True

    def screenshot(self, tag: str) -> str:
        name = f"{self.platform}_{tag}_{datetime.now():%Y%m%d_%H%M%S}.png"
        path = Path(settings.screenshot_dir) / name
        try:
            self.page.screenshot(path=str(path), full_page=False)
            return str(path.relative_to(BASE_DIR)).replace("\\", "/")
        except Exception:
            return ""


def load_selectors(platform: str) -> dict:
    path = Path(__file__).parent / "selectors" / f"{platform}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


__all__ = ["sync_playwright", "open_context", "RpaSession", "load_selectors"]
