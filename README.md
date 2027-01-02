# 美工 Skills V6.2.0 (Meigong Agent Skills)

> [English README](README.en.md) · [V6.2.0 更新日志](CHANGELOG.md) · [测试与宿主验证台账](TESTING.md) · [贡献规范](AGENTS.md) · [契约基准](evals/evals.json)

面向 **工业品、制冷硬件与全品类电商团队** 的 AI 视觉生产与确定性质检 Agent Skills 套件。  
对标 [agentskills.io](https://agentskills.io) 开放规范与 Google [`elephant-goldfish-model`](https://github.com/google/elephant-goldfish-model) 盲审隔离体系，将「**实物事实锁死 × `BRAND_DESIGN.md` 视觉宪章 × 7 大原子微调指令 × 自动化确定性质检 × 多平台防拉伸导出**」融为一套开箱即用的生产流水线。

---

## 核心架构

```mermaid
flowchart LR
  A["原始素材 & 官方 PDF"] --> B["meigong-qa contact<br/>清晰度/分辨率体检"]
  B --> C["meigong-qa recommend & design<br/>视觉决策矩阵 + Fact Sheet + BRAND_DESIGN.md"]
  C --> D["Product Identity Lock + 5S+R<br/>meigong-qa lint-prompt 预检"]
  D --> E["双角色引擎分工 & 7大原子微调<br/>Explorer 探索 -> Precision 2K 精化"]
  E --> F["Goldfish 只读盲审 + 确定性工具<br/>白底/透明度 · UV×1.55 · 400%微距 · 安全区 · 160/240px盲排"]
  F --> G["两段式 release 放行门禁<br/>init -> prep -> 填表与盲审 -> prep -> check -> report"]
  G --> H["meigong-qa export<br/>11 种预设防拉伸派生 + SHA-256 清单"]
```

---

## 8 大技能矩阵 + 内置只读 Goldfish 盲审代理

| 技能 / 代理 | 定位与职责 | 核心特色 |
| :--- | :--- | :--- |
| [`meigong`](meigong/SKILL.md) | **美工总控** | 统筹全链路、`BRAND_DESIGN.md` 双层视觉宪章、7 大中文原子微调指令、视觉决策矩阵、提示词预检与哈希放行看板 |
| [`meigong-product-retouch`](meigong-product-retouch/SKILL.md) | **2K 棚拍白底精修** | 真实金属微哑光与干爽黑件肌理、自然接触影、不透明实底/白底纯度检验（`--white-bg`） |
| [`meigong-main-image`](meigong-main-image/SKILL.md) | **多平台主图设计** | 搜索意图定主角、图文共生与替换试验、角标安全区叠加、**1:1 & 3:4 手机缩图盲排** |
| [`meigong-detail-page`](meigong-detail-page/SKILL.md) | **详情页叙事设计** | 按误购风险排屏、明暗视觉呼吸节奏、原厂 PDF 矢量直出、淘宝 PC `1500px` & Amazon A+ |
| [`meigong-sku-card`](meigong-sku-card/SKILL.md) | **SKU 信息卡** | 完整型号/P/N 第一层级、同系列毫米比例尺 (`scale_group` 极差+中位数)、`--crop-center` 防换字 |
| [`meigong-photo-replacement`](meigong-photo-replacement/SKILL.md) | **实拍替换与局改** | 参考图角色隔离、强制 Keep Clause 预检、2 跳封顶防叠脏、无损 PNG 0 像素外泄锁 |
| [`meigong-technical-visual`](meigong-technical-visual/SKILL.md) | **技术视觉与示意** | 原厂矢量优先、实拍与示意严格隔离、透明无字主体 + 外侧细引线、双向箭尖核对 |
| [`meigong-video`](meigong-video/SKILL.md) | **商品视频导演** | 按首要购买疑问先验最难镜头、复用共享 Fact Sheet、9:16 安全区、FFmpeg 质检与直切时间线 |
| [`meigong-redteam-reviewer`](agents/meigong-redteam-reviewer.md) | **只读 Goldfish 盲审** | 零制作上下文、严格只读（Claude 适配器设 `omitClaudeMd: true`），执行闸门 A/B 一票否决 |

> **依赖说明**：除 `meigong-video` 可完全独立运行外，6 个静态专项均依赖 `meigong` 核心工具包；`scripts/install.py` 安装任意静态专项时会**默认自动连带安装 `meigong`**（并排除 `tests/` 目录与执行安装后相对链接校验）。

---

## 一键安装（支持 7 大主流 AI 编程与 Agent 平台）

本仓库内置标准根 `plugin.json`、`.claude-plugin/`、`.codex-plugin/`、`.plugin/`、`.agents/plugins/marketplace.json`、`.cursor-plugin/marketplace.json` 及零依赖安装脚本 [`scripts/install.py`](scripts/install.py)：

```bash
# 方式 1：使用内置零依赖跨平台安装器（自动适配目录 + 自动连带 meigong 核心 + 排除 tests/）
python3 scripts/install.py --target claude --scope user --skills all
python3 scripts/install.py --target codex --scope user --skills all
python3 scripts/install.py --target antigravity --scope project --skills all   # 安装到 .agents/skills/
python3 scripts/install.py --target cursor --scope project --skills meigong-sku-card

# 支持的 --target：claude | codex | antigravity | cursor | windsurf | gemini | openclaw | custom (--dest)
# 可加 --dry-run 预览，--mode symlink 软链接同步仓库更新，--force 覆盖升级，--no-deps 跳过自动核心依赖

# 方式 2：安装 Python CLI 入口 `meigong-qa`（静态套件仅依赖 Pillow）
python3 -m pip install -e .
# 如需运行 meigong-video/scripts/video_qa.py，另装 numpy 与系统 PATH 中的 ffmpeg/ffprobe：
python3 -m pip install -e ".[video]"
```

各宿主的实际验证状态（已核对 vs 未实机测试）详见诚实台账 [`TESTING.md`](TESTING.md)。

> **安全边界**：所有技能均为本地知识与确定性质检工具，安装不会自动授权付费 API 调用、积分消耗或对外发布。`Magpie` / `gflow` 在文档中仅作可选自定义网关示例，本仓库不包含这些外部服务。

---

## 统一 CLI 工具链（静态套件零 NumPy 依赖）

安装 `pip install -e .` 后可直接用 `meigong-qa`，或从工作目录调用 `python3 <skills_dir>/meigong/scripts/meigong_cli.py`：

```bash
# 1. 查询结构化视觉决策矩阵（品类 × 材质 × 平台，统一支持 taobao/tmall/jd/1688/tiktok/douyin/xhs 别名）
meigong-qa recommend --category 三通 --material 紫铜 --platform taobao

# 1b. BRAND_DESIGN.md 双层视觉宪章（初始化 / WCAG 2.1 对比度校验 / 改版回归 diff / 提示词块提取）
meigong-qa design init work/BRAND_DESIGN.md --brand "品牌名" --platform taobao_tmall
meigong-qa design lint work/BRAND_DESIGN.md
meigong-qa design prompt-block work/BRAND_DESIGN.md

# 2. 原始素材总览图与清晰度/分辨率体检
meigong-qa contact work/contact.png raw_photos/

# 3. 发图前提示词预检（拦截占位符 / 平台UI泄露 / 广告法极限词 / Keep Clause；豁免 EXV-1688、绝对压力、<120度）
meigong-qa lint-prompt --text "..." --mode edit --protected "品牌名" --fix

# 4. 单图机械检查 + 不透明纯白底纯度/三通道占幅检验 + UV（亮度×1.55 + 对比度×1.35）+ 并排对比
meigong-qa check master.png --size 2048x2048 --white-bg --fill-range 0.55:0.90 --uv-out qa/uv.jpg

# 5. 400% 微距对比板 & 平台角标/遮挡安全区可视化（自动按 9:16 竖屏 vs 1:1 方形切换规则）
meigong-qa macro candidate.png --ref source.jpg --out qa/macro.png
meigong-qa safe-zone cover_9x16.png --platform tiktok --out qa/safe-tiktok.png

# 6. 套图防重（同模板 SKU 卡用 --crop-center 0.65 只比主体）& 手机 160/240px 匿名盲排（支持 1:1 与 3:4）
meigong-qa dedup sku_cards/ --threshold 0.85 --crop-center 0.65
meigong-qa blind --row old.png a.png b.png --out review/mobile-01

# 7. 两段式哈希绑定放行门禁 + 交互式 HTML 验收看板（默认输出 release-dashboard.html）
meigong-qa release init --out work/task/release.json gallery/
meigong-qa release prep work/task/release.json    # 第 1 次 prep：生成 UV 图与 SHA-256
# 填写 params（source 须指向真实文件）/ ratio（四元像素坐标 [x0,y0,x1,y1]）/ Goldfish 盲审原文路径与哈希后：
meigong-qa release prep work/task/release.json    # 第 2 次 prep：生成比例量线图 measure.jpg
meigong-qa release check work/task/release.json
meigong-qa release report work/task/release.json

# 8. 多平台一键防拉伸高清派生（透明底合成至 #FFFFFF、防重名覆盖、输出 SHA-256 清单；JPG/WebP 为有损高质量编码，请保留无损母图）
meigong-qa export masters/ --out delivery/v1 --presets taobao_main_1_1 taobao_detail_pc amazon_main
```

---

## 自动化校验、测试与 CI

仓库配置了双阶段 GitHub Actions CI（[`.github/workflows/ci.yml`](.github/workflows/ci.yml)：`static-pillow-only` 覆盖 Ubuntu + Windows × Py 3.10/3.12，`full-video-pipeline` 安装 `numpy` + `ffmpeg` 全量验证 `video_qa.py`）：

```bash
python3 scripts/validate_skills.py                     # 零依赖校验 8 技能、多宿主清单同步、SVG XML、全仓链接/#锚点 与 GFM 表格
python3 -m unittest discover -s meigong/tests -v       # 静态图质检、SI 单位、透明通道、提示词预检、看板、导出与安装单测
python3 -m unittest discover -s meigong-video/tests -v # 视频直切时间线 + video_qa.py 合成音视频单测
python3 scripts/run_evals.py                           # 确定性契约、全矩阵别名路由、越界场景与端到端工具链冒烟套件
```

---

## V6.1.0 核心改进（EGM Goldfish 盲审全量修复）

- **修复全部 6 项 Blocker**：
  1. `release_check._norm` 保留 SI 词头大小写（`0.5 mPa ≠ 0.5 MPa`、`mA ≠ MA`）、分数斜杠与上标幂（`mm² ≠ mm 2`）。
  2. `check_image --white-bg` 拒绝透明通道假白底并修复三通道最大差主体检测；`export_pack.py` 将透明通道安全合成至 `pad_color`。
  3. 修复 `pyproject.toml`（补齐包发现与 `package-data`、移除重复 `full` extra），收归 `mobile_blind.py` 至 `meigong/scripts/`，使 `pip install -e .` 与 `meigong-qa` 真正可用。
  4. `scripts/install.py` 默认自动连带安装 `meigong` 核心依赖、排除 `tests/` 目录并执行安装后相对链接校验。
  5. `qa_dashboard.py` 修复 `--no-embed` 下 DOM XSS 与 `#` 文件名断图、移除 `check_manifest` 写入副作用、检测过期 UV/量线图并高亮未裁定 `conflict`。
  6. 对齐 `.agents/plugins/marketplace.json` 为标准 Codex `"plugins"` 数组，补齐根 `plugin.json`、`.codex-plugin/plugin.json`、`.plugin/plugin.json` 与 `.cursor-plugin/marketplace.json`。
- **修复全部 9 项 Major 与 5 项 Nit**：精确化 `prompt_lint.py`（豁免 `EXV-1688`、`绝对压力`、`<120度 ... >15度`，补齐 `无叠加字`/`watermark`）、统一 `visual_matrix.json` 平台别名与 TikTok 9:16 右侧 `≥64px` 安全区、提取共享 `_common.py`、新增只读 Goldfish 盲审代理 [`agents/meigong-redteam-reviewer.md`](agents/meigong-redteam-reviewer.md)、升级 `validate_skills.py` 全仓链接/`#锚点` 校验、新增 `video_qa.py` 合成音视频单测及双阶段 CI。

---

## 快速试用提示词

> 请用这些产品实拍与官方参数表，先做素材体检和视觉矩阵推荐，再制作一张淘宝 3:4 竖版主图、一张 2K 纯白底母图和两张同比例尺 SKU 信息卡。发图前跑提示词预检，出图后调用只读盲审代理给出 160/240px 缩图盲排、安全区检查、原片 400% 对比、HTML 验收看板以及仍待核实的事项。
