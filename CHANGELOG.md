# Changelog

## V6.1.0 — 实战减负、交互选版、增量返修与安全修复（2027-01-01）

基于工业品电商一线生产实测反馈，围绕 **「减负 · 易用 · 高效 · 零误杀」** 完成 6 项关键升级与 Bug 修复：

### 新增能力
- **双档审核分流 & 0.5 秒极速对比板（`meigong_cli.py board` / `quick_board.py`）**：定调探索与单张返修不再填全套重表单，0.5 秒一键生成「大图 + 240px 手机搜索」横排对比板（兼容 1:1 与 3:4），过审定稿上架前再跑 1 次完整 `release` 放行。
- **增量返修模式（`release_check.py revise`）**：基于历史清单生成新版放行清单（绝不覆盖历史文件），未改且哈希一致的成图自动复用已有 UV/量线证据与独审原文，仅重审变更图与 `--force-review` 关联图。
- **HTML 看板升级为可交互选版工作台（`qa_dashboard.py`）**：支持每张图点选「通过 / 需修改 / 否决」、高频缺陷标签、批注本地持久化（`localStorage`）、一键复制反馈摘要与导出 `decisions.json`。
- **单装子技能依赖打包（`scripts/install.py --standalone-bundle`）**：兑现文档承诺，单装静态专项子技能且未装 `meigong` 时自动附带必需的零依赖确定性 QA 脚本。
- **方法论升级**：沉淀一线实战提炼的「6 种主导动作 + 参数视觉化转化 + 四道硬闸门（洁净 / 真实 / 事实与文图一致 / 整套统一与反拼贴）」至 `art-direction.md` 与 `qa-and-redteam.md`。

### 安全与缺陷修复
- **修复 `prompt_lint.py` 工业术语误杀与语种污染**：放行「绝对压力 / 绝压 / 绝对真空 / 绝对温标 / 第一级」等常见工业技术词；将宽泛 `"1688"` 收窄为 `"1688平台/店铺/详情"` 避免型号/价格误报；`--fix` 按提示词语言自动追加中文或英文原生刻字保护句。
- **修复 `qa_dashboard.py` `--no-embed` 属性转义**：对图片路径统一执行 `html.escape(..., quote=True)`，消除文件名含引号时的破图或本地 HTML 属性注入风险。
- **修复 `release_check.py` 相对路径校验 Bug**：`check_manifest` 校验 `uv` / `measure` 证据路径时统一经 `_resolve(base, ...)` 解析，修复目录迁移或相对路径误判缺证据问题。
- **修复 `export_pack.py` 文档漂移**：对齐顶部说明与实际导出格式预设。

## V6.0.0 — 架构级全栈跃升（2026-12-31）

对标 `agentskills.io` 开放规范与主流开源设计/电商技能项目，完成从「单宿主经验文档集」向「跨平台工业级视觉生产与确定性质检框架」的全面升级：

### 新增能力
- **跨平台生态打包与安装**：新增 `.claude-plugin/marketplace.json`、`.claude-plugin/plugin.json`、`.agents/plugins/marketplace.json`、`pyproject.toml`、`requirements.txt`、`LICENSE` (MIT) 以及零依赖多宿主安装脚本 `scripts/install.py`（支持 Claude Code / Codex / Antigravity / Cursor / Windsurf / Gemini CLI / OpenClaw）。
- **统一命令行工具 `meigong/scripts/meigong_cli.py`**：整合全部 11 项确定性命令（`recommend`, `contact`, `lint-prompt`, `check`, `macro`, `safe-zone`, `dedup`, `blind`, `release`, `dashboard`, `export`）。
- **提示词预检与合规净化器 `prompt_lint.py`**：发图前自动拦截未替换模板占位符、平台/界面泄露词（防假 UI 与角标）、广告法极限词与夸大交付词、否定词陷阱、局部改图缺失 Keep Clause 及无字图缺失原生刻字保护，支持 `--protected` 透传与 `--fix` 净化。
- **400% 微距对比与平台安全区可视化 `macro_compare.py`**：一键生成 400% 微距切片对比板与 5 大平台（淘宝/拼多多/Amazon/TikTok/小红书）安全边距及角标遮挡参考线。
- **多平台一键规范导出器 `export_pack.py`**：内置 11 种平台规格预设，严防几何拉伸、防覆盖旧包、解码核尺寸并自动生成带 SHA-256 的 `delivery_manifest.json`。
- **单文件交互式 HTML 视觉验收看板 `qa_dashboard.py`（及 `release_check.py report`）**：支持一键切换原图 / UV×1.55 / 比例量线 / 160&240px 手机缩图、状态筛选、明暗底切换、参数差异高亮与独审原文展开。
- **结构化视觉决策矩阵与模板库**：新增 `meigong/assets/visual_matrix.json`（品类 × 材质 × S1–S4 光影空间 × 7 大平台硬约束）及三份标准模板（`fact-sheet.md`、`reshoot-checklist.md`、`delivery-note.md`）。
- **规范校验、评测基准与 CI**：新增 `scripts/validate_skills.py`、`evals/evals.json`、`scripts/run_evals.py`、25 项静态/CLI 单测与 `.github/workflows/ci.yml`。

### 重构与修复
- **全部 8 个技能统一升级 V6.0**（包括原停留在 V4.5 的 `meigong-video`，并补齐缺失的 `meigong-video/assets/icon.svg` 与 `openai.yaml` 图标字段）：全部 `SKILL.md` 严守渐进披露（55–86 行）、内含 Plan-Validate-Execute-Gate 进度清单、高频避坑（Gotchas）与单装独立运行能力。
- **解耦私有宿主锁死**：将 `engine-routing.md` 重构为能力优先的双角色分工（Explorer × Precision），兼容 Magpie/gflow、OpenAI、Gemini、Antigravity 与本地模型。
- **清理参考文档冗余**：新增 `platform-specs.md` 与 `prompt-architecture.md`；将 7 份已淘汰的 V4.x 历史参考归档至 `docs/archive/v4-references/`。
- **消除静态套件 NumPy 硬依赖**：重构 `set_dedup.py`（新增 `--crop-center` 与 `--json`）、`contact_sheet.py`（新增 EXIF 纠正、跨平台字体与 `LOW_RES/BLURRY/DARK` 自动体检）、`check_image.py`（新增 `--white-bg` 白底纯度/占幅检测与 `--uv-out`）。
- **修复 `mobile_blind.py` 竖版主图崩溃**：原生支持 `1:1` 方形与 `3:4` 等任意一致比例竖版主图盲排，同时拒绝同行混用不同画幅。

## V5.2 — 静态图放行记录、SKU 体型差异与双模型分工
- 引入 `release_check.py` 放行检查清单、SKU 体型比例校验与 GPT Image 2 / Nano 3 分工。

## V4.5 / V4.4 / V4.3 / V4.2
- 详见历史版本记录 [V4.2_CHANGELOG.md](V4.2_CHANGELOG.md)。
