# AI 多平台上架助手（MVP）

上传商品样例图，由 AI 识别属性并生成各平台标题和详情，人工审核后，用 RPA 在你自己已登录的浏览器里自动填写发布页。

```
样例图 → AI 生成（属性/类目/标题/卖点/详情）→ 统一商品数据(SQLite) → 人工审核 → 执行层（RPA / 以后接 API）
```

## 快速开始

```bat
cd C:\Users\user\.gemini\antigravity\scratch\ai-lister
run.bat
```

第一次运行会自动创建虚拟环境、安装依赖、复制 `.env`，然后打开 http://127.0.0.1:8000 。

1. **配置 AI**：编辑 `.env`，填写 `AI_BASE_URL`、`AI_API_KEY`、`AI_MODEL`（需要支持图片的模型，比如 qwen-vl-max、gemini-2.5-flash、gpt-4o）。不填 key 时是 MOCK 模式，可以先把流程走一遍。
2. **首次登录淘宝**（登录态保存在 `data/browser_profiles/taobao`，只需登录一次）：
   ```bat
   .venv\Scripts\python -m scripts.inspect taobao
   ```
3. **校准选择器（重要）**：淘宝后台经常改版，[selectors/taobao.json](app/publishers/selectors/taobao.json) 里的选择器只是初始猜测。用下面的命令打开 Inspector，点选标题框、主图上传、卖点、详情等元素，把得到的选择器填进去：
   ```bat
   .venv\Scripts\python -m scripts.inspect taobao --pause
   ```
4. 在网页里上传图片 → 检查和修改 → 「审核通过」→ 勾选平台 →「一键上架」。浏览器会自动打开并填写，**按页面顶部的橙色提示操作，最后由你手动点提交**。

## 目录结构

| 路径 | 说明 |
|---|---|
| `app/models.py` | 统一商品模型（整个系统的核心） |
| `app/ai/` | 大模型调用（OpenAI 兼容协议）、提示词、生成逻辑 |
| `app/compliance.py` | 广告法违禁词检查 |
| `app/publishers/base.py` | 执行层接口，新增平台就实现一个 `Publisher` |
| `app/publishers/rpa_base.py` | RPA 通用能力：持久登录态、多候选选择器、人类节奏、AI 自愈定位 |
| `app/publishers/taobao_rpa.py` | 淘宝发布流程 |
| `app/publishers/selectors/*.json` | 各平台元素选择器（随改版维护） |
| `app/static/` | 审核界面 |
| `data/` | 数据库、上传的图片、截图、浏览器登录态（不要外传） |

## 安全与合规约定

- 默认 `RPA_CONFIRM_BEFORE_SUBMIT=true`：只自动填写，**最后一步由人点提交**。
- 遇到登录、滑块验证码时，流程只提示并等待人工处理，不做任何绕过。
- 任务单线程串行执行，操作之间有随机间隔，降低风控风险。仍建议控制每天的上架量。
- AI 推测的面料、成分必须人工确认，避免描述不符。

## 后续扩展

- [ ] 天猫：在淘宝流程基础上增加品牌、资质字段，维护 `cat_id ↔ brand_id` 对照表
- [ ] 拼多多：`pinduoduo_rpa.py` 加定时批量执行
- [ ] 多规格 SKU 自动填写
- [ ] 类目映射库：AI 建议类目 → 平台类目 ID（人工确认过的结果保存下来复用）
- [ ] 白底主图、详情长图生成
- [ ] 亚马逊走 SP-API（`amazon_api.py`）
