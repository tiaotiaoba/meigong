# 美工 Skills V6.0 (Meigong Agent Skills)

> [English README](README.en.md) · [V6.0 更新日志](CHANGELOG.md) · [评测基准](evals/evals.json)

面向 **工业品、制冷硬件与全品类电商团队** 的新一代 AI 视觉生产与确定性质检 Agent Skills 套件。  
深度对标 [agentskills.io](https://agentskills.io) 开放规范及主流开源视觉技能工程实践，将「**实物事实锁死 × 大胆高级审美 × 自动化确定性质检 × 跨平台一键交付**」融为一套开箱即用的生产流水线。

---

## 核心架构

```mermaid
flowchart LR
  A["原始素材 & 官方 PDF"] --> B["meigong_cli contact<br/>清晰度/分辨率体检"]
  B --> C["meigong_cli recommend<br/>视觉决策矩阵 + Fact Sheet"]
  C --> D["Product Identity Lock + 5S+R<br/>meigong_cli lint-prompt 预检"]
  D --> E["双角色引擎分工<br/>Explorer 探索 -> Precision 2K 精化"]
  E --> F["双轨机械 + 视觉盲审<br/>白底纯度 · UV×1.55 · 400%微距 · 安全区 · 160/240px盲排"]
  F --> G["meigong_cli release<br/>哈希绑定放行 + HTML 交互验收看板"]
  G --> H["meigong_cli export<br/>多平台规范包 + SHA-256 交付清单"]
```

---

## 8 大技能矩阵（支持总控编排或单装专项）

| 技能 | 定位与职责 | 核心特色 |
| :--- | :--- | :--- |
| [`meigong`](meigong/SKILL.md) | **美工总控** | 统筹全链路、视觉决策矩阵、提示词合规预检、双角色引擎路由、哈希放行与 HTML 看板 |
| [`meigong-product-retouch`](meigong-product-retouch/SKILL.md) | **2K 棚拍白底精修** | 真实金属微哑光与干爽黑件肌理、自然接触影、自动白底纯度/占幅检验（`--white-bg`） |
| [`meigong-main-image`](meigong-main-image/SKILL.md) | **多平台主图设计** | 搜索意图定主角、图文共生与替换试验、角标安全区叠加、**1:1 & 3:4 手机缩图盲排** |
| [`meigong-detail-page`](meigong-detail-page/SKILL.md) | **详情页叙事设计** | 按误购风险排屏、明暗视觉呼吸节奏、原厂 PDF 矢量直出、淘宝 PC `1500px` & Amazon A+ |
| [`meigong-sku-card`](meigong-sku-card/SKILL.md) | **SKU 信息卡** | 完整型号/P/N 第一层级、同系列毫米比例尺 (`scale_group`)、`--crop-center` 防一图换字 |
| [`meigong-photo-replacement`](meigong-photo-replacement/SKILL.md) | **实拍替换与局改** | 参考图角色隔离、强制 Keep Clause 预检、2 跳封顶防叠脏、无损 PNG 0 像素外泄锁 |
| [`meigong-technical-visual`](meigong-technical-visual/SKILL.md) | **技术视觉与示意** | 原厂矢量优先、实拍与示意严格隔离、透明无字主体 + 外侧细引线、双向箭尖核对 |
| [`meigong-video`](meigong-video/SKILL.md) | **商品视频导演** | 按首要购买疑问先验最难镜头、复用共享 Fact Sheet、9:16 安全区、FFmpeg 质检与直切时间线 |

---

## 一键安装（支持 7 大主流 AI 编程与 Agent 平台）

本仓库内置 `.claude-plugin/marketplace.json`、`.agents/plugins/marketplace.json` 与零依赖跨平台安装脚本 [`scripts/install.py`](scripts/install.py)：

```bash
# 方式 1：使用内置零依赖跨平台安装器（自动适配目录）
python3 scripts/install.py --target claude --scope user --skills all
python3 scripts/install.py --target codex --scope user --skills all
python3 scripts/install.py --target antigravity --scope project --skills all   # 安装到 .agents/skills/
python3 scripts/install.py --target cursor --scope project --skills meigong meigong-main-image

# 支持的 --target：claude | codex | antigravity | cursor | windsurf | gemini | openclaw | custom (--dest)
# 可加 --dry-run 预览，--mode symlink 软链接同步仓库更新，--force 覆盖升级
```

**Claude Code 插件市场安装**：
仓库根目录包含 `.claude-plugin/marketplace.json` 与 `.claude-plugin/plugin.json`，可直接作为本地或 GitHub Marketplace 源导入全部 8 个技能。

> **安全边界**：所有技能均为本地知识与确定性质检工具，安装不会自动授权付费 API 调用、积分消耗或对外发布。

---

## 统一 CLI 工具链（静态套件仅依赖 Pillow，零 NumPy 门槛）

安装最小依赖（Python 3.10+）：

```bash
python3 -m pip install "Pillow>=10.0.0"
# 仅使用 meigong-video 帧分析脚本时另装 numpy 与系统 PATH 中的 ffmpeg/ffprobe
```

通过 [`meigong/scripts/meigong_cli.py`](meigong/scripts/meigong_cli.py) 一站式调用全套确定性工具：

```bash
# 1. 查询结构化视觉决策矩阵（品类 × 材质 × 平台）
python3 meigong/scripts/meigong_cli.py recommend --category 膨胀阀 --material 紫铜 --platform taobao_tmall

# 2. 原始素材总览图与清晰度/分辨率体检
python3 meigong/scripts/meigong_cli.py contact work/contact.png raw_photos/

# 3. 发图前提示词预检（拦截未替换占位符 / 平台UI泄露词 / 广告法极限词 / 缺失 Keep Clause）
python3 meigong/scripts/meigong_cli.py lint-prompt --text "..." --mode edit --protected "品牌名" --fix

# 4. 定调极速对比板（0.5 秒出大图 + 240px 手机缩图，快审档零表单负担）
python3 meigong/scripts/meigong_cli.py board --out review/board.jpg "旧版=old.png" "方案A=a.png" "方案B=b.png"

# 5. 单图机械检查 + 白底纯度/占幅检验 + UV×1.55/1.35 检视图 + 并排对比
python3 meigong/scripts/meigong_cli.py check master.png --size 2048x2048 --white-bg --fill-range 0.55:0.90 --uv-out qa/uv.jpg

# 6. 400% 微距对比板 & 平台角标/遮挡安全区可视化
python3 meigong/scripts/meigong_cli.py macro candidate.png --ref source.jpg --out qa/macro.png
python3 meigong/scripts/meigong_cli.py safe-zone candidate.png --platform taobao --out qa/safe-taobao.png

# 7. 套图防重（同模板 SKU 卡用 --crop-center 0.65 只比主体）& 手机 160/240px 匿名盲排（支持 1:1 与 3:4）
python3 meigong/scripts/meigong_cli.py dedup sku_cards/ --threshold 0.85 --crop-center 0.65
python3 meigong/scripts/meigong_cli.py blind --row old.png a.png b.png --out review/mobile-01

# 8. 哈希绑定放行门禁 + 增量返修 + 可交互导出 decisions.json 的单文件 HTML 验收看板
python3 meigong/scripts/meigong_cli.py release init --out work/task/release.json gallery/
python3 meigong/scripts/meigong_cli.py release prep work/task/release.json
python3 meigong/scripts/meigong_cli.py release check work/task/release.json
python3 meigong/scripts/meigong_cli.py release report work/task/release.json
python3 meigong/scripts/meigong_cli.py release revise --prev work/task/release.json --out work/task/release-r2.json --reason "修主图刻字" --replace old.png=new.png

# 9. 多平台一键规范导出（防拉伸、不覆盖旧包、输出 SHA-256 交付清单）
python3 meigong/scripts/meigong_cli.py export masters/ --out delivery/v1 --presets taobao_main_1_1 taobao_detail_pc amazon_main
```

---

## 自动化测试、规范校验与评测基准

仓库配置了 GitHub Actions CI（[`.github/workflows/ci.yml`](.github/workflows/ci.yml)），本地可一键运行全量验证：

```bash
python3 scripts/validate_skills.py                    # 校验 8 个技能的 agentskills.io 规范、openai.yaml、marketplace 与断链
python3 -m unittest discover -s meigong/tests -v      # 25 项静态图质检、提示词预检、看板、导出与安装单元测试
python3 -m unittest discover -s meigong-video/tests -v # 6 项视频直切时间线与字幕单元测试
python3 scripts/run_evals.py                          # 17 项端到端评测基准
```

---

## V6.0 核心跃升亮点（对比 V5.2）

1. **跨平台标准打包与一键安装**：补齐 `agentskills.io` 完整 frontmatter、`.claude-plugin/`、`.agents/plugins/`、`pyproject.toml`、`MIT LICENSE` 与支持 7 大 AI 宿主的 `install.py`。
2. **解耦引擎锁死，全面通用化**：去除 `SKILL.md` 中对单一私有工具的硬绑定，抽象为 **Explorer（探索）× Precision（2K 保真）** 双角色架构，原生适配 Claude Code / Codex / Antigravity / Cursor / Magpie / gflow。
3. **新增五大高杠杆自动化工具**：`prompt_lint.py`（提示词防假 UI 与广告法合规预检）、`macro_compare.py`（400% 微距拼图 + 5 平台安全区可视化）、`export_pack.py`（11 种平台预设一键无损派生）、`qa_dashboard.py`（交互式单文件 HTML 验收看板）与统一 CLI `meigong_cli.py`。
4. **结构化视觉决策矩阵与模板库**：新增 `visual_matrix.json`（品类 × 材质 × 光影空间 × 7 大平台硬规格）及标准协作模板（事实锁定表、最小补拍清单、诚实交付说明）。
5. **静态质检全面零 NumPy 依赖 + 修复 3:4 盲排**：重构 `set_dedup.py`、`contact_sheet.py`、增强 `check_image.py --white-bg`，修复 `mobile_blind.py` 不支持 `3:4` 竖版主图的短板。
6. **规范校验、评测基准与 CI 闭环**：新增 `validate_skills.py`、`evals/evals.json`、`run_evals.py`、25 项自动化单测与 GitHub Actions CI，并将 `meigong-video` 同步升至 V6.0。

---

## 快速试用提示词

> 请用这些产品实拍与官方参数表，先做素材体检和视觉矩阵推荐，再制作一张淘宝 3:4 竖版主图、一张 2K 纯白底母图和两张同比例尺 SKU 信息卡。发图前跑提示词预检，出图后给出 160/240px 缩图盲排、安全区检查、原片 400% 对比、HTML 验收看板以及仍待核实的事项。
