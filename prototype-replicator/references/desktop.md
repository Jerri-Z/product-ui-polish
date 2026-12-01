# Windows 桌面客户端界面复刻

适用于 Windows 桌面软件（如设计工具、企业桌面应用）的 1:1 可点击 HTML 原型。这部分是三端里最特殊的：**桌面应用没有 DOM，抓不到网页结构**，主要靠控件树 + 截图。

## 核心方法

**抓 UIAutomation 控件树拿结构（名称、类型、AutomationId、坐标）+ 截图拿视觉 → 用 HTML/CSS/SVG 重绘。**

控件树相当于桌面版的 DOM：按钮、标签、输入框、菜单都是树上的节点，带名称和坐标。截图提供像素级视觉参照。两者结合重绘成网页原型。

## 前置准备

1. Python 环境装 `pywinauto`（`pip install -U pywinauto`），或 `uiautomation`。
2. 需要像素级定位/截图时，可补 `pyautogui` + `Pillow`。
3. 确认目标软件可正常启动，准备好触发各界面状态的路径。

工具选择：

| 工具 | 定位方式 | 适用 |
|---|---|---|
| pywinauto | UIAutomation / Win32 控件树 | Windows Python 首选，能读控件属性 |
| uiautomation | UIAutomation 树 | 按 AutomationId / Name 找控件 |
| pyautogui | 坐标 + 截图 | 控件树读不到时的兜底（自绘界面） |
| bromium | UIA 树 + XPath | 需要 XPath 定位、免安装 UI 浏览器 |

## 步骤 1：摸清窗口与控件树

用 `scripts/inspect_desktop.py`（模板）列出目标窗口的控件树：

```python
from pywinauto import Application, Desktop
app = Application(backend="uia").connect(process=<pid>)   # 或 .start("path.exe")
app.top_window().print_control_identifiers()             # 打印控件树
```

- `backend="uia"` 用于现代应用（资源管理器、新版软件）；老式 Win32 程序用 `backend="win32"`。
- 关注控件的 `Name`（文案）、`ControlType`（按钮/菜单/表格）、`AutomationId`（稳定标识）、`Rectangle`（坐标尺寸）。
- 自绘界面（如绘图画布、游戏画面）控件树可能读不到细节，这部分只能靠截图。

## 步骤 2：抓截图

对目标窗口截图存档：

```python
from pywinauto import Application
app.top_window().capture_as_image().save("window_home.png")
```

- 每个界面状态存一张，作为重绘参照。
- 需要全屏时用 `PIL.ImageGrab.grab()`。
- 命名规范同 App 端：`模块_页面` 小写横杠分词。

## 步骤 3：抓精确坐标

从控件树导出带坐标的清单（Name / 类型 / 位置尺寸），存成 JSON 或表格。这是还原工具栏、面板布局的依据。

- 注意 DPI 缩放：不同缩放下坐标会变，记录时注明当前缩放比例。
- 控件树坐标是屏幕绝对坐标；重绘时换算成相对窗口的布局。

## 步骤 4：触发并抓取动态界面

桌面的右键菜单、下拉、弹窗也需要主动触发才能抓到。

- 优先用控件树找控件并调用（`button.click_input()` / `.invoke()`）。
- 控件读不到时用坐标点击（`pyautogui.click(x, y)`）作兜底。
- **每次操作前重新查找控件**（不要缓存引用）：界面重绘后旧句柄会失效，这是桌面自动化最常见的坑。
- 判断界面是否已更新：对比操作前后的窗口截图像素哈希，哈希不变说明界面还没响应，继续等，而不是固定 sleep。

安全约束：只做"打开"类操作，不点确认删除、提交等破坏性按钮。

## 步骤 5：重绘成 HTML

- 用 div/CSS 搭布局，图标用内联 SVG。
- 菜单、工具栏、状态栏、对话框按控件树坐标还原。
- 绘图区等自绘内容用截图裁切或 SVG 近似（这部分无法从控件树拿到结构）。
- 成品是可在浏览器打开的 HTML，交互用事件模拟。

## 步骤 6：验证与交付

- 逐页跟真机截图对照，修正尺寸与文案。
- 交付：HTML 成品 + 控件树清单 + 截图存档 + 使用说明。
- 说明哪些区域是截图近似（如绘图区）、哪些交互是模拟。

## 权限问题（重要）

桌面自动化常常遇到权限边界问题：

- 高权限进程无法驱动低权限窗口（或反之），表现为连不上、找不到窗口、操作无响应。
- 排查时先比对双方的完整性级别（Integrity Level），别先怀疑版本或注册表。
- 需要时用同权限的进程发起自动化，或用 explorer 令牌启动中等权限子进程。

## 已知局限（写进交付说明）

自绘区域（如绘图画布）无法从控件树拿结构，只能视觉近似；真实鼠标手势、硬件交互、多窗口联动只做界面模拟；DPI 缩放变化可能导致布局偏差。
