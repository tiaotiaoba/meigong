---
name: meigong
description: 工业品与电商商品视觉总控与全链路验收。统筹白底精修、搜索主图、详情页、SKU信息卡、实拍替换、技术视觉与跨平台规范导出，按实物证据执行双角色引擎分工、提示词合规预检、双轨红队终审与哈希绑定放行看板。适用于多图位联动、选版复盘与整套交付；纯插画和单做视频分别交外部工具或 meigong-video。
license: MIT
compatibility: Works with Claude Code, OpenAI Codex, Antigravity, Cursor, Windsurf, Gemini CLI, and OpenClaw. Local QA scripts require Python 3.10+ and Pillow>=10.0.0 (no NumPy required for static image checks).
metadata:
  author: tiaotiaoba
  version: "6.1.0"
  suite: meigong
  category: orchestration
---

# 美工总控 V6.1.0（Industrial & E-Commerce Visual Orchestrator）

> **统一 CLI 调用约定**（从业务工作目录运行，`<skills_dir>` 在本仓库为 `.`，Antigravity 为 `.agents/skills`，Claude Code 为 `~/.claude/skills`；若已 `pip install -e .` 可直接用 `meigong-qa`）：
> `python3 <skills_dir>/meigong/scripts/meigong_cli.py <recommend|contact|lint-prompt|check|macro|safe-zone|dedup|blind|release|dashboard|export>`
> **术语展开**：`5S+R` = Subject / Style / Shot / Setting / Scene Lighting + **Restrictions（硬性保留与禁改约束）**；`三防` = 视觉三防（防塑料油光、防背景灰斑云团、防暗部与刻字发糊，非工业防水防尘防震）。

## 一、核心原则：事实锁死 × 审美解放 × 三层分离

开工前先用一句话定下本套图要回答的购买决策问题（复盘只读已有材料，不自动开新图）：

> **买家手头有什么 → 想解决什么现场问题 → 哪一个误判会买错/退货 → 画面哪一处可见实物证据让他自己拿主意？**

**三层严格分离（绝不可互相抵销）**：
1. **真实性与结构文字**（一票否决 — 结构/型号/SI 单位/件数/比例错即 FAIL）
2. **审美张力与设计高级感**（放手大胆 — 拒绝机械网格与 PPT 卡片感）
3. **线上实测点击 / 转化**（无同口径流量数据绝不推断转化提升）

## 二、标准执行流程（Plan → Validate → Execute → Gate）

```text
Progress Checklist:
- [ ] Step 1 锁事实与范围：体检素材 (contact) → 查决策矩阵 (recommend) → 填 Fact Sheet；缺关键视角立即停在索料
- [ ] Step 2 写提示词并预检：先写 Product Identity Lock + 5S+R → 跑 lint-prompt 拦截占位符/平台UI泄露/广告法极限词
- [ ] Step 3 双角色引擎制作：Explorer 探索方向 → 仅带干净实拍交 Precision 引擎做 2K 精化（同底最多 2 跳）
- [ ] Step 4 双轨盲审与放行：check + macro + safe-zone + dedup + blind → 两段式 release (init/prep/填表与盲审/prep/check/report)
- [ ] Step 5 多平台诚实交付：export 防拉伸派生目标平台包（SHA-256 清单）→ 按模板输出诚实交付说明
```

1. **锁事实与素材体检**：
   - 先读 [用户偏好](references/preferences.md) 与 [品牌实战库](references/brand-playbook.md)。
   - 运行 `meigong-qa contact work/contact.png <素材目录>` 生成带清晰度/分辨率告警的总览图；运行 `meigong-qa recommend --category <品类> --material <材质> --platform <平台>` 提取品类避坑与布光方案。
   - 按 [事实锁定表模板](assets/templates/fact-sheet.md) 绑定「SKU 完整后缀 → 对应原件 → 核准参数与页码 → 允许逐字文案 → 到手/自备清单」。
   - **停工红线**：多面工业品实拍 `<3` 视角、关键端口/铭牌被遮挡或模糊，**立即停在索料**，按 [最小补拍清单](assets/templates/reshoot-checklist.md) 一次列全最少补拍项，严禁脑补。
2. **发图前提示词预检**：
   - 遵循 [提示词架构与合规规范](references/prompt-architecture.md)，首段写死 **Product Identity Lock**，正向描述材质与布光。
   - 发图前运行 `meigong-qa lint-prompt --text "..." --mode <generate|edit|white-bg> --protected <品牌/型号>`，确保 0 占位符、0 平台/UI 泄露词、0 广告法极限词。
3. **双角色引擎分工**：
   - 详细适配见 [双角色引擎路由](references/engine-routing.md)。
   - 方向开放的新主图/详情首屏：用 **Explorer 引擎**探索 2–3 个本质不同方向；胜出后**只带干净实拍原片**交 **Precision 引擎**做原生 2K 精化（概念稿不进参考列表防继承畸变；精化版缩图退步则交已合格原稿）。
   - 白底母图、定调精化与批量 SKU：直接带对应干净实拍走 **Precision 引擎** 2K 直出。有实拍必走图生图；同底局改最多 **2 跳**，同类问题连败 2 次止损换思路，严禁静默转本地拼图冒充模型直出。
   - 未经当轮明确许可，禁止付费升级、静默换模或跨机共享/对外发布。
4. **双轨盲审与哈希放行**：
   - 细则见 [双轨终审与诚实交付](references/qa-and-redteam.md)。
   - **没有放行记录，不得写“通过”或“0 硬伤”**。使用两段式流程 `release init → prep（生成 UV 与 SHA-256）→ 填写 params/四元像素坐标并保存盲审报告 → prep（生成量线图）→ check → report` 输出交互式 HTML 看板。
   - 终审与返修复审**必须启用只读零上下文 Goldfish 盲审代理**（仓库内置定义：`agents/meigong-redteam-reviewer.md` 与 Claude 适配器 `.claude-plugin/agents/meigong-redteam-reviewer.md`；保持 `model: inherit`，严禁复用制作会话），过 **闸门 A（UV 亮度×1.55 + 对比度×1.35 洁净去油清晰）× 闸门 B（400% 微距结构 + 逐字文案与 SI 单位 + 套装件数 + 160/240px 缩图双问）**。
5. **多平台规范导出与诚实交付**：
   - 目标规格见 [多平台硬规格与安全区](references/platform-specs.md)，用 `export` 防拉伸派生各平台上传包并留存 `delivery_manifest.json`（保留无损母图原件）。
   - 原件只读、过程与成品分目录、保留旧版。按 [诚实交付模板](assets/templates/delivery-note.md) 汇报，严禁“100%还原”“零差异”等夸大词。

## 三、高频避坑（Gotchas）

- **绝不把概念探索稿放进 2K 精化参考图**：否则畸变接口会被精化引擎忠实继承。
- **长款画成短款**：模型天然爱把细长工业件画粗短，必须实测成图四元像素坐标 `[x0,y0,x1,y1]` 并跑 `release check`。
- **一图换字与双型号误读**：多 SKU 必跑 `dedup`（SKU 卡加 `--crop-center 0.65`）；双型号同框必标“单台可选”，演示用电钻等另购件必标“自备”。
- **“无叠加字”误删产品原标**：要求纯白无字时，提示词必须同步声明保留产品本体原生印刷/激光刻字。
- **2K 大图通过 ≠ 缩版通过**：导出淘宝 PC `1500px` 或手机 `160/240px` 缩图后，必复查引线指向、连字符与 SI 单位大小写（`mPa ≠ MPa`）。

## 四、按需加载导航

| 专项子技能 | 职责边界 |
| :--- | :--- |
| `meigong-product-retouch` | 广告级 2K 棚拍纯白底母图精修与白底纯度检验 |
| `meigong-main-image` | 手机搜索首图、轮播卖点、安全区核对与 160/240px 盲排 |
| `meigong-detail-page` | 按误购风险排屏、明暗节奏、原厂 PDF 矢量直出与 PC 1500px 交付 |
| `meigong-sku-card` | 相邻 SKU 差异识别、同比例尺体型核验与无框瑞士工程排版 |
| `meigong-photo-replacement` | 实拍主体替换、定点局改、2 跳封顶与无损像素锁校验 |
| `meigong-technical-visual` | 原理/尺寸/接线/工艺示意（严格区分实拍与示意） |
| `meigong-video` | 电商主图视频、实拍演示、分镜、时间线与可复剪包交付 |

**核心参考（按需读取）**：
- 创意构图与明暗美学：[大胆审美与高级设计](references/art-direction.md)
- 平台画幅、安全区与导出预设：[多平台硬规格与安全区](references/platform-specs.md)
- 身份锁、5S+R 与禁词净化：[提示词架构与合规规范](references/prompt-architecture.md)
- 双引擎路由与费用门禁：[双角色引擎路由](references/engine-routing.md)
- 双轨终审、放行门禁与复盘：[双轨终审与诚实交付](references/qa-and-redteam.md)
- 模板与偏好：[品牌实战库](references/brand-playbook.md) · [用户偏好](references/preferences.md)
