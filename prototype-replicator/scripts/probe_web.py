"""Web 端：抓取浮层（右键菜单/弹窗/抽屉等）DOM + 截图。

两种模式，由 config 的 mode 字段控制：
  manual（默认）— 按预设动作清单逐个触发，适合已知目标
  auto          — 自动发现所有可交互元素，逐个触发并用 DOM diff 抓隐藏层

安全约束：只做"打开"类操作，绝不点击确定/删除/提交等破坏性按钮。
依赖：pip install playwright
配置见 assets/config_web.example.json
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

# ---------- 固定动作片段（manual 模式用） ----------
JS = {
    "click_btn": """(t) => { const b=[...document.querySelectorAll('button')].find(x=>x.innerText.trim()===t); if(b){b.click();return 'ok'} return 'nf'; }""",
    "right_click_row": """(i) => { const tr=document.querySelectorAll('tbody tr')[i]; if(!tr)return 'nf'; const r=tr.getBoundingClientRect(); tr.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,clientX:r.left+180,clientY:r.top+12})); return 'ok'; }""",
    "click_menu": """(t) => { const li=[...document.querySelectorAll('[role="menuitem"]')].filter(e=>e.offsetParent!==null).find(e=>e.innerText.trim().startsWith(t)); if(li){li.click();return 'ok'} return 'nf'; }""",
    "click_text": """(t) => { const el=[...document.querySelectorAll('li,span,div,button')].find(e=>e.innerText&&e.innerText.trim()===t&&e.offsetParent!==null); if(el){el.click();return 'ok'} return 'nf'; }""",
}

# ---------- auto 模式：发现可交互元素，打临时标记 ----------
DISCOVER_JS = r"""
(cfg) => {
  const sels = cfg.selectors || [
    'button', '[role=menuitem]', '[role=tab]', 'a[href]',
    '[class*=dropdown]', '[class*=btn]', '[class*=menu]',
    'tbody tr', 'th [class*=caret]', '[class*=checkbox]'
  ];
  const seen = new Set(), out = [];
  document.querySelectorAll(sels.join(',')).forEach(e => {
    const r = e.getBoundingClientRect();
    const st = getComputedStyle(e);
    if (r.width < 4 || r.height < 4 || st.display === 'none' ||
        st.visibility === 'hidden' || e.offsetParent === null) return;
    if (seen.has(e)) return;
    seen.add(e);
    const idx = out.length;
    e.setAttribute('data__probe', String(idx));
    out.push({
      idx: idx, tag: e.tagName,
      text: (e.innerText || '').trim().slice(0, 40),
      cls: String(e.className || '').slice(0, 60)
    });
  });
  return out;
}
"""

# ---------- 抓浮层 + 生成页面指纹（用于 diff） ----------
CAPTURE = r"""
(sels) => {
  const out = [];
  const pick = (sel, label) => {
    document.querySelectorAll(sel).forEach(e => {
      const st = getComputedStyle(e);
      const r = e.getBoundingClientRect();
      if (st.display === 'none' || st.visibility === 'hidden' || r.width < 40 || r.height < 20) return;
      const cls = String(e.className || '');
      if (cls.includes('tooltip') && !cls.includes('popover') && !cls.includes('dropdown')) return;
      out.push({ kind: label, cls: cls.slice(0, 70), w: Math.round(r.width), h: Math.round(r.height),
                 left: Math.round(r.left), top: Math.round(r.top), html: e.outerHTML });
    });
  };
  (sels || []).forEach((pair, i) => pick(pair.sel, pair.label || 'layer' + i));
  const uniq = [];
  out.forEach((o, i) => {
    !out.some((p, j) => j !== i && p.html.length > o.html.length && p.html.includes(o.html.slice(0, 200))) && uniq.push(o);
  });
  return {
    layers: uniq,
    sig: document.body.innerHTML.length + ':' + document.querySelectorAll('*').length + ':' + uniq.length
  };
}
"""

# 危险动作关键词：这些元素不做 click，只做 hover/右键（通常无害）
DANGEROUS = ('删除', '移除', '清空', '重置', '提交', '确定', '确认', '保存',
             '发布', '销毁', '终止', '退出登录', '登出', '支付', '下单')

DEFAULT_FLOAT_SELS = [
    {"sel": "[role=dialog]", "label": "dialog"},
    {"sel": ".el-dialog", "label": "dialog"},
    {"sel": ".el-drawer", "label": "drawer"},
    {"sel": ".el-popper", "label": "popper"},
    {"sel": "[class*=popover]", "label": "popover"},
    {"sel": "[class*=drawer]", "label": "drawer"},
]


def make_ctx(cfg):
    kw = {}
    if cfg.get("storage_state"):
        kw["storage_state"] = cfg["storage_state"]
    kw["viewport"] = cfg.get("viewport", {"width": 1440, "height": 900})
    kw["locale"] = cfg.get("locale", "zh-CN")
    return kw


def save_layers(items, out, base, report_entry):
    saved = []
    for i, it in enumerate(items):
        fn = out / f"{base}__{it['kind']}{i}.html"
        fn.write_text(it["html"], encoding="utf-8")
        saved.append({**{k: it[k] for k in ("kind", "cls", "w", "h", "left", "top")},
                      "file": fn.name, "size": len(it["html"])})
    report_entry["captured"] = saved
    return saved


def run_manual(cfg, page, out, float_sels, only, settle):
    report = []
    for act in cfg.get("actions", []):
        name = act["name"]
        if only and name not in only:
            continue
        url = cfg["base_url"].rstrip("/") + act["path"]
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(settle)
            logs = []
            for step in act["steps"]:
                js = JS.get(step["action"], step.get("js", ""))
                r = page.evaluate(js, step.get("arg"))
                logs.append(r)
                page.wait_for_timeout(step.get("wait_ms", 1200))
            snap = page.evaluate(CAPTURE, float_sels)
            page.screenshot(path=str(out / f"{name}.png"))
            entry = {"name": name, "logs": logs}
            n = save_layers(snap["layers"], out, name, entry)
            report.append(entry)
            print(f"[{name}] {logs} -> {n} 个浮层", flush=True)
        except Exception as e:
            print(f"[!] {name} 失败: {e}", flush=True)
            report.append({"name": name, "error": str(e)})
    return report


def run_auto(cfg, page, out, float_sels, settle):
    """自动枚举：发现元素 → 逐个触发 → DOM diff → 存模板。每轮 reload 回干净状态。"""
    report = []
    acfg = cfg.get("auto", {})
    max_items = acfg.get("max_items", 60)
    modes = acfg.get("modes", ["click", "contextmenu", "hover"])
    depth = acfg.get("depth", 1)  # 浮层内二次触发的层数
    wait = acfg.get("wait_ms", 450)

    for path in acfg.get("paths", []):
        page_name = path.rstrip("/").split("/")[-1] or "index"
        url = cfg["base_url"].rstrip("/") + path
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(settle)
        baseline_snap = page.evaluate(CAPTURE, float_sels)
        baseline_layers = len(baseline_snap["layers"])

        # 发现并打标记
        elements = page.evaluate(DISCOVER_JS, {"selectors": acfg.get("selectors")})
        if max_items:
            elements = elements[:max_items]
        print(f"[auto:{page_name}] 发现 {len(elements)} 个可交互元素", flush=True)

        page_saved = 0
        for el in elements:
            idx, text, cls = el["idx"], el["text"], el["cls"]
            for mode in modes:
                dangerous = any(w in text for w in DANGEROUS)
                if mode == "click" and dangerous:
                    continue  # 安全：危险按钮不点
                try:
                    # 每轮 reload 回干净状态，重新打标记
                    page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(settle)
                    page.evaluate(DISCOVER_JS, {"selectors": acfg.get("selectors")})
                    loc = page.locator(f'[data__probe="{idx}"]').first
                    if loc.count() == 0:
                        continue
                    if mode == "contextmenu":
                        loc.click(button="right", timeout=2000)
                    elif mode == "hover":
                        loc.hover(timeout=2000)
                    else:
                        loc.click(timeout=2000)
                    page.wait_for_timeout(wait)

                    snap = page.evaluate(CAPTURE, float_sels)
                    # diff：浮层数量增加，或页面指纹变化
                    if len(snap["layers"]) <= baseline_layers and snap["sig"] == baseline_snap["sig"]:
                        continue
                    base = f"auto_{page_name}_{idx:03d}_{mode}"
                    page.screenshot(path=str(out / f"{base}.png"))
                    entry = {"name": base, "element": text or cls, "mode": mode}
                    saved = save_layers(snap["layers"], out, base, entry)
                    report.append(entry)
                    page_saved += len(saved)
                except Exception as e:
                    # 单个元素失败不影响全局
                    print(f"  [skip] {idx} {mode}: {str(e)[:80]}", flush=True)

        print(f"[auto:{page_name}] 保存 {page_saved} 个浮层", flush=True)
    return report


def main():
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else "config.json"
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else None
    cfg = json.loads(Path(cfg_path).read_text(encoding="utf-8"))

    out = Path(cfg["probe_output_dir"])
    out.mkdir(parents=True, exist_ok=True)
    float_sels = cfg.get("float_selectors", DEFAULT_FLOAT_SELS)
    settle = cfg.get("settle_ms", 2600)
    mode = cfg.get("mode", "manual")

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(**make_ctx(cfg))
        page = ctx.new_page()
        if mode == "auto":
            report = run_auto(cfg, page, out, float_sels, settle)
        else:
            report = run_manual(cfg, page, out, float_sels, only, settle)
        b.close()

    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"done, mode={mode}, {len(report)} 条记录")


if __name__ == "__main__":
    main()
