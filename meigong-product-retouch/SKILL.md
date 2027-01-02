---
name: meigong-product-retouch
description: 工业品、制冷配件与电商商品广告级 2K 棚拍纯白底母图精修专项。聚焦去污去油、还原真实金属微哑光拉丝与干爽黑件肌理、生成自然物理接触影、自动化外缘纯白纯度与不透明实底核验。不负责带标题营销主图（交 meigong-main-image）或局部主体替换（交 meigong-photo-replacement）。
license: MIT
compatibility: Requires `meigong` core skill (auto-installed by scripts/install.py) for CLI QA checks (`check`, `macro`), Python 3.10+, and Pillow>=10.0.0.
metadata:
  author: tiaotiaoba
  version: "6.1.0"
  suite: meigong
  category: retouch
---

# 广告级纯白底母图精修专项 V6.1.0

> 本专项依赖 `meigong` 核心工具包（`scripts/install.py` 安装时默认自动连带安装）；共用参考见 `<skills_dir>/meigong/references/engine-routing.md`、`prompt-architecture.md`、`qa-and-redteam.md`。
> **命令行约定**：已执行 `pip install -e .` 时直接用 `meigong-qa`，否则从工作目录运行 `python3 <skills_dir>/meigong/scripts/meigong_cli.py`。

## 一、通道与输出标准

```text
Progress Checklist:
- [ ] Step 1 实拍体检：确认多面工业品具备 ≥3 清晰视角与铭牌原片，缺关键视角立即停在索料
- [ ] Step 2 写材质分区 Identity Lock + 原生刻字保护句，用正向棚拍布光表述（禁否定词陷阱）
- [ ] Step 3 Precision 引擎原生 2K 棚拍重打光（严禁用概念引擎重绘白底、禁粗糙抠图+假椭圆影）
- [ ] Step 4 跑白底纯度/不透明实底/占幅检验 + UV（亮度×1.55 + 对比度×1.35）+ 400% 微距盲审 → 2048×2048 无损 PNG
```

- **唯一主力通道**：写实工业品纯白底母图首选 **Precision 引擎原生 2K 棚拍重打光**（先检查当前宿主已连接的最高保真图生图工具；可选自定义网关如 Gemini Nano-Banana 3 `2K` 仅作配置示例）。**严禁用概念探索引擎重绘写实白底母图，严禁退回本地粗糙抠图 + 人工椭圆阴影**。
- **默认交付规格**：**`2048×2048`** **不透明**无损 PNG，外缘 `#FFFFFF` 纯白收口，保留柔和自然多层物理接触影；同批统一白度、光向与主体视觉体量。平台要求绝对无影白底时单另导出，保留棚拍母图。

## 二、材质与结构保真红线

1. **真实工业肌理（拒绝塑料磨皮）**：
   - **紫铜 / 黄铜**：去氧化斑、划痕与手写笔印，保留自然微哑光金属拉丝、真实银焊口与铸造暗部（严禁电镀镜面化或 3D 假亮金）。
   - **黑塑料 / 尼龙 / 黑氧化铝**：锁死**干爽细喷砂哑光**（零湿塑料油光、零白灰噪点颗粒）。
   - **拉丝不锈钢 / 铝合金**：干净渐变高光，去指纹油渍同时保留激光刻字清晰度。
2. **自然接触影与线缆出画**：由顶部大面积柔光箱规律生成浅淡中性物理接地影；默认保全轮廓与线缆，仅已授权出画的外伸线缆自然齐边出画，杜绝画布内半空截断。
3. **清杂不改结构**：按要求去除防尘蓝帽、半透明塑料塞与灰尘毛絮；严禁增删螺丝、孔位、端子、堵头或改变扩口/直口与螺纹牙型。
4. **原生刻字保护与止损**：提示词要求“纯白无文字背景”时，**必须附带原生刻字保护句**（保留原物铭牌、压印刻度与激光刻字；原本空白的壳体严禁自行加字）。极细铭牌连败 2 轮停止重绘，仅在已授权、同款同视角且可精确配准时采用高像素原件局部校准，否则标“待验”。

## 三、自动化白底检验与双轨盲审

```bash
# 外缘纯白纯度（RGB>=250）、不透明实底拦截、四角收口、三通道主体占幅与 UV 检视图一键检查
python3 <skills_dir>/meigong/scripts/meigong_cli.py check master_2k.png --size 2048x2048 --white-bg --fill-range 0.55:0.90 --uv-out qa/uv.jpg
python3 <skills_dir>/meigong/scripts/meigong_cli.py macro master_2k.png --ref source.jpg --out qa/macro.png
```

- **独立盲审**（调用只读 Goldfish 盲审代理 `meigong-redteam-reviewer`）：核验白底边缘零灰边白晕、非透明底冒充、接触影柔和自然、400% 放大核对阀杆倒角/内外牙牙数/箭头/铭牌逐字与长宽比无漂移。
- **跨机同步门禁**：仅纯白**无叠加文字** 2K 母图定稿并获明确共享授权后才可同步，严禁混入加字主图或详情长图。

## 四、高频避坑（Gotchas）

- **在提示词写“不要阴影/去黑影”**：容易触发脏灰边缘或反效果重影；改写为“顶部大面积柔光箱与两侧柔和补光，底部仅留浅淡中性自然接触影，四边纯白 #FFFFFF”。
- **透明通道 PNG 冒充纯白底**：背景擦除器导出的 `(255,255,255,0)` 透明图看似纯白，上传后可能渲染成黑底！必须跑 `--white-bg`（自动拦截 `alpha < 255` 透明像素）与 UV（亮度×1.55 + 对比度×1.35）检视。
- **隐藏面单图脑补**：只有正面照片却要求精修斜 45° 立体视角，模型必瞎编背面接口；缺视角必须先停在索料。
