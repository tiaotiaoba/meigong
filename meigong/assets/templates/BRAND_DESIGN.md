---
version: "1.0"
name: "Industrial Precision Brand"
platform_primary: "taobao_tmall"
surface_mode: "industrial_catalog"
colors:
  canvas: "#F7F5F2"
  surface: "#FFFFFF"
  ink_primary: "#181A1F"
  ink_secondary: "#4F5661"
  accent: "#B8422E"
  on_accent: "#FFFFFF"
  rule: "#D5DAE1"
typography:
  display:
    fontFamily: "Source Han Sans CN"
    weight: "700"
    tracking: "-0.02em"
  body:
    fontFamily: "Source Han Sans CN"
    weight: "400"
    minPx: 24
  spec_mono:
    fontFamily: "JetBrains Mono"
    weight: "600"
    tabularNums: true
layout:
  max_info_chunks: 4
  quiet_area_min_ratio: 0.25
  card_radius: "4px"
components:
  headline_on_canvas:
    textColor: "{colors.ink_primary}"
    backgroundColor: "{colors.canvas}"
  secondary_on_canvas:
    textColor: "{colors.ink_secondary}"
    backgroundColor: "{colors.canvas}"
  badge_primary:
    textColor: "{colors.on_accent}"
    backgroundColor: "{colors.accent}"
  spec_table_cell:
    textColor: "{colors.ink_primary}"
    backgroundColor: "{colors.surface}"
---

# 品牌视觉宪章（BRAND_DESIGN.md）

> 本文件是跨主图、详情页、SKU 卡、技术视觉与视频包装的**唯一视觉语言契约（Single Source of Truth）**。
> 产品结构、型号后缀、SI 单位与实测参数属于**商品事实真相**，必须单独锁定在 `fact-sheet.md`，严禁在本文件中跨型号借用结构或杜撰参数。

## 1. 视觉气质与品牌定位

- **品牌 / 系列名称**：Industrial Precision Brand（按实际品牌替换）
- **核心气质**：冷静克制的工业工程画册风——以真实材质、清晰结构证据与高对比留白建立专业信任，拒绝廉价促销红黄拼贴、渐变发光字与无意义装饰边框。
- **适用图位与模式**：`industrial_catalog`（工业选型与实证主导；主图/详情首屏可按需求切换 `persuasive_hero`，白底母图遵循纯白棚拍硬规）。
- **延续与替换边界**：日常微调保留本宪章已锁定色板、字体与标尺规范；仅在用户明确要求整套换风格重设计时，方可通过 `meigong-qa design diff` 评审并替换本文件。

## 2. 色板与功能角色

所有颜色必须同时写明「**自然语言色名 + 精确 HEX + 唯一功能角色**」，单图/单屏严控为「中性底 + 深墨字 + 最多 1 个主强调色」：

- **暖灰石膏底 Warm Limestone (`#F7F5F2`)** — 详情页与 SKU 卡默认底色，比死白更衬金属拉丝与暗部轮廓（白底母图仍严格使用 `#FFFFFF`）。
- **纯白信息面 Pure Surface (`#FFFFFF`)** — 规格表、实测参数块与纯白棚拍母图底面。
- **深墨黑 Deep Ink (`#181A1F`)** — 主标题、完整型号后缀与核心实测数值。
- **工业石板灰 Muted Steel (`#4F5661`)** — 副标题、图注、单位说明与次级参数，兼顾 WCAG AA 可读对比度。
- **工业砖红 / 铜锈强调色 Industrial Rust (`#B8422E`)** — 唯一主强调色，仅用于关键接口标注点、核心避坑提示或单一主卖点角标，严禁大面积铺底。
- **强调色反白 On-Accent White (`#FFFFFF`)** — 强调色徽标或极简标签上的反白文字。
- **工程细线 Hairline Rule (`#D5DAE1`)** — 1px 规格表分隔线与标注引线辅助框，不用重阴影嵌套卡片。

## 3. 字体层级与 SI 单位规范

- **主标题（Display）**：`Source Han Sans CN` Bold（700），字距略收（`-0.02em`），与正文保持明显字号梯度，确保手机端 `160/240px` 缩图一眼可辨。
- **正文与卖点（Body）**：`Source Han Sans CN` Regular（400），1440px 画布下最小字号不低于 `24px`，禁止小字挤满边角。
- **型号与参数等宽数字（Spec Mono）**：`JetBrains Mono` SemiBold（600），启用等宽对齐数字（Tabular Numerals），专用于完整型号、P/N 订货号、尺寸公差与压力参数。
- **SI 单位大小写死锁**：严格区分 `mPa` 与 `MPa`、`kW` 与 `kw`、`mm` 与 `MM`、`℃` 与 `°C`；所有型号连字符与后缀逐字核对 `fact-sheet.md`。

## 4. 材质、光影与表面纪律

- **金属与工业件**：保留真实微哑光拉丝、倒角高光与焊口机理，严禁过度降噪磨皮产生塑料油光。
- **接地与阴影**：同组静物共享同一主光源与台面地平线，保留贴底自然接触影，绝不出现悬空白边或脏灰云团。
- **原生铭牌保护**：任何“纯净画面/无叠加字”指令都必须同时保留产品本体原生激光刻字与铭牌。

## 5. 版式、信息层级与认知预算

- **认知负荷上限**：单张主图或单屏详情的独立信息块严格控制在 **`<= 4` 项**（Cowan 工作记忆法则），超出项通过分屏或表格归组化解。
- **安静区排字**：文字仅排入纹理最少的安静区（占比 `>= 25%`），绝不压盖接口、螺纹、铭牌或核心结构轮廓。
- **安全区与无框分组**：主图与竖版封面严格避开 `visual_matrix.json` 平台角标遮挡区；优先用留白与 1px 细线分组，严禁 `>= 3` 层嵌套卡片。

## 6. Do's and Don'ts（品牌红线）

- **Do**：每套多图开工前先运行 `meigong-qa design lint BRAND_DESIGN.md` 与 `meigong-qa design prompt-block BRAND_DESIGN.md`，将同一视觉契约注入提示词。
- **Do**：所有型号差异、接口规格、到手/自备边界用真实实拍局部 + 精确标注证明，让买家自己拿主意。
- **Don't**：严禁擅自引入霓虹紫发光、黑底彩虹渐变字、标题上方无意义小药丸标签或全图压暗黑纱。
- **Don't**：严禁在本文件或成图中编造未经实测的百分比、寿命数值或跨型号借用结构图。
