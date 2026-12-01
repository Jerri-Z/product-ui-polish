"""Windows 桌面客户端：抓控件树 + 窗口截图，导出坐标清单。

依赖：pip install pywinauto pillow
用法：
  python inspect_desktop.py --process 12345 --out ./shots
  python inspect_desktop.py --title "软件标题" --out ./shots
"""
import argparse
import json
from pathlib import Path

from pywinauto import Application, Desktop


def dump_controls(window):
    """递归导出控件树：名称/类型/位置尺寸/AutomationId"""
    result = []

    def walk(el, depth=0):
        if depth > 12:
            return
        try:
            info = el.element_info
            r = el.rectangle()
            item = {
                "depth": depth,
                "name": info.name,
                "type": info.control_type,
                "automation_id": getattr(info, "automation_id", ""),
                "class": info.class_name,
                "rect": [r.left, r.top, r.right, r.bottom],
                "visible": el.is_visible(),
            }
            result.append(item)
        except Exception:
            pass
        try:
            for child in el.children():
                walk(child, depth + 1)
        except Exception:
            pass

    walk(window)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--process", type=int)
    ap.add_argument("--title")
    ap.add_argument("--out", default="./shots")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    if args.process:
        app = Application(backend="uia").connect(process=args.process)
        window = app.top_window()
    elif args.title:
        window = Desktop(backend="uia").window(title=args.title)
        window.wait("exists ready", timeout=10)
    else:
        raise SystemExit("需要 --process 或 --title")

    window.set_focus()
    controls = dump_controls(window)
    (out / "controls.json").write_text(
        json.dumps(controls, ensure_ascii=False, indent=2), encoding="utf-8")
    window.capture_as_image().save(out / "window.png")
    print(f"导出 {len(controls)} 个控件 -> {out}")
    print("提示：自绘区域（如绘图画布）控件树可能读不到，需靠截图重绘")


if __name__ == "__main__":
    main()
