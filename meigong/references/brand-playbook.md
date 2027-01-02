# 品牌实战库与 `BRAND_DESIGN.md` 双层视觉宪章

本指南定义如何用**双层视觉宪章（`BRAND_DESIGN.md`）**固化品牌视觉语言，避免跨主图、详情页、SKU 卡与视频包装的风格漂移，同时严守工业品实拍真相边界。

## 一、真相与视觉分离（Two-File Separation）

| 文件 | 归属职责 | 是否允许随创意修改 |
| :--- | :--- | :--- |
| **`fact-sheet.md`**（[事实锁定表模板](../assets/templates/fact-sheet.md)） | **商品事实真相**：完整型号后缀、P/N、实拍原件绑定、核准 SI 参数与页码、到手/自备边界 | **严禁创意篡改**（一票否决） |
| **`BRAND_DESIGN.md`**（[双层视觉宪章模板](../assets/templates/BRAND_DESIGN.md)） | **品牌视觉契约**：YAML 规范 Token（色板/字体/组件对比度/认知预算）+ Markdown 设计意图与红线 | **微调保留；仅重设计时经 `diff` 评审替换** |

## 二、标准使用流程（`meigong-qa design`）

1. **初始化品牌宪章**（首次接手新品牌或新产品线）：
   ```bash
   meigong-qa design init work/BRAND_DESIGN.md --brand "品牌名" --platform taobao_tmall
   ```
2. **校验 Token、引用与 WCAG 2.1 对比度**（零 LLM、纯 stdlib 确定性检查）：
   ```bash
   meigong-qa design lint work/BRAND_DESIGN.md
   ```
   - 自动检查：必需字段、合法 `#HEX` 色值、`{colors.xxx}` 引用完整度、组件文字/背景 WCAG 2.1 对比度（`<3.0:1` 报错，`<4.5:1` 告警）、正文与 YAML 色值漂移、`max_info_chunks <= 4` 认知负荷上限。
3. **提取提示词约束块**（在发图与 `lint-prompt` 前注入 `5S+R` 提示词）：
   ```bash
   meigong-qa design prompt-block work/BRAND_DESIGN.md
   ```
   - 输出标准 `DESIGN SYSTEM (REQUIRED)` 块，强制采用 **自然语言色名 + 精确 `#HEX` + 功能角色**，降低生图色偏。
4. **改版回归对比**（整套升级或统一治理前）：
   ```bash
   meigong-qa design diff work/BRAND_DESIGN.v1.md work/BRAND_DESIGN.md
   ```
   - 精确列出 `colors / typography / layout / components` 的增删改，并标记是否存在对比度或结构回归。

## 三、品牌治理三条铁律

1. **The Brief Wins（明确需求优先）**：客户或项目明确锁定的品牌色、材质语言或版式偏好，优先级高于通用审美建议；不得擅自把客户品牌改造成千篇一律的“冷灰杂志风”。
2. **Refinement Preserves; Redesign Replaces（微调保身份，重设换宪章）**：局部优化必须沿用现有 `BRAND_DESIGN.md`；若项目缺少 `BRAND_DESIGN.md`，也不等于可以推翻已有店铺风格——应先盘点既有画面，再提议建档。
3. **严禁跨型号借用实拍或参数**：每个品牌只记经实拍与厂家资料核对过的内容，色板与字体可跨同系列复用，产品结构、接口与参数绝不可跨款借用。
