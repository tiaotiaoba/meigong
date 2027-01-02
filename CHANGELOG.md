# Changelog

## V6.1.0 — EGM Goldfish 独立盲审全量修复与多宿主对齐（2027-01-02）

依据 Google [`elephant-goldfish-model`](https://github.com/google/elephant-goldfish-model) 协议派出 4 组零上下文只读 Goldfish 子代理完成全仓审查，一次性修复全部 **6 项 Blocker、9 项 Major、5 项 Nit** 并落地 6 项工程体系升级：

### Blocker 修复
- **SI 单位大小写与分数/幂保真（`release_check.py`）**：修复 `_norm()` 盲目 `.casefold()` 将 `0.5 mPa` 与 `0.5 MPa`、`10 mA` 与 `10 MA` 判相等的 $10^9$ 量级隐患；显式归一化常用分数（`¼`→`1/4`）与上标幂（`mm²`→`mm^2`）。
- **透明通道防伪与三通道主体检测（`check_image.py`、`export_pack.py`）**：`--white-bg` 自动拦截含 `alpha < 255` 透明像素的图片并改用三通道最大差值检测 `subject_bbox`（不再漏检浅黄/浅黄铜主体）；`export_pack.py` 导出前自动将透明通道合成至 `pad_color`（默认 `#FFFFFF`），杜绝黑底 JPEG。
- **真正可用的 Python 包与 CLI 入口（`pyproject.toml`、`meigong/__init__.py`、`meigong/scripts/mobile_blind.py`）**：移除破坏包发现的 `py-modules = []`，配置 `packages.find` 与 `package-data`（包含 `visual_matrix.json`、模板与参考），将 `mobile_blind.py` 收归 `meigong/scripts/`（原处保留安全转发壳），使 `pip install -e .` 与 `meigong-qa` 真正可用。
- **自动依赖注入与干净安装（`scripts/install.py`）**：安装任意静态专项时默认自动连带安装 `meigong` 核心（支持 `--standalone-bundle` / `--no-deps`），剔除 `tests/` 目录，并执行安装后相对链接完整性校验。
- **HTML 看板安全加固与只读化（`qa_dashboard.py`）**：`--no-embed` 下对相对路径逐段 URL 编码并做 HTML 属性转义（修复 DOM XSS 与 `#` 文件名断图），`thumb_src` 尊重 `--no-embed`，`check_manifest(..., write_result=False)` 消除写副作用，检测并提示过期 UV/量线图，高亮未裁定 `conflict`。
- **多宿主标准插件清单对齐**：新增根 `plugin.json`、`.codex-plugin/plugin.json`、`.plugin/plugin.json`、`.cursor-plugin/marketplace.json`；将 `.agents/plugins/marketplace.json` 改为标准 Codex `"plugins"` 数组结构；对齐 `.claude-plugin/` 元数据并注册只读盲审适配器；统一图标为 `64×64`。

### Major / Nit 修复与 EGM 工程对标升级
- **内置只读 Goldfish 盲审代理**：新增 `agents/meigong-redteam-reviewer.md` 与 `.claude-plugin/agents/meigong-redteam-reviewer.md`（`tools: [Read, Grep, Glob]`、`model: inherit`、`omitClaudeMd: true`）。
- **提示词预检器精确化（`prompt_lint.py`）**：改用 `\x00` 哨兵保护词、为 `1688` 增加型号/单位边界（豁免 `EXV-1688`）、将单字 `绝对` 细化为广告法复合词（豁免 `绝对压力`/`绝对值`/`绝对零重叠`）、收紧 `<...>` 占位符正则（不误伤 `<120度 ... >15度`）、补齐 `无叠加字`/`纯白无字母图`/`watermark` 词表。
- **单一平台事实源（`visual_matrix.json` + `meigong_cli.py` + `macro_compare.py`）**：新增 7 平台 `aliases` 与按画幅区分的 `safe_zone_spec`（修复 TikTok 9:16 右侧 `≥64px / 6%` 与 1:1 规则分离），升级三阶段查找避免 `--category 三通` 被 `三通阀` 劫持。
- **放行门禁与导出加固**：`release_check.py` 改用 `statistics.median` 与极差双重校验、修复相对路径与 `measure` 文件存在性校验、限制短文件名（`len(stem)<4`）绕过独审、核验量线坐标不出画幅；`export_pack.py` 增加同名不同后缀冲突消歧并校准 docstring。
- **公共模块 `_common.py` 与死代码清理**：统一 `load_font`、`sha256_file`、`collect_images`、Alpha 合成与 UV 增强；移除 `HistVector.sum()`；修复 `video_qa.py` 无效 `panels` 覆盖；为 `check_timeline.py` 补齐 `ffprobe` 检查、`nb_frames` 防护与 `ensure_ascii=False`。
- **全仓校验器、测试与双阶段 CI**：`validate_skills.py`（纯 stdlib）支持多行 YAML、跨清单元数据同步、SVG XML 检查、全仓 `.md` 链接 + `#anchor` 校验与 GFM 表格检查；新增 `meigong-video/tests/test_video_qa.py`、`AGENTS.md`、`TESTING.md`；CI 拆为 `static-pillow-only`（Ubuntu + Windows）与 `full-video-pipeline`（`numpy` + `ffmpeg`）。
- **文档与口径校准**：全套 8 个技能升至 `6.1.0`，统一 CLI 路径约定与两段式 `release` 时序，补齐 `README.en.md` 对齐，校准 `run_evals.py`、`export_pack` 与 `"100% 揪出"` 措辞，为 `docs/archive/v4-references/*.md` 与 `V4.2_CHANGELOG.md` 加上归档警示横幅。

## V6.0.0 — 架构级全栈跃升（2026-12-31）

对标 `agentskills.io` 开放规范与主流开源设计/电商技能项目，完成从「单宿主经验文档集」向「跨平台工业级视觉生产与确定性质检框架」的升级（详见 PR #3）。

## V5.2 — 静态图放行记录、SKU 体型差异与双模型分工
- 引入 `release_check.py` 放行检查清单、SKU 体型比例校验与 GPT Image 2 / Nano 3 分工。

## V4.5 / V4.4 / V4.3 / V4.2
- 详见历史版本记录 [V4.2_CHANGELOG.md](V4.2_CHANGELOG.md)。
