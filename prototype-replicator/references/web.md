# Web 端界面复刻

适用于网页后台、SaaS 控制台、管理系统的 1:1 高保真原型。实物参考：某企业后台 Web 原型（12 个页面，单文件）。

## 核心方法

**抓真实 DOM + 内联样式 + 注入交互脚本**，不用截图拼图。浏览器打开 `document.documentElement.outerHTML` 拿到的是带完整结构的 HTML，`document.styleSheets` 能拿到全部 CSS 规则，两者组合即高保真静态骨架。

## 前置准备

1. 确认目标 URL、需要抓的页面清单。
2. 确认登录方式。优先免密入口；如需登录态，抓一次后存成 Playwright 的 `storage_state` JSON 文件复用。
3. 确认浏览器自动化环境：本机 Python 需装 `playwright`（若未装，可用 browser_agent 的 HTTP RPC 替代，见"验证"一节）。

## 步骤 1：摸清页面结构（必做，别跳过）

打开目标页，重点确认：

- **是否 iframe 套壳**：地址栏 `/service/project/recent` 只是外壳（通常一层顶栏），真实内容在 `/project/recent`。判断方法：看 DOM 里有没有 `<iframe id="...">`，其 `src` 指向哪。抓取时必须直接访问内层地址，否则拿到空壳。
- **语言/主题依赖**：界面语言跟随账号设置。如需特定语言，先在线上切换（注意：这会改用户真实账号偏好，必须先征得同意）。
- **动态浮层清单**：右键菜单、弹窗、详情面板、抽屉这些默认是隐藏的，需要主动触发才能抓到。

## 步骤 2：抓静态骨架

用 `scripts/crawl_web.py`（模板），核心逻辑：

```python
page.goto(url, wait_until="domcontentloaded")
page.wait_for_timeout(2500)            # 等 Vue/React 渲染完
# 收集所有样式表的 cssText，相对 url() 改写为绝对地址
data = page.evaluate(COLLECT_JS)
# 移除原站 <script>，避免原型里重跑业务逻辑
page.evaluate(CLEAN_JS)
html = page.evaluate("() => document.documentElement.outerHTML")
```

要点：
- 直接访问内层 URL（步骤 1 确认过的）。
- 收集 CSS 时把 `url(...)` 里的相对路径改成绝对地址，否则图片/字体丢。
- 移除原站所有 `<script>`，但保留 DOM 上的 `data-v-xxx` scoped 样式标记。
- `<base href="/xxx/">` 必须改成 `./`，否则本地打开会解析到 `file:///C:/xxx` 报错。

多个页面模块（如文件中心 / 项目内页签 / 资源中心）各写一个抓取脚本，产出统一的 `pages/` 目录。

## 步骤 3：探测动态交互

静态抓取只拿到页面初始状态。**弹窗、右键菜单、下拉、抽屉都是隐藏的，必须主动触发才出现**。用 `scripts/probe_web.py`，有两种模式。

### 模式选择

| 模式 | 适用 | 配置 |
|---|---|---|
| `manual` | 已知要抓哪些交互，目标明确 | 写死动作清单 |
| `auto` | 深层按钮多、怕漏，想全面枚举 | 配置页面路径，自动发现+diff |

### manual 模式（预设动作）

```python
ACTIONS = [
    ("myDocument", "ctxmenu_row", [(JS_RIGHT_CLICK_ROW, 3)]),
    ("myDocument", "ctx_share",   [(JS_RIGHT_CLICK_ROW, 3), (JS_CLICK_MENU, "分享")]),
    ("myDocument", "newfolder",   [(JS_CLICK_BTN, "新建文件夹")]),
]
```

每个动作：打开页面 → 依次触发 → 抓浮层 `outerHTML` → 存模板 + 截图。

### auto 模式（自动枚举，挖深层）

当担心"内部按钮/弹窗抓不到"时用这个。四步：

1. **自动发现**：扫描 `button / [role=menuitem] / [role=tab] / [class*=dropdown] / 表格行 / 勾选框` 等所有可交互元素，逐个打临时标记，列成清单。
2. **逐个触发**：对每个元素分别试 `click` / `contextmenu` / `hover`。每轮结束 reload 回干净状态，避免状态污染。
3. **DOM diff**：触发前后各抓一次页面指纹（body 长度 + 节点数 + 浮层数）。指纹变了说明冒出了新层，才保存。
4. **递归深入**：抓到的浮层里如果还有按钮，继续触发一层（`depth` 配置），直到没有新节点。

配置示例：

```json
{
  "mode": "auto",
  "auto": {
    "paths": ["/project/myDocument", "/project/projectList"],
    "max_items": 60,
    "modes": ["click", "contextmenu", "hover"],
    "depth": 1,
    "wait_ms": 450
  }
}
```

### 安全约束（两种模式都必须遵守）

- 绝不点确定/删除/提交等破坏性按钮。脚本内置危险词表（删除/移除/清空/重置/提交/确定/保存/发布等），命中的元素只做 hover 和右键，不做 click。
- 每轮 reload 回干净状态，防止连续点击触发不可逆操作。
- 只抓浮层，不修改线上数据。

### 抓取通用要点

- 过滤掉 `display:none`、`visibility:hidden`、尺寸过小的元素。
- 去重：被其它浮层包含的子节点丢掉。
- 浮层选择器列表要配全（dialog / drawer / popper / popover 等各框架类名不同）。

### 覆盖度自检

自动枚举也不能保证 100%。做完拿真产品逐页对照，列一张"已覆盖 / 未覆盖"表，未覆盖的写清原因：没发现、触发不了、还是决定不做。这张表比盲目追求全量更有价值。

抓不到的兜底：做不出来的深层状态在原型里做成"页面索引"里可单独点开的状态页；触发条件太特殊的用截图裁切加热区模拟；深层页面太多就只做核心路径，其余明确标注未覆盖。

## 步骤 4：注入交互层

按职责拆成几个脚本，逐个注入（出错好定位）：

| 脚本 | 职责 |
|---|---|
| `build_proto.py` | 右键菜单、弹窗、详情面板等模板注入 |
| `build_ui.py` | 批量勾选栏、排序、分页、搜索过滤 |
| `build_flow.py` | 上传、删除、移动、复制、新建文件夹等业务流 |
| `build_shell.py` | 外壳顶栏的模块切换、菜单、通知等 |

关键技术点：

- **事件委托**：所有交互监听绑在 `document` 上，通过 `closest()` 判断目标。原站框架重渲染会冲掉逐元素绑定。
- **MutationObserver debounce**：同步改 DOM 会自循环卡死，必须 debounce + 只在值真变化时写 `innerHTML`。
- **模板以 JSON 字符串内联**，注意模板内容若含 `</script>` 会截断脚本。
- **批量栏选择器要通用**：不要写死某页面的专属 class（曾因写死 `.flex-between.fixed-height` 导致只有"我的文件"页能用，其他页用的是 `.operate`）。
- **勾选框不派发 change**：原站自己 toggle class，同步逻辑要委托 click + `setTimeout(0)` 读最终状态。
- **排序**：写 `th.ascending/descending`（Element Plus 的激活态类），大小列按 B/KB/MB 换算，文字用 `localeCompare('zh-Hans-CN')`。
- **隐藏列**：`table-layout:fixed` 下不能用 `display:none`（会打乱列序、Operation 列宽变 0），用零宽 + `visibility:hidden`。

## 步骤 5：本地化适配

- 表格列宽百分比化，窄屏隐藏次要时间列（按页面角色分别处理，不同页面列数不同）。
- `hideTimeCols` 要幂等：先 reset 再按需隐藏，原始百分比存到 `col.__pct`，否则宽窄切换后恢复不回来。
- 判断列名用 `textContent`，不要用 `innerText`（后者对未渲染元素返回空，会导致隐藏逻辑静默失效）。

## 步骤 6：验证

- 优先用 Playwright 写回归脚本遍历全部页面，检查公共组件在每页都能用。
- 本机没装 playwright 时，可用 browser_agent 的 HTTP RPC 驱动浏览器跑回归。
- 无头模式截图不推进 CSS transition，会拍到过渡起始帧；验证布局时需逐帧清掉 `transition` 再截图，或到真实浏览器里看。

## 脱敏

按 SKILL.md 通用原则执行。脱敏后全局搜索验证。注意 README 里要写明哪些数据脱敏了、哪些没脱敏（如文件名、项目名）。

## 已知局限（写进交付说明）

典型：文件树不展开下一层、分页只切高亮不翻数据、下载/删除不连后端、DWG 编辑器不在范围内、弹窗里的下拉选择不展开。明确写成"没做的部分"清单。
