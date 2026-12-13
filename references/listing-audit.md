# 事实、站点规则与交付复检

写前只给创作者已核实的硬性要求。完整复检放到营销验收之后。保住最有说服力的句子，发现具体问题只改受影响的部分。

## 站点和字段

查目标站 Seller Central、适用商品类型、政策生效日及例外，必要时核对 [Product Type Definitions](https://developer-docs.amazon/sp-api/docs/product-type-definitions-api) 和实际表单。在 `rules` 里记来源和核对日，区分三种情况。

1. 适用的强制政策、字段硬限制和用户明确要求的上限写入 `limits`。超出须改。不要把已确认的限制降级成建议。
2. 仅有编辑建议或一般性论坛答复时，用 `advisory_limits` 提醒。说明适用范围、超出多少及取舍。不能由一句“建议少于 255”推导所有类目都拦截第 255 个字符。没有确证就保留待核状态。
3. 店铺语气、范文篇幅、内部目标留在写作简报。旧任务复用时重看来源，尤其是此前手填的上限。无依据的数字不作为规则。

加拿大非媒体类可从下列页面开始，其他站重新查证。不要把这组数值作为所有站点的程序默认值。

- [标题与 Highlights](https://sellercentral.amazon.ca/help/hub/reference/external/GYTR6SYGFA5E3EQC) 和 [政策变更](https://sellercentral.amazon.ca/help/hub/reference/external/GQHQGBTD7XB7EECN) 列出自 2026-07-27 起的 75 和 125 字符上限，含空格。复核可用性、标题同词重复及例外、禁用符号和促销信息。
- [Search Terms](https://sellercentral.amazon.ca/gp/help/external/G23501) 说明搜索口径为少于 250 字节，忽略空格和标点。若当前适用，去分隔符的最大允许值填 249。同步报告原始 UTF-8 字节数，实际渠道另有原始上限时同时查两者。脚本按 Unicode 标点近似，界面不一致时注明并核对录入器。
- [五点](https://sellercentral.amazon.ca/help/hub/reference/external/GX5L8BF8GLMML6CX)、[详情页](https://sellercentral.amazon.ca/help/hub/reference/external/G200390640)、[A+](https://sellercentral.amazon.ca/help/hub/reference/external/GGW8U76SSNTRTBX7) 依商品类型检查条数、字符、格式、证据及具体模块限制。查夸大比较、未经证实的安全或医疗功效、保修与退款、评论引述、站外链接及联系信息。
- [主图要求](https://sellercentral.amazon.ca/help/hub/reference/external/G1881) 只检查指定为主图的原图。检查清晰度、像素、白底、主体占比与裁切、额外道具、叠字、水印、套装和变体。截图不足以测量时标“待提供原图”。图和文案有冲突时列清具体差异。

## 只改有问题的地方

逐句对照具体子体和图片，检查单件与整套、续航条件、配件、固定与供电是否一致。可解释的体验和装饰效果可以直接写。遇到过强承诺，保留可成立的结构收益。例如把“绝不会掉”改成“底盘用螺丝固定，不依赖胶贴”。量化对比要有可比条件与证据。修改后复读，确认仍有理由选择这款。

按[关键词策略](keyword-strategy.md)复核实际落位和语境。前台与后台撞词，删后台重复成分，重选增量词并同步词库。若改稿使旧引文失效，更新审阅证据，不要为满足旧记录删掉好句或改回旧稿。

## 验收

运行交付指南中的审核命令。修复可解决的问题后重跑，复核实际文案与模板中位置，判定剩余风险。脚本输入不完整、审核未做、规则未核或灰区仍未解决时只标待复核。逐项报告影响发布的错误、缺证声明和可选改善。每次事实、SKU、字段、规则或关键词调整后重新审阅，不沿用旧通过状态。

文案状态、主图状态、商品资料齐全度、平台预检分别记录。用户明确要求时才按权限使用 [VALIDATION_PREVIEW](https://developer-docs.amazon/sp-api/docs/preview-errors-before-creating-a-listing)，记录针对哪个 SKU、字段和时间的实际结果。预检不保证通过正式发布审核。仅在用户授权相应上架操作时才可提交正式修改。
