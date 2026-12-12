# 独立审稿与复检

先像首次购物的人一样，只读最终买家字段和图。写下你认为买到的数量、供电、适配、使用方法、必需条件、最吸引人的一点和仍有的疑虑。再对照事实、证据和定位逐项找偏差。不能把作者自评或脚本无报错当作平台合规证明。

## 站点和字段

查当前目标站 Seller Central 对应类目、商品类型、政策生效日和例外，必要时结合 [Product Type Definitions](https://developer-docs.amazon/sp-api/docs/product-type-definitions-api) 及实际表单验证。记录站点、语言、商品类型、来源、日期和逐字段计量上限，传入 `rules`。区分平台明确限制、写作建议、API 校验和内部偏好。不能核实时写明具体缺口，不用示例上限冒充当前规则。

加拿大非媒体类可从下列页面开始，其他站重新查证。不要把这组数值作为所有站点的程序默认值。

- [标题与 Highlights](https://sellercentral.amazon.ca/help/hub/reference/external/GYTR6SYGFA5E3EQC) 和 [政策变更](https://sellercentral.amazon.ca/help/hub/reference/external/GQHQGBTD7XB7EECN) 列出自 2026-07-27 起的 75 和 125 字符上限，含空格。复核可用性、标题同词重复及例外、禁用符号和促销信息。
- [Search Terms](https://sellercentral.amazon.ca/gp/help/external/G23501) 说明搜索口径为少于 250 字节，忽略空格和标点。若当前适用，去分隔符的最大允许值填 249。同步报告原始 UTF-8 字节数，实际渠道另有原始上限时同时查两者。脚本按 Unicode 标点近似，界面不一致时注明并核对录入器。
- [五点](https://sellercentral.amazon.ca/help/hub/reference/external/GX5L8BF8GLMML6CX)、[详情页](https://sellercentral.amazon.ca/help/hub/reference/external/G200390640)、[A+](https://sellercentral.amazon.ca/help/hub/reference/external/GGW8U76SSNTRTBX7) 依商品类型检查条数、字符、格式、证据及具体模块限制。查夸大比较、未经证实的安全或医疗功效、保修与退款、评论引述、站外链接及联系信息。
- [主图要求](https://sellercentral.amazon.ca/help/hub/reference/external/G1881) 只检查指定为主图的原图。检查清晰度、像素、白底、主体占比与裁切、额外道具、叠字、水印、套装和变体。截图不足以测量时标“待提供原图”。图和文案有冲突时列清具体差异。

## 检查销售表达

逐句区分事实、合理体验、隐含承诺和无依据的联想。保留有产品支撑的氛围和操作收益。查亮度与续航条件是否互换、单件与整套是否混用、免接线是否被读成免打孔、配件与充电方式是否对应。与竞品比较要查实际可比性、依据与政策。核查最想购买和最可能误购的理由是否足够靠前。合并同义重复，保留自然的品类名和必要条件。

对照词库逐个复核原词、登记变体、语义表达和未覆盖。检查合并对象是否真是同一个需求。脚本只能确认文字，不能识别否定句、词义、所有拼写变体、品牌侵权或多语言分词。含有关键词却描述不兼容或不支持时，不能据此判为有效卖点。后台复核切词后含义和未登记词的来源。

## 验收

运行交付指南中的审核命令。修复可解决的问题后重跑，复核实际文案与模板中位置，判定剩余风险。脚本输入不完整、审核未做、规则未核或灰区仍未解决时只标待复核。逐项报告影响发布的错误、缺证声明和可选改善。每次事实、SKU、字段、规则或关键词调整后重新审阅，不沿用旧通过状态。

文案状态、主图状态、商品资料齐全度、平台预检分别记录。用户明确要求时才按权限使用 [VALIDATION_PREVIEW](https://developer-docs.amazon/sp-api/docs/preview-errors-before-creating-a-listing)，记录针对哪个 SKU、字段和时间的实际结果。预检不保证通过正式发布审核。仅在用户授权相应上架操作时才可提交正式修改。
