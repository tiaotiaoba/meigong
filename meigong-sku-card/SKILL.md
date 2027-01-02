---
name: meigong-sku-card
description: 工业品与多规格电商 SKU 信息卡设计专项。突出相邻 SKU 真实差异、完整型号与原厂订货号（P/N）、同系列毫米比例尺体型差异核验、无框瑞士工程对齐排版与零借图/防换字检测。不负责全套详情页（交 meigong-detail-page）或纯白底无字母图（交 meigong-product-retouch）。
license: MIT
compatibility: Requires `meigong` core skill (auto-installed by scripts/install.py) for `dedup` and `release` checks, Python 3.10+, and Pillow>=10.0.0.
metadata:
  author: tiaotiaoba
  version: "6.2.0"
  suite: meigong
  category: sku-card
---

# SKU 信息卡专项 V6.1.0

> 本专项依赖 `meigong` 核心工具包（`scripts/install.py` 安装时默认自动连带安装）；共用参考见 `<skills_dir>/meigong/references/art-direction.md`、`prompt-architecture.md`、`qa-and-redteam.md`。
> **命令行约定**：已执行 `pip install -e .` 时直接用 `meigong-qa`，否则运行 `python3 <skills_dir>/meigong/scripts/meigong_cli.py`。

## 一、执行流程（先锁差异与比例尺，再排卡片）

```text
Progress Checklist:
- [ ] Step 1 建「素材 ID → 完整型号 / P/N → 逐字差异字段 → 实测 mm 尺寸」对照表（严禁借图或推算）
- [ ] Step 2 约定同系列毫米比例尺（或声明各卡独立缩放 + 补同比例端面对比），禁长款画短
- [ ] Step 3 逐款带各自干净实拍走 Precision 引擎 2K 出图（严禁拿上一款成品只改型号文字）
- [ ] Step 4 跑 dedup --crop-center 0.65 查主体防重 + 两段式 release check 核对参数/SI单位/scale_group 比例尺
- [ ] Step 5 导出独立单张 1440×1440（留 2K 原稿）+ 交互式 HTML 验收看板
```

1. **先锁定相邻 SKU 的真正差异**：
   - 阀门类差在后缀、通径、管型与线圈防混；接头类差在公母、牙型与口径；工具/套装差在配置件数与自备件。
   - **第一视觉层级必给完整型号与原厂订货号（P/N）**，只留选型与防错必需字段，删去重复营销口号。
   - 常用对齐层级（同系列保持统一位置与口径）：`完整型号 / P/N` → `产品定位` → `关键差异参数（通径/Kv/冷量/口径/电压/净毛重）` → `接口/管型/到手与自备清单`。
2. **数据与体型硬纪律**：
   - **无框瑞士工程排版**：禁 1px 网页描边框、荧光胶囊与后台 Excel 表格感；字段名与数值分层清晰、小数点与 SI 单位大小写统一（`mPa ≠ MPa`，`mA ≠ MA`）。
   - **零借图、零推导**：相近尺寸严禁跨款借图或从相邻型号推算补数；缺失值留 `—` 或 `待确认`；差值（如“比常规短 X mm”）必须用两款依据值重算；资料冲突只阻断相关字段并标待核。
   - **体型差异一眼可见**：同系列优先同一毫米比例尺、同角度与基准线；长款按依据画长，短款只标真短款。细小规格同比例过小时，另补同比例接口端面局部对比。各卡独立放大时，**绝不得写“真实比例”**，并在 `release.json` 的 `scale_note`（≥6 字符）中说明。
   - **工程图优先原厂矢量原图**；重绘工程图只标“尺寸示意”，严禁写“官方 CAD”，并逐条核对尺寸线两端基准。

## 二、专属校验与交付规格

- **默认规格**：`1:1` 交付 **`1440×1440`**（另留 2K 原稿）；多规格 SKU 必须导出独立单张，不以合集拼图冒充交付。
- **必跑校验命令**（两段式 `release` 流程）：
  ```bash
  # 同模板 SKU 卡容易版式相似，用 --crop-center 0.65 只比对中间产品主体区，精准揪出“一图换字”
  python3 <skills_dir>/meigong/scripts/meigong_cli.py dedup sku_cards/ --threshold 0.85 --crop-center 0.65
  python3 <skills_dir>/meigong/scripts/meigong_cli.py release init --out work/sku/release.json sku_cards/
  python3 <skills_dir>/meigong/scripts/meigong_cli.py release prep work/sku/release.json
  # 填入 params / ratio([x0,y0,x1,y1]) / scale_group 并保存 Goldfish 盲审原文文件后：
  python3 <skills_dir>/meigong/scripts/meigong_cli.py release prep work/sku/release.json
  python3 <skills_dir>/meigong/scripts/meigong_cli.py release check work/sku/release.json
  python3 <skills_dir>/meigong/scripts/meigong_cli.py release report work/sku/release.json
  ```
- **独立双轨盲审**（调用 `meigong-redteam-reviewer`）：重点核验 **闸门 B**（逐字/小数点/P/N/SI 单位/实物刻字/套装实物件数防重复）+ **同套横向显脏扫描**（拿复杂 SKU 卡对照同套最洁净单品图，经 UV 亮度×1.55 + 对比度×1.35 确认不更灰不更油）。

## 三、高频避坑（Gotchas）

- **换型号不换体型**：AI 极易把加长阀体、大口径接头画成和短款一模一样的粗短比例，必须量四元像素坐标写入 `release.json` 跑 `scale_group` 比例尺与极差校验。
- **拿上一张成品图改字批量出下款**：会继承旧款的端口、螺纹甚至微弱灰斑，必须每款独立从本款干净原片出发。
- **复杂 SKU 卡比单品图显脏**：元件越多背景越容易串灰或出现黑塑料油光，交付前必跑 UV（亮度×1.55 + 对比度×1.35）并与最干净单品图并排核验。
