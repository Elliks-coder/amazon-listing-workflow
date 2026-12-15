# Listing 审阅交付格式

## 固定交付包

完整流程结束后，使用 `scripts/render_review_delivery.py` 生成同一套交付包：

- `关键词审阅报告.html`：展示对标产品、Top 3 落位和完整关键词库。关键词表必须同时支持自由搜索、按“关键词类型（Keyword Type）”筛选、按“处理状态”筛选，并实时显示匹配数量。
- `关键词原始表.csv`：保留全部原始词、筛词结果和证据，首行字段使用中文。
- `关键词审阅报告.xlsx`：工作表和字段名使用中文；“关键词库”工作表开启筛选，“关键词类型”列可直接筛选。
- `Listing预览.html`：沿用 Amazon 商品详情页的信息顺序，展示买家会看到的目标站语言文案；卖家审核、数据口径、待确认信息使用中文。
- `卖家审阅摘要.md`：记录定位和买家证据、取舍、Top 3、后台词、字段实测及待确认项。

买家可见的标题、Item Highlights、五点和描述按目标站语言输出。卖家审阅字段固定用中文，不能为了页面完整而虚构售价、库存、配送、品牌、卖家或退货政策。

## 关键词字段

每个关键词对象使用以下字段。内部 JSON 键保持英文，页面、CSV 和 Excel 的显示名使用右侧中文。

| JSON 键 | 中文显示名 | 说明 |
|---|---|---|
| `keyword` | 关键词 | 保留原始搜索词 |
| `type` | 关键词类型 | 仅用“大词”“核心词”“长尾精准词” |
| `intent` | 搜索意图 | 品类、功能、规格、场景或其他明确意图 |
| `status` | 处理状态 | 如“保留·前台”“保留·后台”“备用”“观察”“合并”“暂缓”“剔除” |
| `search_volume` | 月搜索量估算 | 保留数据源口径；缺失用 null，保留真实 0 |
| `traffic_share` | 流量份额 | 原始小数，不把空值当 0 |
| `purchase_rate` | 购买率 | 原始小数，不把空值当 0 |
| `products` | 商品数 | 数据源返回值 |
| `title_density` | 标题密度 | 数据源返回值 |
| `best_rank` | 最佳自然排名 | 多 ASIN 命中时记录最佳值 |
| `traffic_types` | 流量类型 | 自然、广告等来源 |
| `matched_asins` | 命中ASIN | 用逗号分隔 |
| `placement` | 实际使用位置 | 标题、Item Highlights、五点、描述、后台或未使用 |
| `evidence` | 产品证据 | 本品资料支持的事实 |
| `reason` | 处理原因 | 保留、合并、暂缓或剔除理由 |

关键词类型必须按搜索意图和商品事实判断，不能用“高流量词”“低流量词”等临时标签替换。相同意图的单复数或近义写法可合并，但原词仍留在完整关键词库中。

## 用同一份数据审核和交付

任务目录与 Skill 目录分开。每个 SKU 保存一份 UTF-8 的 `review-package.json` 和原始证据。每次修改更新此文件，重新生成全部输出，不在输出文件中手改。以下是可运行的虚构短稿，未做竞品调研，不代表目标站规则已经核实，用 `--draft` 生成。

```json
{
  "meta":{"marketplace":"Amazon.ca","listing_language":"加拿大英语","sku":"DEMO","product_type":"收纳","data_window":"无","data_note":"虚构数据，未反查"},
  "specs":{"width":{"value":"45","source":"示例尺寸图","sku":"DEMO"}},
  "retired_phrases":["48 cm wide"],
  "competitors":[],
  "keywords":[
    {"keyword":"shoe rack","type":"大词","intent":"品类","status":"保留·前台","evidence":"双层鞋架","reason":"明确品类，人工候选","priority":"exact_first"},
    {"keyword":"organizer","type":"核心词","intent":"收纳","status":"保留·后台","evidence":"两层收纳","reason":"人工候选，补充同义叫法"}
  ],
  "top3":[{"keyword":"shoe rack","why":"已确认的品类意图"}],
  "strategy":{"positioning":"窄空间鞋架","insights":["示例假设，未取得评论"],"decisions":["先给尺寸"],"visual_notes":["标注实际外宽"]},
  "listing":{"page_lang":"en-CA","title":"Two-Tier Shoe Rack","item_highlights":"{{spec.width}} cm wide, removable trays","bullet_points":["Overall Width: {{spec.width}} cm","Removable Trays: Lift out each tray to empty the grit"],"description":"The raised edges keep grit on the trays and off the floor.","search_terms":"organizer","product_details":[{"label":"Width","value":"{{spec.width}} cm"}],"pending_fields":["待核实层高"]},
  "review":{"image":"待提供原图","attributes":"待补资料","platform":"未执行"}
}
```

- 完整调研按[反查核对](research-check.md)提供 `research` 及 `competitors`。主表展示目标站数据，分站依据与回查状态附在证据栏，Excel 另列逐款反查。旧包只有 `meta.analyzed_asins` 时保留为自报数量，不能当作逐款记录。
- 对标信息可含 role、asin、brand、reason、caveat、title、price、rating、reviews、monthly_sales、sales_scope、bsr、fulfillment、parent_asin、amazon_url、image。链接用 HTTPS。尽可能将核对过的原图保存在任务目录下，用 `image_file` 填相对路径，优先 JPEG 或 PNG，HTML 和 Excel 内嵌。只有外链时标记缺口并实测，绝不拿相似款补图。
- `priority` 在初稿前给重点词设置。Top 3 默认为 `first_screen`（标题或适用亮点的原词或核准变体），需要连续原词用 `exact_first`，正文也可以的用 `front`。其他重点词同样可标。未达到预期时先读原句，保留原稿更好就在 `defer_reason` 记具体取舍，报告仍展示实际位置。
- `specs` 的 value 用字符串，source 记资料位置和条件，sku 可省略以继承本次变体，`*` 仅用于已核实共用项。通过 `{{spec.key}}` 引用，未确认项设 `confirmed: false` 并不引用。`retired_phrases` 登记失效的完整表达和变体，避免把仍有其他用途的孤立数字列入其中。
- `keywords` 每个原词一行，同一原词多来源先汇总。合并行用 `merge_into` 指向保留原词，原因说明共同意图和归并对象。`variants` 只填人工核实的等义表达。`semantic_matches` 如 `[{"field":"bullet_points[1]","quote":"Overall Width"}]`，引文逐字来自该字段。后台词组在「处理原因」说明保留成分和来源。`top3` 引用原词或含 keyword、why 的对象，最多 3 个。位置、命中和实际文案由脚本重算。
- `listing.product_image_src` 优先为相对 JSON 的本地原图，渲染时内嵌。`product_image_alt` 写目标站语言。`seller_review_fields` 是 label、value 对象列表，缺失的六项自动补齐。`aplus` 用模块名映射到 headline、copy 字符串。配图备注放 strategy.visual_notes。`attributes` 是需参与后台去重的附加文本属性。旧键 `backend_search_terms` 可读取，统一写 `search_terms`。确实没有新增词时传空字符串，并在 `meta.no_backend_reason` 写明依据。
- `rules` 记录 `sources`（链接字符串列表）、`checked_on`（核对日期）。按证据配置 `limits`，每项可同时给 characters、utf8_bytes、non_separator_utf8_bytes。`bullet_points` 对每条生效，`bullet_points[1]` 覆盖单条，嵌套字段用 `aplus.hero.headline`。五点按完整交付默认 5 条，类目另有要求时设 `bullet_min` 和 `bullet_max`。不适用亮点时设 `highlights_applicable: false`。可传 `title_repetition` 如 `{"max_occurrences":2,"ignore_words":["the","a","of","with","and","for"]}`。`blocked_terms` 用字段到词组数组的映射，`blocked_characters` 用字段到禁用字符字符串的映射。
- `rules.limits` 只放强制上限。平台编辑建议用同格式的 `rules.advisory_limits`，超出仅记入 `advisories` 和卖家摘要。两者可并存。单条覆盖、计量单位相同。只有建议时，硬限制仍待核实。旧包的 `limits` 保持原义，重用前按来源复核。
- `review.notes` 填审阅发现与改动的中文字符串列表，`listing.pending_fields` 填待确认信息。另列主图、商品资料和预检实际结果。不要把内部备注塞入面向买家的字段。

## 卖家侧的营销验收

按[营销验收](marketing-review.md)读完净稿后，填一条 `review.marketing`。示例中的引文需换成终稿标题、亮点、五点或长描述里实际出现的片段。

```json
{"verdict":"通过","quote":"Lift out each tray to empty the grit","why":"可取出的托盘让清理碎屑更方便。","weakest":"删去不影响选择的摆放建议，保留实际外宽。"}
```

结论填“通过”或“需修改”。若需修改，指出最弱处的具体改法，完成后复读。脚本只核对记录、原句与版本。缺记录、版本过期或引文不符会标待验收或待重审，仍可交付草稿。审核结果只在卖家摘要展示。

## 执行与复查

在 Skill 目录运行，换成实际任务绝对路径。Python 3.10+，渲染 Excel 需要 openpyxl，嵌入竞品图还需要 Pillow。

```bash
python -B -X utf8 scripts/audit_listing.py "<任务目录>/review-package.json"
python -B -X utf8 scripts/render_review_delivery.py "<任务目录>/review-package.json" "<任务目录>/交付"
```

审核退出码 0 表示无阻断项，仍需读营销验收、建议和待核信息。1 表示存在问题，2 表示输入错误。旧的 `fields` 对象仍可单独审稿。

用首轮审核返回的 `digest` 标识当前数据。独立阅读并确认营销短评对应这版后，把它填入 `review.digest`，再运行审核。事实、文案和政策逐项核实后，才能分别设 `review.facts_checked`、`copy_checked`、`policy_checked` 为 true。改稿后清掉旧确认，重新检查受影响的内容。只完成营销验收也能交草稿，不能自动盖章。

渲染命令在生成前复检。短稿追加 `--draft`，只允许条数或字段不足，不放行占位符、超限、重复和错误落位。若本次失败，不能把之前生成的旧目录当本次成果。使用新的输出目录并核对五个文件来自同一版。打开 HTML 确认主图、字段和移动端，联动测试自由搜索、类型和状态筛选、逐款筛选及清空恢复。断网打开确认嵌入的主图可见。对照 CSV、Excel 核对中文表头、行数、空值、筛选、Top 3 和当前 Listing 工作表。最终给出可打开的文件、关键判断与待确认项。
