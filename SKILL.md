---
name: amazon-listing-workflow
description: 根据图片、规格、竞品 ASIN、旧稿或运营数据调研、撰写和优化 Amazon Listing。支持竞品与评论分析、关键词、卖点定位、标题与 Item Highlights、五点、长描述、后台 Search Terms、A+、营销质量独立验收和卖家审阅交付。可单独润色或审查文案的画面感、说服力与产品准确性。
---

# Amazon Listing 工作流程

让合适的买家搜得到、读得懂，也能说出为什么选这款。以当前子体和目标站为准。未指定站点时按 Amazon.ca 加拿大英语起稿并说明假设。卖家审阅用中文。只交付本次需要的内容。

## 选路径

- 调研或重查走第 1–4 步。已有稿件时先对照原稿，再决定是否值得改。只要判断时不动原稿。
- 只写稿或局部润色从第 5 步开始，沿用可核实资料。保护已认可的表达，不重跑无关调研。只审稿走第 7 步。
- 完整任务按下列流程。原始证据、词库和私人资料留在任务目录。每个 SKU 维护一份 `review-package.json`。

## 调研

1. 按[产品资料](references/product-analysis.md)确认商品身份、可兑现的好处和可能导致误购的条件。
2. 按[竞品调研](references/listing-research.md)逐款核对用户指定和补选商品。定下站点、子体、父体和可比范围。入选商品逐款对账，防止只看了商品页却算作已反查。
3. 从[买家反馈](references/customer-insights.md)找出最影响购买的理由或疑虑，验证本品如何回答。
4. 按[关键词策略](references/keyword-strategy.md)分站反查，先汇总原词再分析。检查样本是否足够、有无遗漏，必要时补样。跨站候选回到目标站核验。用[反查核对](references/research-check.md)保留来源和缺口，再选最多三个互补的首屏意图。

## 写作与验收

5. 用[定位](references/positioning.md)压成一段写作简报。只带入已核实的[硬性要求](references/listing-audit.md#站点和字段)、本品事实、买家在意的取舍和精选词组。按需参考用户指定的范文。
6. 按[写作指南](references/listing-writer.md)写前台。优先交代值得买的差别。用买家熟悉的说法，场景只服务具体卖点。写作时不同时填表和做后台去重。
7. 先做[独立营销验收](references/marketing-review.md)，再做[事实与规则复核](references/listing-audit.md)。反查高价值词的实际位置，包括未进 Top 3 的词。读着别扭就换位置或留作备用。补后台词后运行[审核程序](scripts/audit_listing.py)。
8. 按[交付格式](references/review-delivery-format.md)用[渲染程序](scripts/render_review_delivery.py)核对预览、可筛选词库与卖家简报，提供可复制文案。改稿后同步受影响的词位和交付文件。平台预检与正式发布分别按明确授权执行。
