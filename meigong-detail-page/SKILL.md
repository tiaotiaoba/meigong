---
name: meigong-detail-page
description: 工业品与电商商品详情页（淘宝/天猫/1688 竖版长屏、Amazon A+ 模块）规划与制作专项。按买家误购风险排序、构建亮暗视觉呼吸节奏、优先直出原厂 PDF 矢量参数与工程图，并执行跨屏一致性核对与 PC 1500px 高清交付。不负责单张白底母图（交 meigong-product-retouch）或单卡 SKU 选型（交 meigong-sku-card）。
license: MIT
compatibility: Standalone or paired with the meigong hub skill. QA and export scripts require Python 3.10+ and Pillow>=10.
metadata:
  author: tiaotiaoba
  version: "6.0"
  suite: meigong
  category: detail-page
---

# 详情页设计专项 V6.0

> 若已安装总控 `meigong`，共用参考见 `meigong/references/art-direction.md`、`platform-specs.md`、`qa-and-redteam.md`；**单装本技能时直接按本页硬规则独立执行**。

## 一、执行流程（按误购风险排屏，绝不凑页数）

```text
Progress Checklist:
- [ ] Step 1 承接首图承诺，按“最容易买错什么”排出叙事屏序（无信息增量的重复全景全删）
- [ ] Step 2 规划明暗节奏（亮棚 → 暗调工艺剖析 → 瑞士无框选型 → 实拍核验 → 原厂矢量 PDF）
- [ ] Step 3 Explorer 定首屏与选型屏杂志级无框语言 → 仅带干净实拍交 Precision 2K 精跑全套
- [ ] Step 4 全套去重 (dedup) + 跨屏参数反读 + UV 提亮显脏扫描 + 放行看板 (release report)
- [ ] Step 5 导出 2K 母图 + 淘宝 PC 1500px 高清版（或 Amazon A+ 970×600 / 1464×600）并复查缩版小字
```

高转化叙事示例（按商品真实风险删减重排，绝不机械套模板）：
1. **宣言首屏**：与主图同视觉家族但切换景别/视角，用特写直接兑现首图承诺。
2. **暗调工艺 / 管型剖析屏**：切换 **S4 深石墨暖铜暗调**制造明暗节奏反差，剖析材质、焊口、管型或不可混用红线（黑件必补冷灰轮廓背光）。
3. **瑞士无框选型速查屏**：禁 1px 网页描边框与后台 Excel 表格感，直击通径/冷量/口径/完整型号对照。
4. **线圈 / 电参 / 防混边界屏**：突出电压、阻值测法、适配边界与不可跨系混用警示。
5. **同品牌阶梯联动屏**（按需）：相邻两款真机同比例尺同框对比，呈现体型与能力阶梯。
6. **正品核验与现场硬指引屏**：原盒/防伪码实拍 + 2–3 条一线安装/焊接/接线硬指引。
7. **原厂原生 PDF 矢量页直出（最高信任）**：有清晰官方 PDF 样本时，**优先矢量直出参数总表、流量曲线与外形尺寸工程图**，零畸变零错字。

## 二、视觉、技术与跨屏铁律

- **一屏一重点**：相邻两屏必须切换尺度、机位或证据类型；文案与大字零重叠；严禁同尺度换字幕凑页。
- **跨屏零矛盾**：首图与首屏的承诺必须适用于详情覆盖的**每一款 SKU**；若某款无侧口，全套任何位置都禁写“全系三通”。
- **技术诚实**：型号间参数绝不复制粘贴；尺寸线标清两端基准与原始单位；剖视/爆炸/流向图必标“结构示意”或“官方手册原理示意”；来源冲突只阻断相关字段。
- **同底最多 2 跳**：局部修改超 2 跳或出现发灰发软立即回干净原片重建。

## 三、交付规格与终验流水线

- **淘宝 / 天猫 / 1688**：2K 竖版母图 **`1752×2336` (3:4)**（或等宽长屏 `1440×2160`）+ 直接导出淘宝 PC 端 **`1500px`** 宽高清版（已取消旧 PC `750px` 版；手机端按店铺需要另出 `750px`）。
- **Amazon A+**：Standard **`970×600`** / Premium **`1464×600`** 模块化横版。
- **终验命令**：
  ```bash
  python3 meigong/scripts/meigong_cli.py dedup detail_masters/ --threshold 0.85
  python3 meigong/scripts/meigong_cli.py release init --out work/detail/release.json detail_masters/
  python3 meigong/scripts/meigong_cli.py release prep work/detail/release.json
  python3 meigong/scripts/meigong_cli.py release check work/detail/release.json
  python3 meigong/scripts/meigong_cli.py release report work/detail/release.json
  python3 meigong/scripts/meigong_cli.py export detail_masters/ --out delivery/detail --presets taobao_detail_pc
  ```
- **独立盲审**：必附全套 UV 提亮显脏扫描、手机 240px 全套缩图总览与放行记录，逐字逐数字反读校验全部参数。

## 四、高频避坑（Gotchas）

- **全套清一色亮白屏**：从头白到尾毫无视觉呼吸，买家中途跳失；务必在核心工艺或防混屏插入 S4 暗调反差屏。
- **把密集参数表交给生图模型画**：小数点、负号、单位和错行极易出事故！密集表优先直出原厂 PDF 矢量页，或经用户同意采用高分 HTML/SVG 渲染。
- **只审 2K 母图不看 1500px 导出图**：压缩和缩放后细引线、连字符与英文小字可能断线或糊字，导出后必复核实际上传版。
