# 多平台硬规格、安全区与导出预设（Platform Hard Constraints V6.1.0）

> **何时加载**：确定目标平台画幅、安全区、白底合规、文字叠加规则或执行最终多平台批量导出前读取。
> 单一事实来源：`meigong/assets/visual_matrix.json`（`recommend` 与 `safe-zone` 均实时读取该文件，支持 `taobao`/`taobao_tmall`、`tiktok`/`tiktok_shop`/`douyin`、`jd`/`1688`、`shopify`、`xhs` 等统一别名）。

## 一、平台 × 图位硬规格矩阵

| 平台 | 图位 | 默认交付规格 (px) | 比例 | 硬约束与安全区 | 对应导出预设 (`export_pack.py`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **淘宝 / 天猫** | 方形主图 / SKU | `1440×1440`（留 2K 原稿） | `1:1` | 四边留白 `≥6%`，避开左上大促角标与左下/右下标签区 | `taobao_main_1_1` |
| **淘宝 / 天猫** | 竖版主图 | `1440×1920` | `3:4` | 上下留白 `≥6%`，避免主型号被底部标签遮挡 | `taobao_main_3_4` |
| **淘宝 / 天猫** | 详情页母图 | `1752×2336`（或 `1440×2160`） | `3:4` | 相邻两屏必切尺度或证据类型，严禁重复全景 | —（母图） |
| **淘宝 / 天猫** | 详情 PC 高清版 | 宽 `1500px` 等比高清 | 自适应 | 已取消旧 `750px` PC 版；缩版必复核小字与引线 | `taobao_detail_pc` |
| **淘宝 / 天猫** | 详情手机兼容版 | 宽 `750px` 等比 | 自适应 | 仅在店铺明确需要 `750px` 切片时导出 | `taobao_detail_mob` |
| **拼多多** | 方形主图 | `1440×1440`（最低 `800×800`） | `1:1` | 底部 `12%` 避开百亿补贴/价格条，大字直给品类与规格 | `pdd_main` |
| **京东 / 1688** | 工业品主图 / 详情 | `1440×1440` / 详情宽 `1500px` | `1:1` | 突出完整型号、P/N 订货号与原厂参数表，禁盗用品牌标 | `taobao_main_1_1` / `taobao_detail_pc` |
| **Amazon** | Main Image | `2000×2000`（最低 `1000px`） | `1:1` | **100% 纯白 `#FFFFFF` 不透明实底**、产品占幅约 `85%`、**严禁任何叠加文字/徽章/水印**（保留产品本体原生印刷字） | `amazon_main` |
| **Amazon** | Standard / Premium A+ | `970×600` / `1464×600` | 横版 | 允许清晰信息层级与规格对比表，禁诱导性外部链接与价格 | `amazon_aplus_std` / `amazon_aplus_prem` |
| **TikTok Shop / 抖音** | 主图 / 9:16 视频封面 | `1440×1440` / `1080×1920` | `1:1` / `9:16` | **9:16 底部 `35%` 与右侧 `≥64px`（约 `6%`）严禁放关键字/CTA/关键接触点**，顶部留 `10%`；`1:1` 商品图四边留白 `≥6%`；禁二维码与跨平台水印 | `tiktok_vertical` |
| **Shopify / 独立站** | 2K 方形 / 4:5 | `2048×2048` WebP / `1440×1800` | `1:1` / `4:5` | 保留 2K 无损原稿，线上走高质量 WebP，低噪画册感 | `shopify_square` |
| **小红书** | 竖版首图 | `1440×1920` | `3:4` | 上下留白 `≥8%`，底部 `16%` 避开标题与互动栏，去硬广感 | `taobao_main_3_4` |
| **全平台通用** | 2K 棚拍白底母图 | `2048×2048` 无损 PNG | `1:1` | 外缘 `#FFFFFF` 不透明纯白收口 + 柔和自然物理接触影，**无任何叠加字** | `master_white_2k` |

## 二、安全区与白底自动核验命令

```bash
# 1. 白底母图 / Amazon 主图：自动检查不透明实底、外缘纯白纯度、四角收口与三通道主体占幅
python3 <skills_dir>/meigong/scripts/meigong_cli.py check master.png --size 2048x2048 --white-bg --fill-range 0.55:0.90

# 2. 平台角标与遮挡安全区可视化叠加（按画幅自动切换 9:16 与 1:1 规则，不修改原图）
python3 <skills_dir>/meigong/scripts/meigong_cli.py safe-zone candidate.png --platform taobao --out qa/safe-taobao.png
python3 <skills_dir>/meigong/scripts/meigong_cli.py safe-zone cover_9x16.png --platform tiktok --out qa/safe-tiktok.png

# 3. 从 2K 母图派生多平台规范包 + SHA-256 交付清单（透明通道自动合成至 #FFFFFF，防拉伸，不覆盖旧目录）
python3 <skills_dir>/meigong/scripts/meigong_cli.py export masters/ --out delivery/v1 --presets taobao_main_1_1 taobao_detail_pc amazon_main
```

## 三、双店防同质与跨平台防混纪律

- **同款双店**：按各店品牌定调显著拉开光影、构图与字形，但型号后缀、结构、参数与适用条件严格取同一 `Fact Sheet` 依据。
- **缩版必复查**：`2K` 大图通过不等于 `1500px` PC 端或 `750px` 手机端通过；导出后必须复查细引线、小数点、连字符与 `160px / 240px` 缩图辨识度。
- **绝不拉伸套画幅**：比例不同的目标平台（如 `1:1` 转 `3:4` 或 `9:16`）必须重构构图或等比安全留白，严禁横向/纵向拉伸扭曲产品真实长宽比。
