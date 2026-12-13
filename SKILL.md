---
name: amazon-listing-workflow
description: 根据图片、规格、竞品 ASIN、旧稿或运营数据调研、撰写和优化 Amazon Listing。支持竞品与评论分析、关键词、卖点定位、标题与 Item Highlights、五点、长描述、后台 Search Terms、A+、营销质量独立验收和卖家审阅交付。可单独润色或审查文案的画面感、说服力与产品准确性。
---

# Amazon Listing 工作流程

让买家认出商品、想象拥有它的好处，并能判断是否合适。沿用用户的站点、语言和具体子体。缺省按 Amazon.ca 加拿大英语起稿并说明假设。买家文案用目标站语言，卖家审阅用中文。

## 按任务取用

只读当前阶段需要的材料。单独写稿或改稿直接从第 5 步开始，复用已核实资料，保留用户认可的其他字段。只审稿走第 7 步，按要求给意见或净稿。局部任务不必补做整套调研和报表。

## 完整流程

1. 用[产品资料](references/product-analysis.md)锁定子体、已知参数和影响下单的缺项。在任务目录维护一份 `review-package.json`，输出和私人素材留在项目中。
2. 按[竞品调研](references/listing-research.md)核实指定 ASIN，展示补选样本与理由，区分直接对标和局部参考。
3. 从[买家反馈](references/customer-insights.md)找出促成购买的瞬间和最影响决定的顾虑，保留证据与样本局限。
4. 按[关键词策略](references/keyword-strategy.md)筛选目标站原词，选出最多三个互补的优先意图。完整词库留待复查。
5. 结合[定位](references/positioning.md)和[站点硬性要求](references/listing-audit.md#站点和字段)，把写稿用得上的信息收成一小段。读取用户或项目指定的同类优秀范文。
6. 用这段资料、范文和 [Writer](references/listing-writer.md) 写前台。先卖好这款产品，给主卖点足够篇幅。此时不填审核表、不分配后台词。
7. 先做[独立营销验收](references/marketing-review.md)，改好最弱处。再做[事实与规则复核](references/listing-audit.md)，局部改动后复读受影响的卖点。前台定稿后补后台、核词位，运行[审核程序](scripts/audit_listing.py)。
8. 遵循[固定交付格式](references/review-delivery-format.md)，用[渲染程序](scripts/render_review_delivery.py)生成并核对预览、可筛选词库和卖家简报，同时提供可复制文案。

跨轮修改从受影响的阶段继续。用户的新信息优先，改稿后更新实际词位和对应交付文件。预检与正式发布分别按用户明确授权执行。
