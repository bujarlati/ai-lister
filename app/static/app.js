const PF_NAMES = { taobao: "淘宝", tmall: "天猫", pinduoduo: "拼多多", jd: "京东", amazon: "亚马逊" };
const STATUS_NAMES = { draft: "草稿", generated: "待审核", approved: "已审核", publishing: "上架中", done: "已处理" };
const ATTR_NAMES = { category: "品类", gender: "性别", colors: "颜色(逗号分隔)", material: "面料", fit: "版型", waist: "腰型", style: "风格", season: "季节", length: "裤长" };
const TITLE_LIMIT = { taobao: 60, tmall: 60, pinduoduo: 60, jd: 90, amazon: 200 };

let META = {}, cur = null, curTab = null, pollTimer = null;
const $ = (s) => document.querySelector(s);
const byteLen = (s) => [...(s || "")].reduce((n, c) => n + (c.charCodeAt(0) > 127 ? 2 : 1), 0);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

function toast(msg, ms = 3000) {
  const t = $("#toast"); t.textContent = msg; t.style.display = "block";
  clearTimeout(t._h); t._h = setTimeout(() => (t.style.display = "none"), ms);
}

async function api(url, opts = {}) {
  const r = await fetch(url, opts);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || r.statusText);
  return data;
}
const json = (method, body) => ({ method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

async function init() {
  META = await api("/api/meta");
  $("#meta").textContent = META.mock_ai ? "⚠ 未配置 AI_API_KEY，当前为 MOCK 模式" : `AI 模型：${META.model}`;
  $("#pfChecks").innerHTML = META.all_platforms.map((p) =>
    `<label><input type="checkbox" value="${p}" ${["taobao", "tmall", "pinduoduo"].includes(p) ? "checked" : ""}>${PF_NAMES[p]}</label>`).join("");
  await loadList();
}

async function loadList() {
  const items = await api("/api/products");
  $("#list").innerHTML = items.map((p) => `
    <li data-id="${p.id}" class="${cur && cur.id === p.id ? "active" : ""}">
      ${p.images[0] ? `<img src="/${p.images[0].replace(/^data\//, "data/")}">` : ""}
      <div><div>${esc(p.name || p.id)}</div><small>${STATUS_NAMES[p.status] || p.status}</small></div>
    </li>`).join("") || "<small>暂无商品</small>";
  $("#list").querySelectorAll("li").forEach((li) => (li.onclick = () => openProduct(li.dataset.id)));
}

$("#uploadForm").onsubmit = async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const pfs = [...$("#pfChecks").querySelectorAll("input:checked")].map((i) => i.value);
  if (!pfs.length) return toast("请至少选择一个平台");
  fd.set("platforms", pfs.join(","));
  const btn = $("#uploadBtn"); btn.disabled = true; btn.textContent = "AI 生成中…";
  try {
    const p = await api("/api/products", { method: "POST", body: fd });
    e.target.reset(); await loadList(); openProduct(p.id);
  } catch (err) { toast(err.message, 6000); await loadList(); }
  finally { btn.disabled = false; btn.textContent = "上传并 AI 生成"; }
};

async function openProduct(id) {
  cur = await api(`/api/products/${id}`);
  if (!curTab || !cur.listings[curTab]) curTab = Object.keys(cur.listings)[0];
  render(); loadList();
  clearTimeout(pollTimer);
  if (cur.status === "publishing") pollTimer = setTimeout(() => openProduct(id), 3000);
}

function render() {
  $("#editor").classList.remove("hidden");
  $("#name").value = cur.name;
  $("#status").textContent = STATUS_NAMES[cur.status] || cur.status;
  $("#images").innerHTML = cur.images.map((i) => `<img src="/${i}">`).join("");

  let w = "";
  if (cur.compliance_issues.length) w += `<div class="warn err">违禁词：<ul>${cur.compliance_issues.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>`;
  if (cur.uncertain_fields.length) w += `<div class="warn">AI 不确定，请人工确认：<ul>${cur.uncertain_fields.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>`;
  $("#warnings").innerHTML = w;

  $("#attrs").innerHTML = Object.entries(ATTR_NAMES).map(([k, label]) => {
    const v = Array.isArray(cur.attributes[k]) ? cur.attributes[k].join(",") : cur.attributes[k] || "";
    return `<div><label>${label}</label><input data-attr="${k}" value="${esc(v)}"></div>`;
  }).join("");

  renderSkus();
  $("#tabs").innerHTML = Object.keys(cur.listings).map((p) =>
    `<button data-pf="${p}" class="${p === curTab ? "active" : ""}">${PF_NAMES[p] || p}</button>`).join("");
  $("#tabs").querySelectorAll("button").forEach((b) => (b.onclick = () => { collect(); curTab = b.dataset.pf; render(); }));
  renderListing();

  $("#pubChecks").innerHTML = Object.keys(cur.listings).map((p) => {
    const ok = META.publishable_platforms.includes(p);
    return `<label title="${ok ? "" : "暂未实现自动上架"}"><input type="checkbox" value="${p}" ${ok ? "checked" : "disabled"}>${PF_NAMES[p]}</label>`;
  }).join("");

  $("#logs").innerHTML = (cur.logs || []).map((l) => `
    <div class="log"><b>${PF_NAMES[l.platform] || l.platform}</b>
      <span class="${l.ok ? "ok" : "fail"}">${l.ok ? "✔" : "✘"}</span> ${esc(l.message)}
      ${l.screenshot ? `<a href="/${l.screenshot}" target="_blank">截图</a>` : ""}
      <small> ${l.created_at}</small></div>`).join("") ||
    Object.entries(cur.publish_results || {}).map(([p, r]) => `<div class="log">${PF_NAMES[p]}：${esc(r.message)}</div>`).join("") || "<small>暂无</small>";
}

function renderSkus() {
  $("#skus tbody").innerHTML = cur.skus.map((s, i) => `<tr data-i="${i}">
    <td><input data-k="color" value="${esc(s.color)}"></td><td><input data-k="size" value="${esc(s.size)}"></td>
    <td><input data-k="price" type="number" step="0.01" value="${s.price}"></td><td><input data-k="stock" type="number" value="${s.stock}"></td>
    <td><input data-k="sku_code" value="${esc(s.sku_code)}"></td><td><button class="ghost" data-del="${i}">删</button></td></tr>`).join("");
  $("#skus").querySelectorAll("[data-del]").forEach((b) => (b.onclick = () => { collect(); cur.skus.splice(+b.dataset.del, 1); renderSkus(); }));
}

function renderListing() {
  const l = cur.listings[curTab];
  if (!l) return ($("#listing").innerHTML = "<small>无文案</small>");
  const limit = TITLE_LIMIT[curTab] || 60;
  $("#listing").innerHTML = `
    <div class="field"><label>标题 <span id="cnt" class="counter"></span></label><input id="l_title" value="${esc(l.title)}"></div>
    <div class="grid field">
      <div><label>AI 建议类目</label><input id="l_cat" value="${esc(l.category_path.join(" > "))}"></div>
      <div><label>平台类目 ID（填写后可自动进入对应发布页）</label><input id="l_catid" value="${esc(l.category_id)}"></div>
    </div>
    <div class="field"><label>卖点（每行一条）</label><textarea id="l_sp" rows="4">${esc(l.selling_points.join("\n"))}</textarea></div>
    <div class="field"><label>详情文案</label><textarea id="l_desc" rows="10">${esc(l.description)}</textarea></div>
    <div class="field"><label>关键词（逗号分隔）</label><input id="l_kw" value="${esc(l.keywords.join(","))}"></div>`;
  const upd = () => {
    const n = byteLen($("#l_title").value);
    $("#cnt").textContent = `${n}/${limit} 字节`; $("#cnt").className = "counter" + (n > limit ? " over" : "");
  };
  $("#l_title").oninput = upd; upd();
}

function collect() {
  if (!cur) return;
  cur.name = $("#name").value;
  document.querySelectorAll("[data-attr]").forEach((i) => {
    const k = i.dataset.attr;
    cur.attributes[k] = k === "colors" ? i.value.split(/[,，]/).map((s) => s.trim()).filter(Boolean) : i.value;
  });
  document.querySelectorAll("#skus tbody tr").forEach((tr) => {
    const s = cur.skus[+tr.dataset.i];
    tr.querySelectorAll("input").forEach((i) => (s[i.dataset.k] = ["price", "stock"].includes(i.dataset.k) ? Number(i.value) : i.value));
  });
  const l = cur.listings[curTab];
  if (l && $("#l_title")) {
    l.title = $("#l_title").value;
    l.category_path = $("#l_cat").value.split(">").map((s) => s.trim()).filter(Boolean);
    l.category_id = $("#l_catid").value.trim();
    l.selling_points = $("#l_sp").value.split("\n").map((s) => s.trim()).filter(Boolean);
    l.description = $("#l_desc").value;
    l.keywords = $("#l_kw").value.split(/[,，]/).map((s) => s.trim()).filter(Boolean);
  }
}

async function save(silent) {
  collect();
  const { logs, ...body } = cur;
  const saved = await api(`/api/products/${cur.id}`, json("PUT", body));
  cur = { ...saved, logs }; render(); loadList();
  if (!silent) toast("已保存");
}

$("#addSku").onclick = () => { collect(); cur.skus.push({ color: "", size: "", price: 0, stock: 0, sku_code: "" }); renderSkus(); };
$("#genSku").onclick = () => {
  collect();
  const sizes = prompt("输入尺码，逗号分隔", "S,M,L,XL");
  if (!sizes) return;
  const price = Number(prompt("统一价格", "99")) || 0, stock = Number(prompt("每个 SKU 库存", "100")) || 0;
  const colors = cur.attributes.colors.length ? cur.attributes.colors : [""];
  cur.skus = colors.flatMap((c) => sizes.split(/[,，]/).map((s) => ({ color: c, size: s.trim(), price, stock, sku_code: "" })));
  renderSkus();
};
$("#saveBtn").onclick = () => save().catch((e) => toast(e.message));
$("#regenBtn").onclick = async () => {
  if (!confirm("重新生成会覆盖当前文案，确定？")) return;
  const hint = prompt("补充信息（可选）", "") || "";
  const b = $("#regenBtn"); b.disabled = true;
  try { const p = await api(`/api/products/${cur.id}/regenerate`, json("POST", { platforms: Object.keys(cur.listings), hint })); cur = { ...p, logs: cur.logs }; render(); toast("已重新生成"); }
  catch (e) { toast(e.message, 6000); } finally { b.disabled = false; }
};
$("#approveBtn").onclick = async () => {
  try { await save(true); const p = await api(`/api/products/${cur.id}/approve`, { method: "POST" }); cur = { ...p, logs: cur.logs }; render(); loadList(); toast("审核通过"); }
  catch (e) { toast(e.message, 6000); }
};
$("#publishBtn").onclick = async () => {
  const pfs = [...$("#pubChecks").querySelectorAll("input:checked")].map((i) => i.value);
  if (!pfs.length) return toast("请选择要上架的平台");
  try {
    await api(`/api/products/${cur.id}/publish`, json("POST", { platforms: pfs }));
    toast("已加入上架队列，浏览器窗口将自动打开，请按页面顶部橙色提示操作", 6000);
    openProduct(cur.id);
  } catch (e) { toast(e.message, 6000); }
};

init();
