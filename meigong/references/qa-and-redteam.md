# 双轨终审、放行门禁与诚实交付（QA & Red-Team V6.0）

> **何时加载**：每次成图终审、局部返修复审、全套跨图核对、生成放行记录或交付汇总前必须读取。

## 一、核心原则

1. **事实一票否决**：真实性/结构文字、审美张力、线上实测转化三层严格隔离，绝不用高审美分抵销结构错、参数错或件数错。
2. **无放行记录，不写“通过”**：缺参数逐格对照、比例实测、UV 检视图、独审原文四样证据中任意一项，结论一律标「待验」。图改过即重跑核验，旧审自动失效。
3. **独立一次性盲审**：终审与返修复审**必须启用全新、独立、无制作上下文的盲审代理（或独立审图会话）**，保持同级主力视觉能力（严禁复用制作代理，严禁降级轻量小模型）。

## 二、双档分流与四道硬闸门（任一命中即 FAIL 退回）

- **快审档（定调探索 & 单张返修）**：跑 `meigong_cli.py board --out review/board.jpg "旧版=..." "方案A=..." "方案B=..."`（0.5 秒出大图 + 240px 手机缩图对比板），由独立审图员 30 秒返回 ≤10 行红线快筛直交选版，不走全套重表单。
- **终稿上架档（定稿上架前跑 1 次）**：跑全套 `release init → prep → check → report`（局部返修走 `release revise` 自动复用未改图证据）。

先找最重 **3 处硬伤**（不凑数），任一闸门命中即 **FAIL 退回重建**：

| 闸门 | 强制工具与动作 | 一票否决红线 |
| :--- | :--- | :--- |
| **A｜洁净 · 去油 · 2K 清晰** | `release prep`（或 `check --uv-out`）生成 **UV 提亮检视图（×1.55 / ×1.35）** 并排扫脏；白底图另跑 `check --white-bg` | 桌面/背板灰白云团与脏影、黑件白灰颗粒或湿塑料油光、主实拍机身污渍划痕未清净、发糊、白底灰边白晕、复杂图明显比同套单品灰闷 |
| **B｜400% 真机 · 文案 · 件数 · 比例** | `macro` 400% 微距对比板对照原片；`check --side-by-side`；套装逐件点数；`release.json` 实测长宽像素比与 `scale_group` | 畸变、孔位/接口/正反面/牙型错、刻字翻向或乱码、品牌标变形、边缘切头、线缆悬空截断、重复或增减配件、空白面乱加字、长款画短、引线指错 |
| **C｜事实与文图一致** | 成图反读逐数对回厂家原页与 `Fact Sheet`；核查无原厂画册截图生贴 | 参数与实拍/原厂资料矛盾、**文图不符**（文案提滤网/刻度但画面不可见）、**生贴原厂参数页截图**未按本套设计重做 |
| **D｜整套统一与反拼贴** | 整套横排检查字体家族、光向、色温与材质质感 | **整套字体割裂**、**画风/光色混装**、**硬抠悬浮或色块拼贴廉价感** |

## 三、标准化机械 + 视觉验收流水线

```bash
# Step 1: 单图机械、白底、像素锁与并排对比
python3 meigong/scripts/meigong_cli.py check candidate.png --size 1440x1440 --ref source.jpg --side-by-side qa/pair.png
# 白底母图加 --white-bg --fill-range 0.55:0.90；锁像素局改加 --like base.png --lock-mask mask.png（必为无损 PNG）

# Step 2: 400% 微距对比板 + 平台安全区遮挡检查
python3 meigong/scripts/meigong_cli.py macro candidate.png --ref source.jpg --out qa/macro.png
python3 meigong/scripts/meigong_cli.py safe-zone candidate.png --platform taobao --out qa/safe.png

# Step 3: 套图查重（同模板 SKU 卡可加 --crop-center 0.65 只比主体区）+ 手机 160/240px 匿名盲排（支持 1:1 与 3:4）
python3 meigong/scripts/meigong_cli.py dedup gallery/ --threshold 0.85
python3 meigong/scripts/meigong_cli.py blind --row old.png a.png b.png --out review/mobile-01

# Step 4: 哈希绑定放行门禁 + 交互式 HTML 验收看板（可点选审批导出 decisions.json）
python3 meigong/scripts/meigong_cli.py release init --out work/task/release.json gallery/
# 填入 params / ratio / review 后运行：
python3 meigong/scripts/meigong_cli.py release prep work/task/release.json
python3 meigong/scripts/meigong_cli.py release check work/task/release.json
python3 meigong/scripts/meigong_cli.py release report work/task/release.json

# 局部返修（不覆盖旧清单，未改且哈希一致的图自动复用证据与独审结论）：
python3 meigong/scripts/meigong_cli.py release revise --prev work/task/release.json --out work/task/release-r2.json --reason "修主图刻字" --replace old.png=new.png
```

> 工具只验证证据是否齐全、哈希是否一致、数字和比例是否在容差内，**不替代独立看图和店主验收**。

## 四、跨图核对与缩图双问

1. **先从成图反读，再对原件**：逐屏读出商品名、型号后缀、数值、比较符、单位、条件、件数与角落/页脚英文小字，拦截擅增的认证、工艺或安全承诺。原件冲突时标待核，不按多数票猜测。
2. **沿最易误购 SKU 反查全套**：若某一款无侧口，封面写“全系三通”即失败。多图并排排查“一图换字”、邻屏重复与旧版残留。
3. **沿引线双向核对**：从文字追到箭尖，再遮字从落点反认部件；1500px PC 缩版与 160/240px 手机缩图必须复查小字与指向。
4. **缩图双问（160px / 240px）与替换试验**：
   - **识别问**：第一眼能否说准品类与完整型号后缀？遮住文字后实物是否仍能支撑核心主张？
   - **记忆与误读问**：移开图后记得哪处实物特征？会不会误读配置（双型号误认一单两台、另购电钻误认随附）？
   - **替换试验**：把本品换成邻近品类，若版式与字位完全不用动，退回重构图文共生关系。

## 五、商业审美参考分（双轨零 veto 后才打分）

权重 100 分：**真实性 20 · 第一眼 15 · 构图 15 · 卖点 15 · 光影 10 · 字体 10 · 创意 10 · 手机 5**。每维按 1–10 分评且 **每维 ≥7**；总分 **85 起可提审**，**90 优秀**，**95 标杆候选**。

独立盲审固定 5–8 行输出模板：
`结论（PASS/FAIL/待验）｜闸门A 洁净/去油/清晰｜闸门B 结构/文案/件数/比例｜最重硬伤与位置｜跨图核对范围和例外｜缩图双问｜商业分｜1 句下一步指令`

## 六、诚实交付与三层留痕

- **禁用夸大词**：“100%还原”“完全一致”“真机还原”“零差异”“一模一样”。
- 交付说明按 `assets/templates/delivery-note.md` 填写，明确区分 **已核对 / 未核对或有差异 / 通道与性质**。
- **三层分开记录**：视觉盲审定稿 ≠ 用户选版确认 ≠ 线上同口径实测转化；无同流量周期真实业务数据，严禁宣称点击或转化提升。
