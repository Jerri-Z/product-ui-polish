"""Web 端：抓取真实 DOM + 全部 CSS，生成 1:1 静态快照页面。

用法：
  python crawl_web.py --config config.json --all
  python crawl_web.py --config config.json --routes recent,myDocument

config.json 示例见 assets/config_web.example.json
依赖：pip install playwright
"""
import argparse
import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

# ---------- 浏览器端执行的采集脚本 ----------
COLLECT_JS = r"""
() => {
  const abs = (u, base) => { try { return new URL(u, base).href; } catch(e) { return u; } };
  let css = '';
  for (const sheet of document.styleSheets) {
    const href = sheet.href || location.href;
    let rules = null;
    try { rules = sheet.cssRules; } catch (e) { continue; }
    let text = '';
    for (const r of rules) text += r.cssText + '\n';
    text = text.replace(/url\((['"]?)([^'")]+)\1\)/g, (m, q, u) => {
      if (/^(data:|https?:|#)/.test(u)) return m;
      return 'url("' + abs(u, href) + '")';
    });
    css += '\n/* ==== ' + href + ' ==== */\n' + text;
  }
  return { css };
}
"""

CLEAN_JS = r"""
() => {
  // 移除原站脚本，避免原型里重跑业务逻辑
  document.querySelectorAll('script').forEach(s => s.remove());
  document.querySelectorAll('link[rel="preload"], link[rel="modulepreload"], link[rel="prefetch"]').forEach(l => l.remove());
  return true;
}
"""

PATCH_CSS = """
html,body{margin:0;padding:0;}
*{-webkit-font-smoothing:antialiased;}
.el-loading-mask,.el-loading-spinner{display:none !important;}
"""


def grab(page, cfg, key, route):
    path, title = route["path"], route.get("title", key)
    url = cfg["base_url"].rstrip("/") + path
    out_dir = Path(cfg["output_dir"])
    print(f"[*] {key} {url}", flush=True)

    page.goto(url, wait_until="domcontentloaded", timeout=cfg.get("timeout_ms", 60000))
    page.wait_for_timeout(cfg.get("settle_ms", 2500))
    try:
        page.wait_for_selector(cfg.get("ready_selector", "main, #app, table"), timeout=15000)
    except Exception:
        pass
    page.wait_for_timeout(cfg.get("settle_ms", 2500))

    data = page.evaluate(COLLECT_JS)
    page.evaluate(CLEAN_JS)
    html = page.evaluate("() => document.documentElement.outerHTML")

    # 关键：去掉 <base href="/xxx/">，否则本地打开解析到 file:///C:/xxx
    html = re.sub(r'<base[^>]*href=["\'][^"\']*["\'][^>]*>', '', html, flags=re.I)

    # 去掉原样式表/预加载链接（样式已内联）
    html = re.sub(r'<link[^>]+rel="stylesheet"[^>]*>', "", html)
    html = re.sub(r'<link[^>]+rel="preload"[^>]*>', "", html)

    style_block = (
        '<style id="__snapshot_css">\n' + data["css"] + '\n</style>\n'
        '<style id="__proto_patch">\n' + PATCH_CSS + '\n</style>\n'
    )
    html = html.replace("</head>", style_block + "</head>")

    (out_dir / "shots").mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(out_dir / "shots" / f"{key}.png"), full_page=True)

    (out_dir / "pages").mkdir(parents=True, exist_ok=True)
    out = out_dir / "pages" / f"{key}.html"
    out.write_text(html, encoding="utf-8")
    print(f"    -> {out} ({len(html)//1024} KB)", flush=True)
    return {"key": key, "path": path, "title": title, "file": out.name}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--routes", default=None)
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    routes = cfg["routes"]
    keys = list(routes) if args.all else (args.routes or "").split(",")
    ctx_kwargs = {}
    if cfg.get("storage_state"):
        ctx_kwargs["storage_state"] = cfg["storage_state"]
    ctx_kwargs["viewport"] = cfg.get("viewport", {"width": 1440, "height": 900})
    ctx_kwargs["locale"] = cfg.get("locale", "zh-CN")

    manifest = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(**ctx_kwargs)
        page = ctx.new_page()
        for k in keys:
            if k not in routes:
                print(f"[!] unknown route {k}")
                continue
            try:
                manifest.append(grab(page, cfg, k, routes[k]))
            except Exception as e:
                print(f"[!] {k} failed: {e}", flush=True)
        browser.close()

    out_dir = Path(cfg["output_dir"])
    mf = out_dir / "manifest.json"
    old = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else []
    merged = {m["key"]: m for m in old}
    for m in manifest:
        merged[m["key"]] = m
    mf.write_text(json.dumps(list(merged.values()), ensure_ascii=False, indent=2), encoding="utf-8")
    print("done:", len(manifest))


if __name__ == "__main__":
    main()
