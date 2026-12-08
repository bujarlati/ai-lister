"""淘宝 RPA 上架：打开发布页 → 自动填写 → 暂停等人工确认/补全 → 记录结果。

设计原则：
- 默认不自动点"提交"，由人在浏览器中检查后自己点（RPA_CONFIRM_BEFORE_SUBMIT=true）。
- 遇到登录、滑块验证码等，流程只提示并等待人工处理，不做任何绕过。
"""
from __future__ import annotations

import time

from ..config import BASE_DIR, settings
from ..models import PlatformListing, Product
from .base import Publisher, PublishResult
from .rpa_base import RpaSession, load_selectors, open_context, sync_playwright

WAIT_HUMAN_SECONDS = 30 * 60
SUCCESS_HINTS = ["success", "发布成功", "提交成功"]


class TaobaoRpaPublisher(Publisher):
    platform = "taobao"
    mode = "rpa"

    def publish(self, product: Product, listing: PlatformListing) -> PublishResult:
        sel = load_selectors(self.platform)
        with sync_playwright() as pw:
            ctx = open_context(pw, self.platform)
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            s = RpaSession(page, self.platform, sel)
            try:
                url = (
                    sel["publish_url_with_cat"].format(cat_id=listing.category_id)
                    if listing.category_id else sel["publish_url"]
                )
                page.goto(url, wait_until="domcontentloaded")
                s.human_wait(2)

                # 1. 登录检查：未登录则等人工扫码登录
                if any(k in page.url for k in sel.get("login_page_keywords", [])):
                    self._banner(page, "请先在此窗口登录淘宝账号，登录后流程会自动继续")
                    page.wait_for_url(lambda u: not any(k in u for k in sel["login_page_keywords"]),
                                      timeout=10 * 60 * 1000)
                    page.goto(url, wait_until="domcontentloaded")
                    s.human_wait(2)

                # 2. 未指定类目时，等人工选类目进入编辑页
                if not listing.category_id:
                    self._banner(page, f"请选择类目（AI 建议：{' > '.join(listing.category_path)}），进入编辑页后会自动填写")
                    s.locate("title", timeout_ms=10 * 60 * 1000)

                # 3. 自动填写
                missing = []
                if not s.fill("title", listing.title):
                    missing.append("标题")
                imgs = [BASE_DIR / p for p in product.images][:5]
                if not s.upload("main_images_input", imgs):
                    missing.append("主图")
                if not s.fill("selling_points", "；".join(listing.selling_points)):
                    missing.append("卖点")
                if not s.fill("description", listing.description):
                    missing.append("详情")
                if product.skus and len(product.skus) == 1:
                    s.fill("price", str(product.skus[0].price))
                    s.fill("stock", str(product.skus[0].stock))
                elif product.skus:
                    missing.append("SKU 规格（多规格请人工填写）")

                shot = s.screenshot("filled")
                notes = "；".join(s.heal_log)

                # 4. 人工确认提交
                if settings.rpa_confirm_before_submit:
                    tip = "已自动填写完毕。" + (f"以下需人工补全：{'、'.join(missing)}。" if missing else "")
                    self._banner(page, tip + "请检查类目属性等必填项后，手动点击【提交】。完成后可关闭窗口。")
                    ok = self._wait_success_or_close(page)
                else:
                    btn = s.locate("submit_button")
                    if btn is None:
                        return PublishResult(ok=False, message="找不到提交按钮", screenshot=shot)
                    btn.click()
                    s.human_wait(4)
                    ok = self._is_success(page)

                final_shot = s.screenshot("final") if not page.is_closed() else shot
                msg = ("上架成功" if ok else "未检测到发布成功（可能已手动关闭或提交失败，请到后台确认）")
                if missing:
                    msg += f"｜自动填写失败字段：{'、'.join(missing)}"
                if notes:
                    msg += f"｜{notes}"
                return PublishResult(ok=ok, message=msg, screenshot=final_shot)
            except Exception as e:
                return PublishResult(ok=False, message=f"异常：{e}", screenshot=s.screenshot("error"))
            finally:
                try:
                    ctx.close()
                except Exception:
                    pass

    # ---------- helpers ----------
    @staticmethod
    def _banner(page, text: str):
        """在页面顶部显示提示条，告诉操作员该做什么。"""
        try:
            page.evaluate(
                """t => { let b = document.getElementById('__ai_lister_banner');
                if (!b) { b = document.createElement('div'); b.id='__ai_lister_banner';
                  b.style.cssText='position:fixed;top:0;left:0;right:0;z-index:2147483647;background:#ff6a00;color:#fff;padding:10px 16px;font-size:15px;box-shadow:0 2px 8px rgba(0,0,0,.3)';
                  document.body.appendChild(b); }
                b.innerText = '[AI 上架助手] ' + t; }""",
                text,
            )
        except Exception:
            pass

    @staticmethod
    def _is_success(page) -> bool:
        try:
            if any(h in page.url for h in SUCCESS_HINTS):
                return True
            body = page.inner_text("body", timeout=2000)
            return any(h in body for h in SUCCESS_HINTS[1:])
        except Exception:
            return False

    def _wait_success_or_close(self, page) -> bool:
        deadline = time.time() + WAIT_HUMAN_SECONDS
        while time.time() < deadline:
            if page.is_closed():
                return False
            if self._is_success(page):
                return True
            time.sleep(2)
        return False
