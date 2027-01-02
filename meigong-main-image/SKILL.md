---
name: meigong-main-image
description: 淘宝、天猫、拼多多、1688、Amazon、TikTok 与小红书电商主图设计专项。按搜索意图定主角，执行大胆图文共生、替换试验、安全区遮挡核验与 160/240px 手机缩图匿名盲排（支持 1:1 与 3:4 竖图）。不负责纯白底无字母图精修（交 meigong-product-retouch）和视频（交 meigong-video）。
license: MIT
compatibility: Requires `meigong` core skill (auto-installed by scripts/install.py) for `safe-zone`, `macro`, `lint-prompt`, and canonical `mobile_blind.py`. Requires Python 3.10+ and Pillow>=10.0.0.
metadata:
  author: tiaotiaoba
  version: "6.2.0"
  suite: meigong
  category: main-image
---

# 电商主图设计专项 V6.1.0

> 本专项依赖 `meigong` 核心工具包（`scripts/install.py` 安装时默认自动连带安装）；共用参考见 `<skills_dir>/meigong/references/art-direction.md`、`platform-specs.md`、`prompt-architecture.md`、`qa-and-redteam.md`。
> **命令行约定**：已执行 `pip install -e .` 时直接用 `meigong-qa`，否则运行 `python3 <skills_dir>/meigong/scripts/meigong_cli.py`。

## 一、执行流程（按搜索意图定主角）

```text
Progress Checklist:
- [ ] Step 1 锁搜索意图与平台硬约束（泛词找品类 / 精搜找完整型号后缀 / 看结果选工具）
- [ ] Step 2 写 Product Identity Lock + 提示词，跑 lint-prompt 清除平台名/促销角标词与广告法极限词
- [ ] Step 3 多方向探索（至少变焦点/视角/光影/字物关系中两项）→ 过替换试验 → 2K 精化
- [ ] Step 4 160/240px 匿名盲排 + 平台安全区叠加 + 400% 微距与 UV 复核 → 规范尺寸交付
```

1. **按买家搜索意图定视觉主角**：
   - **泛词找品类**（如“空调排水泵”“电子膨胀阀”）：第一眼给高辨识轮廓 + 醒目品类词。
   - **精搜找型号**（带后缀完整型号）：**完整型号与区分后缀**置第一视觉层级，严禁截断或缩成角落小字。
   - **看结果选工具**（如扩管器）：真实成品结果（如 `45°` 铜口）可比整机全景更抓眼。
   - **Amazon Main Image 特例**：严格 `2000×2000` 纯白 `#FFFFFF` 不透明实底、产品占幅约 `85%`、**零叠加文字/徽章**（保留本体原生印刷字）。
2. **大胆审美与图文共生**：
   - 默认带干净实拍**整张模型直出**（标题、字形、构图、布光同画共生）。废除呆板网格与 1px 网页框/荧光胶囊。
   - 允许巨型主体（**65%–76%** C 位、四边留白 **≥6%** 避开活动角标）、冰雾蓝建筑斜光（`#E6F1F8→#F7FAFD`）、瑞士暖白画册（`#F6F4EF`）或深石墨暖铜暗调（`#1E2228→#2A3038`，暗调须配锋利设计字形 + 黑件冷灰轮廓背光 + UV 过检）。
   - **替换试验（强制自检）**：把本品换成邻近品类，若版式与字位完全不用动，退回重构字物关系。
   - **排版底线**：文案与大字绝对零重叠；同屏字体 ≤2 种、字级 ≤3 级、有彩色 ≤3 个；品牌标优先用原厂矢量 Logo。
3. **双角色接力与轮播纪律**：
   - 探索用 Explorer 引擎跑 2–3 个本质不同方向；胜出后**仅带干净实拍**交 Precision 引擎做 2K 精化（不传概念稿作参考图防继承变形；精化版缩图退步则交合格原稿）。
   - 轮播图不硬凑 5 张：每张回答**一个新增购买疑问**（品类 → 真实结果/差异 → 关键接口/防混 → 真实工况 → 选型与装箱）；相邻两张同尺度同角度只换字直接删。
   - 双型号同框必标“单台可选”；演示用另购配件（如电钻）必标“自备”。

## 二、缩图盲排、安全区与交付规格

1. **手机缩图匿名盲排与安全区叠加**（原生支持 `1:1` 方形与 `3:4` 竖版主图）：
   ```bash
   python3 <skills_dir>/meigong/scripts/meigong_cli.py blind --row old.png a.png b.png --out review/mobile-01
   python3 <skills_dir>/meigong/scripts/meigong_cli.py safe-zone a.png --platform taobao --out qa/safe-taobao.png
   ```
   （本技能目录下的 `scripts/mobile_blind.py` 为兼容转发壳，亦可用 `python3 <skills_dir>/meigong-main-image/scripts/mobile_blind.py` 调用。）
2. **双轨盲审**（调用只读 Goldfish 盲审代理 `meigong-redteam-reviewer`）：先看 `160px / 240px` 缩图答双问（第一眼认出品类与型号了吗？移开图还记得哪处实物特征？会不会误读到手件数？），再过 **UV 检视图（亮度×1.55 + 对比度×1.35）** 与 400% 微距结构/刻字核对。
3. **默认交付尺寸**：
   - 淘宝/天猫/拼多多/1688 `1:1` 主图：**`1440×1440`**（另留 2K 原稿）；`3:4` 竖版主图：**`1440×1920`**
   - Amazon 主图：**`2000×2000`** 纯白无字；TikTok/抖音竖图：**`1080×1920`**（底 35% 与右 ≥64px 避让）

## 三、高频避坑（Gotchas）

- **在提示词里写“淘宝主图/Amazon/促销角标”**：模型会直接画出假淘宝红标与手机界面框！平台名仅用于路由选规格，严禁进提示词。
- **主型号落入平台角标区**：淘宝左上角大促标、拼多多底部 12% 补贴条极易挡字，必须留够安全边距并用 `safe-zone` 模拟检查。
- **假多案探索**：3 张候选只是换背景色或挪标题角落不算探索，至少改变焦点、视角、光向或字物穿插中的两项。
