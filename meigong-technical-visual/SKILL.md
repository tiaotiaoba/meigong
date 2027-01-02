---
name: meigong-technical-visual
description: 工业品技术视觉、结构剖视、尺寸工程图、流量曲线、接线图与真实应用场景图专项。坚持技术准确性高于视觉效果，优先直出原厂矢量 PDF，严格隔离实拍与原理示意，支持透明无字主体 + 外侧 HTML/SVG 细引线的减法示意流。不负责纯营销首图（交 meigong-main-image）或纯白底精修（交 meigong-product-retouch）。
license: MIT
compatibility: Requires `meigong` core skill (auto-installed by scripts/install.py) for `check` and `macro`, Python 3.10+, and Pillow>=10.0.0. Optional external tools for PDF vector rasterization (e.g. pypdfium2 / pdftoppm) or HTML/SVG 2x screenshots (e.g. Playwright / Chromium).
metadata:
  author: tiaotiaoba
  version: "6.1.0"
  suite: meigong
  category: technical-visual
---

# 技术视觉与应用场景专项 V6.1.0

> 本专项依赖 `meigong` 核心工具包（`scripts/install.py` 安装时默认自动连带安装）；共用参考见 `<skills_dir>/meigong/references/brand-playbook.md`、`engine-routing.md`、`qa-and-redteam.md`。
> **命令行约定**：已执行 `pip install -e .` 时直接用 `meigong-qa`，否则运行 `python3 <skills_dir>/meigong/scripts/meigong_cli.py`。

## 一、铁律：技术准确性绝对高于视觉效果

```text
Progress Checklist:
- [ ] Step 1 锁单一权威依据（官方样本 PDF / 手册 / 铭牌实拍 / 用户实测）；缺资料留空索料，禁猜填数值
- [ ] Step 2 优先直出原厂 PDF 矢量页（参数总表/流量曲线/外形尺寸图）；重绘必标“尺寸示意”
- [ ] Step 3 明确标注“结构示意/官方手册原理示意”，严禁冒充实拍或虚假客户案例
- [ ] Step 4 沿每条引线双向核对（文字→箭尖、遮字→落点）+ 400% 微距与缩版小字独立盲审
```

1. **单一证据来源**：仅采信官方样本 PDF、技术手册、铭牌实拍或用户实测；缺资料先列缺失项留空，**严禁靠生图猜填压力、温度、流量、尺寸、电压、冷媒或焊材兼容性**。
2. **原厂矢量优先直出**：有清晰官方 PDF 时，优先经外部渲染工具（如 `pypdfium2` / `pdftoppm`）矢量直出参数总表、流量曲线与外形尺寸图，确保零畸变零错字。重绘工程图只标“尺寸示意”，严禁写“官方 CAD”，并逐条核对尺寸线两端基准点。
3. **实拍与示意严格隔离**：剖面图、爆炸图、流向图与工作逻辑图**必须明标“结构示意”或“官方手册原理示意”**；应用案例优先真实安装实拍，不把概念生成图包装成真实客户案例。

## 二、一线制冷与工业品技术红线

- **一图一技术因果**：方向箭头、`ON/OFF` 开关、流体流向与控制逻辑必须与官方资料完全自洽；看不到的内部绝不脑补。
- **典型工艺核对**：
  - 常规抽真空：泵 `1/4" SAE` 口 → 黄色软管 → 压力表/双表歧管阀组 → 外机检修阀（禁单管直连外机）。
  - 测量类接头：按厂家资料确认连接顺序与阀位，不照相似件推断。
  - 电子膨胀阀焊接与风机接线：拆线圈湿布降温 `≤120°C`、微压充氮保护、垂直向上 `≤±15°`；`220V / 380V` 接线按官方铭牌/手册核对。
- **材料与焊材**：分别识别母材、填充材料与连接方式，不因外观相似宣称兼容。

## 三、无原厂矢量 PDF 时的减法示意工作流

> 本节的 HTML/SVG 制图属于本地确定性排版（需要浏览器/无头截图工具如 Playwright/Chromium 渲染 2x PNG）。先向用户索要厂家矢量图；**仅当用户明确要求可编辑排版，或当轮同意用示意图补缺时启用，绝不静默转入**。

- **参数表与曲线禁生图**：参数矩阵/选型表保持原生 Markdown 或 HTML；定量图表、时间轴与控制流程优先用独立 HTML + 内联 SVG 渲染 2x 截图（`tabular-nums` 等宽数字，零外部依赖）。
- **透明无字 Cutout + 外侧细引线**：缺矢量 PDF 需做剖视/拆解/接线示意时，用 Precision 引擎生成**无叠加文字的透明底主体**（带原生刻字保护），贴在纯白 `#FFFFFF` 无框平面（免卡片框、阴影、胶囊装饰），再在空白外边距用 HTML/SVG 画细引线与无框文字标签——**严禁把密集标注直接压绘在不透明位图上**；仍须明标“结构示意”。
- **双向草稿锚定**：复杂结构布局可先用 `1K` 生图草稿作参考再以 HTML/SVG 精准重建（`image → code`），或先画核准文字与比例的 HTML/SVG 线稿再交 Precision 引擎精修材质（`code → image`）。

## 四、交付前技术验收

- 逐项核对引线起止（文字→箭尖 + 遮字→落点）、尺寸基准、原始单位与 SI 词头大小写、流向箭头与图例一致性；确保 `1500px` PC 端与手机端缩看清晰。
- 调用只读 Goldfish 盲审代理（`meigong-redteam-reviewer`）对照官方原件逐字逐线复核；无依据项保持待核，不以审美分放行。

## 五、高频避坑（Gotchas）

- **引线落点张冠李戴**：螺纹引线指向防尘帽、按钮标注落在机壳上——遮住文字从箭尖反认部件能有效拦截绝大多数落点错位硬伤。
- **工作压力、试验压力与极限耐压混写**：双单位换算必须按可靠换算因子复算，且换算正确也不能反推厂家额定值。
- **把密集参数表直接丢给生图模型**：极易出现错行、漏负号、小数点偏移；优先直出官方 PDF 或经同意走 HTML/SVG。
