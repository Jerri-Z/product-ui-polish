"""把引导层脚本引用注入到主页面和 iframe 子页面（幂等，重复运行不重复注入）。

用法：
  python inject_guide.py --main <主HTML> --pages <pages目录> --guide <guide.js> --frame <guide-frame.js>

实际引导逻辑在 assets/guide.js 和 assets/guide-frame.js，复制到目标目录后按需改 STEPS 配置。
"""
import argparse
import io
import os


def patch(path, tag):
    raw = io.open(path, "rb").read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    s = raw.decode("utf-8-sig" if bom else "utf-8")
    if tag in s:
        return "already"
    i = s.rfind("</body>")
    if i < 0:
        return "NO_BODY"
    s = s[:i] + tag + "\n" + s[i:]
    out = (b"\xef\xbb\xbf" if bom else b"") + s.encode("utf-8")
    io.open(path, "wb").write(out)
    return "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", required=True)
    ap.add_argument("--pages", required=True)
    ap.add_argument("--guide", default="guide.js")
    ap.add_argument("--frame", default="../guide-frame.js")
    args = ap.parse_args()

    print("main:", patch(args.main, f'<script src="{args.guide}"></script>'))
    for f in sorted(os.listdir(args.pages)):
        if f.endswith(".html"):
            print(f, patch(os.path.join(args.pages, f), f'<script src="{args.frame}"></script>'))


if __name__ == "__main__":
    main()
