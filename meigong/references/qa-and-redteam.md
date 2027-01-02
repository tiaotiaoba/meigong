# 双轨终审、放行门禁与诚实交付（QA & Red-Team V6.1.0）

> **何时加载**：每次成图终审、局部返修复审、全套跨图核对、生成放行记录或交付汇总前必须读取。

## 一、核心原则

1. **事实一票否决**：真实性/结构文字/SI 单位、审美张力、线上实测转化三层严格隔离，绝不用高审美分抵销结构错、单位错或件数错。
2. **无放行记录，不写“通过”**：缺参数逐格对照、比例实测、UV 检视图、独审原文四样证据中任意一项，结论一律标「待验」。图改过即重跑核验，旧审自动失效。
3. **结构化 Goldfish 只读盲审**：终审与返修复审**必须启用全新只读零上下文盲审代理**（仓库内置定义：[`agents/meigong-redteam-reviewer.md`](../../agents/meigong-redteam-reviewer.md) 及 Claude Code 适配器 `.claude-plugin/agents/meigong-redteam-reviewer.md`，保持 `model: inherit`，严禁复用制作会话）。

## 二、双轨一票否决（Gate A × Gate B）

先找最重 **3 处硬伤**（不凑数），任一轨命中硬伤即 **FAIL 退回重建**：

| 轨道 | 强制工具与动作 | 一票否决红线 |
| :--- | :--- | :--- |
| **闸门 A｜洁净 · 去油 · 2K 清晰** | 跑 `release prep`（或 `check --uv-out`）生成 **UV 提亮检视图（亮度×1.55 + 对比度×1.35）** 与同套最洁净单品图并排扫描；白底图另跑 `check --white-bg` | 桌面/背板灰白云团与彩污脏影、黑件白灰颗粒或湿塑料油光、金属指纹油渍、页脚串灰、实拍格发糊、白底灰边白晕、**透明通道冒充纯白底**、复杂图明显比同套单品更灰更闷 |
| **闸门 B｜400% 真机 · 文案 · SI 单位 · 件数 · 比例** | 跑 `macro` 生成 **400% 微距对比板** 对照实拍原件；跑 `check --side-by-side` 并排核对；套装逐件点数；在 `release.json` 实测四元像素坐标与同组 `scale_group` 校验 | 畸变、孔位/接口/正反面/牙型错误、刻字翻向或乱码、品牌标变形、边缘意外切头、线缆悬空截断、重复或增减配件、空白面乱加字、长款画成短款、参数或 SI 词头大小写错误（`mPa ≠ MPa`） |

## 三、标准化机械 + 两段式放行流水线

```bash
# Step 1: 单图机械、白底（含透明通道拦截）、像素锁与并排对比
python3 <skills_dir>/meigong/scripts/meigong_cli.py check candidate.png --size 1440x1440 --ref source.jpg --side-by-side qa/pair.png
# 白底母图加 --white-bg --fill-range 0.55:0.90；锁像素局改加 --like base.png --lock-mask mask.png（必为无损 PNG）

# Step 2: 400% 微距对比板 + 平台安全区遮挡检查（自动按 9:16 / 1:1 切换规则）
python3 <skills_dir>/meigong/scripts/meigong_cli.py macro candidate.png --ref source.jpg --out qa/macro.png
python3 <skills_dir>/meigong/scripts/meigong_cli.py safe-zone candidate.png --platform taobao --out qa/safe.png

# Step 3: 套图查重（同模板 SKU 卡加 --crop-center 0.65 只比主体区）+ 手机 160/240px 匿名盲排（支持 1:1 与 3:4）
python3 <skills_dir>/meigong/scripts/meigong_cli.py dedup gallery/ --threshold 0.85
python3 <skills_dir>/meigong/scripts/meigong_cli.py blind --row old.png a.png b.png --out review/mobile-01

# Step 4: 两段式哈希绑定放行门禁 + 交互式 HTML 验收看板
python3 <skills_dir>/meigong/scripts/meigong_cli.py release init --out work/task/release.json gallery/
python3 <skills_dir>/meigong/scripts/meigong_cli.py release prep work/task/release.json  # 第 1 次 prep：生成 UV 图与 SHA-256
# 填写 release.json：
#   - params[i].source 必须是磁盘上真实存在的文件路径（支持 #页码 锚点）；无参数时填 params_none (>=6 字符)
#   - ratio.length_px / width_px 必须是图片尺寸内的四元线段像素坐标 [x0, y0, x1, y1]；不适用填 ratio_none (>=6 字符)
#   - 同系列填相同 scale_group（极差与中位数双重校验），独立缩放填 scale_note (>=6 字符)
#   - review.report 指向已保存的 Goldfish 盲审原文文件（含完整文件名），review.image_sha256 填入 prep 生成的哈希
python3 <skills_dir>/meigong/scripts/meigong_cli.py release prep work/task/release.json  # 第 2 次 prep：生成比例量线图 measure.jpg
python3 <skills_dir>/meigong/scripts/meigong_cli.py release check work/task/release.json
python3 <skills_dir>/meigong/scripts/meigong_cli.py release report work/task/release.json  # 默认输出 release-dashboard.html
```

> 工具只验证证据是否齐全、哈希是否一致、数字/SI 单位词头和比例是否在容差内，**不替代独立看图和店主验收**。

## 四、跨图核对与缩图双问

1. **先从成图反读，再对原件**：逐屏读出商品名、型号后缀、数值、比较符、SI 单位大小写、条件、件数与角落/页脚英文小字，拦截擅增的认证、工艺或安全承诺。原件冲突时标待核，不按多数票猜测。
2. **沿最易误购 SKU 反查全套**：若某一款无侧口，封面写“全系三通”即失败。多图并排排查“一图换字”、邻屏重复与旧版残留。
3. **沿引线双向核对**：从文字追到箭尖，再遮字从落点反认部件；1500px PC 缩版与 160/240px 手机缩图必须复查小字与指向。
4. **缩图双问（160px / 240px）与替换试验**：
   - **识别问**：第一眼能否说准品类与完整型号后缀？遮住文字后实物是否仍能支撑核心主张？
   - **记忆与误读问**：移开图后记得哪处实物特征？会不会误读配置（双型号误认一单两台、另购电钻误认随附）？
   - **替换试验**：把本品换成邻近品类，若版式与字位完全不用动，退回重构图文共生关系。

## 五、商业审美参考分（双轨零 veto 后才打分）

权重 100 分：**真实性 20 · 第一眼 15 · 构图 15 · 卖点 15 · 光影 10 · 字体 10 · 创意 10 · 手机 5**。每维按 1–10 分评且 **每维 ≥7**；总分 **85 起可提审**，**90 优秀**，**95 标杆候选**。输出模板见 [`agents/meigong-redteam-reviewer.md`](../../agents/meigong-redteam-reviewer.md)。

## 六、诚实交付与三层留痕

- **禁用夸大词**：“100%还原”“完全一致”“真机还原”“零差异”“一模一样”。
- 交付说明按 `assets/templates/delivery-note.md` 填写，明确区分 **已核对 / 未核对或有差异 / 通道与性质**。
- **三层分开记录**：视觉盲审定稿 ≠ 用户选版确认 ≠ 线上同口径实测转化；无同流量周期真实业务数据，严禁宣称点击或转化提升。
