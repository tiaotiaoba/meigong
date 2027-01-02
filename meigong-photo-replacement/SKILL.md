---
name: meigong-photo-replacement
description: 产品实拍主体替换、定点局部编辑与无损像素锁回贴专项。严格区分参考图职责、执行 2 跳封顶防叠脏、强制 Keep Clause 提示词预检、400% 边界微距核验与 RGBA 0 像素外泄校验。不负责整图纯白底重打光（交 meigong-product-retouch）或从零设计主图（交 meigong-main-image）。
license: MIT
compatibility: Requires `meigong` core skill (auto-installed by scripts/install.py) for `lint-prompt`, `check`, and `macro`, Python 3.10+, and Pillow>=10.0.0.
metadata:
  author: tiaotiaoba
  version: "6.2.0"
  suite: meigong
  category: photo-edit
---

# 实拍替换与局部编辑专项 V6.1.0

> 常规白底整体去污/去油/重打光归 `meigong-product-retouch`。本专项依赖 `meigong` 核心工具包（`scripts/install.py` 安装时默认自动连带安装）；共用参考见 `<skills_dir>/meigong/references/engine-routing.md`、`prompt-architecture.md`、`qa-and-redteam.md`。
> **命令行约定**：已执行 `pip install -e .` 时直接用 `meigong-qa`，否则运行 `python3 <skills_dir>/meigong/scripts/meigong_cli.py`。

## 一、执行流程（角色锁定 → 最小差异编辑 → 像素锁验收）

```text
Progress Checklist:
- [ ] Step 1 显式声明每张输入参考图的唯一角色（目标底图 / 替换素材 / 风格参考 / 细节参考）
- [ ] Step 2 写最小差异编辑提示词并附 Keep Clause → 跑 lint-prompt --mode edit
- [ ] Step 3 执行编辑（严守 2 跳封顶，超 2 跳或显脏立即回干净原片 1 跳重建）
- [ ] Step 4 跑无损 PNG 像素锁校验 (--like + --lock-mask) + 400% 边界微距拼图 + UV（亮度×1.55 + 对比度×1.35）核验
```

1. **参考图角色分工红线（开工先写清）**：
   - **目标底图**：最近一版**已验收有效图**（保留背景、版式、文字与未点名区域）。
   - **替换素材**：新产品主体的真实实拍来源（保持真实长宽比，**禁拉伸套旧轮廓**，**禁继承旧件独有的螺纹、接口、堵头或端子**）。
   - **风格参考**：仅借配色、光影与版式，绝不作结构依据。
   - **细节参考**：仅核对铭牌、接口、刻字、牙型或局部构造。
   - **红框/编号定位图**：仅作定位沟通，实际提交底图**必须使用无红框干净原件**，成品严禁残留红框、箭头或编号。
2. **最小差异编辑与 2 跳封顶**：
   - 首选 **Precision 2K 引擎**执行局改，提示词末尾**必加 Keep Clause**（逐项锁定未点名区域、文字、透视、光向与件数），发图前必跑 `lint-prompt --mode edit`。
   - 需要框外像素级绝对不动时，使用干净同尺寸底图 + 严格二值掩膜（白 `255` 可改 / 黑 `0` 锁定，拒绝中间灰度值）做回贴，并输出**无损 PNG**。
   - **2 跳封顶**：同一底图最多连续局改 **2 跳**；超 2 跳或出现灰斑、白灰颗粒、金属油噪苗头，立即停止打补丁，从干净原片 1 跳重建。严禁拿失败稿链式续改。
   - 常见局改要点：线缆自然收口不悬空截断；底座水平贴地并带柔和接触影；删件后按邻近材质自然补全；改文字逐字替换不动周边版式。

## 二、400% 微距与无损像素锁验收

```bash
# 1. 发图前验证 Keep Clause 与禁词
python3 <skills_dir>/meigong/scripts/meigong_cli.py lint-prompt --text "..." --mode edit

# 2. 局部锁像素校验（必须无损 PNG，核验保护区 0 像素变化）
python3 <skills_dir>/meigong/scripts/meigong_cli.py check edited.png --like base.png --lock-mask mask.png --uv-out qa/uv.jpg

# 3. 掩膜边缘 / 接缝 / 铭牌回贴 400% 微距对比板
python3 <skills_dir>/meigong/scripts/meigong_cli.py macro edited.png --ref source.jpg --out qa/macro.png
```

- **独立双轨盲审**（调用 `meigong-redteam-reviewer`）：凡掩膜融合、管径修补或铭牌回贴，必检 400% 边界微距与 UV（亮度×1.55 + 对比度×1.35），确认无光向错位、无接缝发灰、无框外意外漂移，并复核引用同一事实的关联图位。

## 三、高频避坑（Gotchas）

- **用 JPG 导出再跑像素锁校验**：有损压缩会让保护区出现成千上万个微差像素导致校验失败！锁像素交付物必须为无损 PNG。
- **把带红框标注的定位图直接传给改图模型**：模型会把红框、手写箭头或编号直接融进成品，永远提交无标注干净底图。
- **第 3 次、第 4 次在脏图上叠改**：越改越灰越糊；一旦满 2 跳未达标，立即换干净原片 1 跳重建最省成本。
