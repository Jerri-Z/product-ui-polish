#!/usr/bin/env python
"""界面减法审查用的量测工具。

在真实浏览器里打开页面，输出可以写进交付说明的数字：
元素的位置和尺寸、覆盖框是否包含目标、两个元素是否重叠、
动画过程中位置和透明度的变化、页面上可见文本里的 AI 味词和重复文案。

依赖 Playwright（pip install playwright && playwright install chromium）。

用法示例：
  # 量几个元素
  audit_ui.py --url index.html --box .card --box ".card .title"

  # 检查引导焦点框是否框住了所有目标，是否框多了空白
  audit_ui.py --url index.html --cover ".guide .highlight" --targets ".tab-a,.tab-b,.tab-c"

  # 检查提示卡是否遮住了按钮
  audit_ui.py --url index.html --overlap ".card,.primary-button"

  # 点击后采样焦点框，查找动画回跳
  audit_ui.py --url index.html --click "#start" --sample ".guide .highlight" --sample-count 10

  # 扫描页面可见文本
  audit_ui.py --url index.html --text

  # 目标在 iframe 里
  audit_ui.py --url index.html --frame "#content" --box ".sidebar" --text

  # 首次进入状态：先清空本地存储
  audit_ui.py --url index.html --reset-storage --shot first.png

选择器写的是 CSS 选择器。多个目标用英文逗号分隔。
"""
import argparse
import json
import sys
from pathlib import Path

# Windows 控制台默认不是 UTF-8，中文输出会报错。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

TOLERANCE = 2  # 像素容差，抵消亚像素取整

AI_WORDS = [
    # 中文
    "赋能", "助力", "打造", "一站式", "全方位", "无缝", "闭环", "抓手", "智能化", "极致",
    "欢迎使用", "欢迎来到", "轮到你", "等你操作", "弹窗出来了", "很好", "做得好", "太棒了",
    "恭喜", "温馨提示", "都会了", "开始体验", "立即体验", "轻松", "快速上手", "一键",
    " noteworthy", "原型演示", "演示数据", "不会真正", "不会真实",
    # 英文（小写比较）
    "empower", "seamless", "leverage", "robust", "unlock", "elevate", "streamline",
    "supercharge", "welcome to", "effortless", "it's not", "it is not", "congratulations",
]

RECT_JS = """(sel) => {
  const el = document.querySelector(sel);
  if (!el) return null;
  const r = el.getBoundingClientRect();
  const cs = getComputedStyle(el);
  return {
    x: r.left, y: r.top, w: r.width, h: r.height,
    right: r.right, bottom: r.bottom,
    opacity: parseFloat(cs.opacity),
    visible: r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'
  };
}"""

TEXT_JS = """() => {
  const out = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    const t = node.textContent.replace(/\\s+/g, ' ').trim();
    if (t.length < 2) continue;
    const el = node.parentElement;
    if (!el) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (el.getClientRects().length === 0) continue;
    out.push({ text: t, tag: el.tagName.toLowerCase(), cls: (el.className && el.className.baseVal === undefined ? el.className : '').toString().slice(0, 60), in_row: !!el.closest('tr,[role=row]') });
  }
  return out;
}"""


def resolve_target(url_or_path):
    """本地路径转成 file 地址；允许在路径后带 ?查询串。"""
    base, _, query = url_or_path.partition("?")
    p = Path(base)
    if p.exists():
        return p.resolve().as_uri() + (("?" + query) if query else "")
    return url_or_path


def open_context(browser, args, errors):
    """打开页面，返回 (page, 查询上下文, iframe 在页面中的偏移)。"""
    page = browser.new_page(viewport={"width": args.viewport[0], "height": args.viewport[1]})
    page.on("pageerror", lambda e: errors.append(str(e)[:200]))
    page.goto(resolve_target(args.url))
    page.wait_for_timeout(args.wait)
    if args.reset_storage:
        page.evaluate("() => localStorage.clear()")
        page.reload()
        page.wait_for_timeout(args.wait)
    ctx, offset = page, {"x": 0.0, "y": 0.0}
    if args.frame:
        handle = page.query_selector(args.frame)
        if not handle:
            raise SystemExit("找不到 iframe: " + args.frame)
        offset = handle.evaluate(
            "(el) => { const r = el.getBoundingClientRect(); return {x: r.left, y: r.top}; }"
        )
        ctx = handle.content_frame()
    return page, ctx, offset


def rect(ctx, offset, sel):
    r = ctx.evaluate(RECT_JS, sel)
    if not r:
        return None
    r["x"] += offset["x"]
    r["y"] += offset["y"]
    r["right"] += offset["x"]
    r["bottom"] += offset["y"]
    r["sel"] = sel
    return r


def contains(cover, target, tol=TOLERANCE):
    return (target["x"] >= cover["x"] - tol and target["y"] >= cover["y"] - tol
            and target["right"] <= cover["right"] + tol and target["bottom"] <= cover["bottom"] + tol)


def intersects(a, b):
    return not (a["right"] <= b["x"] or b["right"] <= a["x"] or a["bottom"] <= b["y"] or b["bottom"] <= a["y"])


def round_rect(r):
    if not r:
        return None
    out = {k: round(v) for k, v in r.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    out["sel"] = r["sel"]
    out["visible"] = r["visible"]
    return out


def union(rects):
    xs = [r["x"] for r in rects]
    ys = [r["y"] for r in rects]
    rights = [r["right"] for r in rects]
    bottoms = [r["bottom"] for r in rects]
    return {"x": min(xs), "y": min(ys), "right": max(rights), "bottom": max(bottoms),
            "w": max(rights) - min(xs), "h": max(bottoms) - min(ys)}


def area(r):
    return max(0.0, r["w"]) * max(0.0, r["h"])


def scan_text(items):
    hits, seen = [], {}
    # 表格每一行都有相同的按钮文字，属于正常重复，不计入。
    non_row = [it for it in items if not it.get("in_row")]
    for it in items:
        t = it["text"]
        low = t.lower()
        for w in AI_WORDS:
            if w in low:
                hits.append({"word": w.strip(), "text": t})
    for it in non_row:
        seen[it["text"]] = seen.get(it["text"], 0) + 1
    duplicates = [{"text": t, "count": n} for t, n in seen.items() if n >= 2]

    parallels = []
    for it in non_row:
        parts = [p.strip() for p in it["text"].split("，") if p.strip()]
        if len(parts) < 3:
            continue
        lens = [len(p) for p in parts]
        if max(lens) - min(lens) <= 3:
            parallels.append(it["text"])
    return {"count": len(items), "ai_word_hits": hits, "duplicates": duplicates, "parallel_structures": parallels}


def detect_reverse(samples):
    """起点到终点的方向为主方向；某一步位移与主方向相反且超过 4px，记为回退。"""
    moves = []
    if len(samples) < 3:
        return moves
    sx, sy = samples[0]["x"], samples[0]["y"]
    ex, ey = samples[-1]["x"], samples[-1]["y"]
    mx, my = ex - sx, ey - sy
    mag = (mx * mx + my * my) ** 0.5
    if mag < 4:
        return moves
    ux, uy = mx / mag, my / mag
    for i in range(1, len(samples)):
        dx = samples[i]["x"] - samples[i - 1]["x"]
        dy = samples[i]["y"] - samples[i - 1]["y"]
        step = (dx * dx + dy * dy) ** 0.5
        if step > 4 and (dx * ux + dy * uy) / step < -0.5:
            moves.append({"index": i, "dx": round(dx), "dy": round(dy)})
    return moves


def main():
    ap = argparse.ArgumentParser(description="界面减法审查量测工具", formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True, help="页面地址或本地文件路径")
    ap.add_argument("--viewport", default="1440x900", help="视口，默认 1440x900")
    ap.add_argument("--frame", help="iframe 的 CSS 选择器；给出后其余选择器都在该 iframe 内查询")
    ap.add_argument("--box", action="append", default=[], help="要量矩形的元素，可重复")
    ap.add_argument("--cover", help="覆盖框选择器，配合 --targets")
    ap.add_argument("--targets", help="被覆盖的目标，逗号分隔")
    ap.add_argument("--overlap", action="append", default=[], help="逗号分隔的两个选择器，检查是否重叠，可重复")
    ap.add_argument("--text", action="store_true", help="扫描可见文本")
    ap.add_argument("--click", help="采样前先点击的元素")
    ap.add_argument("--sample", help="要采样的元素")
    ap.add_argument("--sample-count", type=int, default=10)
    ap.add_argument("--sample-interval", type=int, default=150)
    ap.add_argument("--shot", help="截图保存路径")
    ap.add_argument("--reset-storage", action="store_true", help="先清空 localStorage 再重载，模拟首次进入")
    ap.add_argument("--wait", type=int, default=1000, help="页面加载后等待的毫秒数")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()
    try:
        args.viewport = tuple(int(v) for v in args.viewport.lower().split("x"))
    except ValueError:
        raise SystemExit("--viewport 格式应为 宽x高，例如 1440x900")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("未安装 Playwright：pip install playwright && playwright install chromium")

    result = {"url": args.url, "viewport": list(args.viewport), "errors": []}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        page, ctx, offset = open_context(browser, args, result["errors"])

        if args.box:
            result["boxes"] = [round_rect(rect(ctx, offset, s)) for s in args.box]

        if args.cover and args.targets:
            cover = rect(ctx, offset, args.cover)
            rects = [rect(ctx, offset, s.strip()) for s in args.targets.split(",") if s.strip()]
            rects = [r for r in rects if r]
            if cover and rects:
                u = union(rects)
                missing = [r["sel"] for r in rects if not contains(cover, r)]
                result["cover"] = {
                    "cover": round_rect(cover),
                    "targets": [round_rect(r) for r in rects],
                    "not_found": [s.strip() for s in args.targets.split(",") if s.strip() and not ctx.evaluate(RECT_JS, s.strip())],
                    "all_inside": not missing,
                    "outside": missing,
                    "extra_area_ratio": round(max(0.0, area(cover) - area(u)) / area(u), 2) if area(u) else None,
                }
            else:
                result["cover"] = {"error": "覆盖框或目标未找到"}

        for pair in args.overlap or []:
            sels = [s.strip() for s in pair.split(",") if s.strip()]
            if len(sels) != 2:
                result.setdefault("overlaps", []).append({"pair": pair, "error": "需要两个选择器"})
                continue
            a, b = rect(ctx, offset, sels[0]), rect(ctx, offset, sels[1])
            result.setdefault("overlaps", []).append(
                {"a": sels[0], "b": sels[1], "a_rect": round_rect(a), "b_rect": round_rect(b),
                 "overlaps": bool(a and b and intersects(a, b))}
            )

        if args.text:
            items = ctx.evaluate(TEXT_JS)
            result["text"] = scan_text(items)
            result["text"]["items"] = items

        if args.sample:
            if args.click:
                ctx.evaluate("(sel) => document.querySelector(sel).click()", args.click)
            samples = []
            for i in range(args.sample_count):
                r = ctx.evaluate(RECT_JS, args.sample)
                samples.append({"t": i * args.sample_interval,
                                "x": round(r["x"] + offset["x"]) if r else None,
                                "y": round(r["y"] + offset["y"]) if r else None,
                                "opacity": r["opacity"] if r else None})
                page.wait_for_timeout(args.sample_interval)
            clean = [s for s in samples if s["x"] is not None]
            result["sample"] = {
                "sel": args.sample, "after_click": args.click, "samples": samples,
                "reverse_moves": detect_reverse(clean) if clean else [],
            }

        if args.shot:
            Path(args.shot).parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=args.shot)
            result["shot"] = str(Path(args.shot).resolve())
        browser.close()

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    def fmt(r):
        return "x=%d y=%d w=%d h=%d%s" % (r["x"], r["y"], r["w"], r["h"], "" if r["visible"] else "（不可见）")

    print("页面:", args.url, "视口:", "%dx%d" % args.viewport)
    for r in result.get("boxes", []):
        print("元素", r["sel"], "→", fmt(r) if r else "未找到")
    if "cover" in result:
        c = result["cover"]
        if "error" in c:
            print("覆盖检查:", c["error"])
        else:
            print("覆盖框:", fmt(c["cover"]))
            for t in c["targets"]:
                mark = "✓" if contains(c["cover"], t) else "✗"
                print("  %s %s → %s" % (mark, t["sel"], fmt(t)))
            print("全部包含:", "是" if c["all_inside"] else "否")
            if c.get("not_found"):
                print("未找到的目标:", ", ".join(c["not_found"]))
            if c["extra_area_ratio"] is not None:
                print("超出目标范围的面积占比: %.0f%%" % (c["extra_area_ratio"] * 100))
    for o in result.get("overlaps", []):
        if "error" in o:
            print("重叠检查:", o["pair"], o["error"])
        else:
            print("重叠检查: %s 与 %s → %s" % (o["a"], o["b"], "重叠" if o["overlaps"] else "不重叠"))
    if "sample" in result:
        s = result["sample"]
        print("采样:", s["sel"], "共 %d 次，间隔 %dms" % (len(s["samples"]), args.sample_interval))
        for p in s["samples"]:
            print("  t=%4dms  x=%s y=%s  opacity=%s" % (p["t"], p["x"], p["y"], p["opacity"]))
        print("回跳:", "无" if not s["reverse_moves"] else json.dumps(s["reverse_moves"], ensure_ascii=False))
    if "text" in result:
        t = result["text"]
        print("可见文本:", t["count"], "条")
        print("AI 味命中:", len(t["ai_word_hits"]))
        for h in t["ai_word_hits"]:
            print("  [%s] %s" % (h["word"], h["text"]))
        print("疑似排比:", len(t["parallel_structures"]))
        for p in t["parallel_structures"]:
            print("  ", p)
        print("重复文本:", len(t["duplicates"]))
        for d in t["duplicates"][:20]:
            print("  ×%d  %s" % (d["count"], d["text"]))
    if result["errors"]:
        print("脚本报错:")
        for e in result["errors"]:
            print("  ", e)
    if "shot" in result:
        print("截图:", result["shot"])


if __name__ == "__main__":
    main()
