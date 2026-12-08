"""打开指定平台的浏览器（使用独立登录态目录），用于首次登录 / 校准选择器。

用法：
  python -m scripts.inspect taobao          # 打开发布页，可手动登录
  python -m scripts.inspect taobao --pause  # 同时打开 Playwright Inspector，点选元素获取选择器
"""
import sys

from app.publishers.rpa_base import load_selectors, open_context, sync_playwright


def main():
    platform = sys.argv[1] if len(sys.argv) > 1 else "taobao"
    sel = load_selectors(platform)
    with sync_playwright() as pw:
        ctx = open_context(pw, platform)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(sel.get("publish_url", "about:blank"))
        print(f"已打开 {platform}。请在浏览器中完成登录（登录态会保存在 data/browser_profiles/{platform}）。")
        if "--pause" in sys.argv:
            print("Inspector 已打开：点击 'Pick locator' 选择页面元素，把得到的选择器填入 app/publishers/selectors/%s.json" % platform)
            page.pause()
        else:
            input("完成后在此按回车关闭浏览器…")
        ctx.close()


if __name__ == "__main__":
    main()
