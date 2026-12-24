# 美工 Skills V5.2

面向工业品和电商团队的图片与视频制作技能。用真实素材回答购买疑问，保留创意空间，同时把产品事实、交付质量和实际转化分开验证。

## 选择入口

| 要做的事 | 技能 |
| --- | --- |
| 一套商品内容、跨任务协调、验收 | [美工总控](meigong/SKILL.md) |
| 清洁白底、还原材质 | [产品精修](meigong-product-retouch/SKILL.md) |
| 首图探索、轮播卖点与缩略图对比 | [主图设计](meigong-main-image/SKILL.md) |
| 详情叙事、尺寸参数与应用证据 | [详情页](meigong-detail-page/SKILL.md) |
| 防止型号、配件与选项误购 | [SKU 信息卡](meigong-sku-card/SKILL.md) |
| 替换实拍与局部锁定 | [实拍替换](meigong-photo-replacement/SKILL.md) |
| 结构、原理与工作逻辑 | [技术视觉](meigong-technical-visual/SKILL.md) |
| 产品演示、分镜、剪辑与复剪包 | [视频制作](meigong-video/SKILL.md) |

将需要的技能目录完整复制到客户端的技能目录，保留各自的 `SKILL.md` 和子目录。可单装专项，也可用总控配合多个专项。图像生成、视频编辑和发布能力由宿主提供。安装技能不会自动授权付费调用或发布。

## V5.2

- **没有放行记录，不写“通过”。** 参数逐格对照、长宽比实测、UV 检视图、独审原文缺一项即“待验”。见 [放行检查脚本](meigong/scripts/release_check.py)。它只核证据与数字，不替代看图和验收。
- **SKU 卡的体型差异要看得出来。** 长款不画成短款，重画的工程图只标“尺寸示意”。
- **双模型分工。** 方向探索后回到原片做 2K 精化；精化版缩图变差就交已合格的原稿。
- `preferences.md` 与 `brand-playbook.md` 改为模板，请填自己的内容。
- 本版未改视频专项，仍为 V4.5。`meigong/references/` 里的 `result-loop.md` 等是 V4.x 旧文档，保留备查。

## V4.5 视频导演

新增 [购买疑问与关键镜头试验](meigong-video/references/buyer-evidence.md)。同款按用途重排，先验证最难的一幕，再做整片。覆盖工具、配件、内部原理与设备实测，区分制作验收和真实成交。其他技能沿用上一版。

## V4.4 的变化

- [美工总控](meigong/SKILL.md) 把买前疑问对应到实物证据。[主图](meigong-main-image/SKILL.md) 用缩图和遮字试读检查第一眼，[详情页](meigong-detail-page/SKILL.md) 用特写兑现首图承诺。
- [视频导演](meigong-video/SKILL.md) 按真实动作剪辑，让字幕指向证据，给关键接触点留出空间。新增[动感字幕与实拍剪辑示例](meigong-video/references/action-titles.md)，含纯实拍、跨机位调色、静音和带声验收。
- 关键实拍缺失或画面失真时暂停相关制作，指出所缺视角。将用户选中的表达手法写入[风格记录](meigong/references/result-loop.md#风格记录)，保留创意自由，另行核实商品事实和成交效果。

## V4.3 的变化

- 沿用 [V4.2](V4.2_CHANGELOG.md) 的 5S+R 和实拍保护。新流程从购买判断出发，把证据和反例记入 Memo，把可重复方法提炼为 Skill，通过制作、验证、返修的 Loop 交付可验收结果（Result as a Service）。见 [制作与验证](meigong/references/result-loop.md)。
- 让标题、动作和成品都能成为视觉入口。分别评估缩图吸引力、原片保真和误购风险。创意可归档，错误结构不能传给后续产品。
- 新增可独立安装的视频专项，以及图片、套图相似度、视频和直切时间线检查脚本。脚本使用本地文件，不依赖生成服务或账号。

## 快速试用

> 请用产品实拍和操作视频做一张主图及一段方形演示。让第一次接触的买家看懂用途和需另购的附件。自由探索字体与构图，保留原始刻字。给出手机尺寸对照、原片核对结果和仍待验证的事项。

可选工具从仓库根目录运行。需要 Python 3.10+ 和下列依赖，视频另需 PATH 中的 FFmpeg 和 ffprobe。

```sh
python -m pip install "Pillow>=10" "numpy>=1.24"
python meigong/scripts/check_image.py candidate.png --size 1440x1440 --ref source.jpg --side-by-side qa/pair.png
python meigong/scripts/set_dedup.py gallery
python meigong-video/scripts/video_qa.py film.mp4 --out qa --require-audio --check-motion --check-black
python -m unittest discover -s meigong/tests
python -m unittest discover -s meigong-video/tests
```

详见 [图片验收与遮罩规则](meigong/references/qa.md) 和 [视频时间线核对](meigong-video/SKILL.md)。尺寸通过无法证明刻字正确，抽帧与响度报告无法确认全片听感。预测点击吸引力时应明确标注尚未实测转化。
