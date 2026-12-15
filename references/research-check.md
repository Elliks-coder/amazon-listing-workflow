# 反查核对

只在需要调研或核查时使用。先记用户指定清单，再建样本表，最后导入实际返回。核对脚本只读本地文件，不会请求接口、自动翻页、补造结果或代替人工筛选。

## 取数

按站点与相同时间窗分组。使用卖家精灵 `keyword.asin.list` 或等价导出时，指定当前子体。保留每页的分析状态、词数、日期、分页标记、原词与命中明细。近 30 天用默认滚动窗口，不传月份。查归档月才用 MONTH。保留 keyword、matchedAsins、searchVolume，按需取 trafficShare、purchaseRate、products、titleDensity、bestRank、trafficWordTypes。仅在用户指定 ABA 时改用相应来源并单独记录口径。按当前工具说明和用户授权确定批次、页数与费用。只有用户明确要求续页、全量、导出或指定条数需要翻页时才续取。沿用原查询条件和返回的 nextCursor。存在截断、筛选或未取完的页时写明范围，不把当前零命中解释成商品没有流量。

若用其他来源，按实有字段映射。缺分析标记、日期、单品命中或分页依据就保留未知，不猜测完成状态。批量结果没有子体明细时按权限补查，不把整组词分摊给每款。

## 本地核对

把以下结构放进任务目录的 `review-package.json`。示例完全虚构，只示范数据接口。正式任务的 `requested` 从用户原始清单独立录入，不能从查询成功名单反推。

```json
{
  "competitors": [
    {"marketplace":"CA","asin":"DEMO1","parent_asin":"FAMILY1","direct":true},
    {"marketplace":"US","asin":"DEMO2","skip_reason":"本次仅核对图片"}
  ],
  "research": {
    "target":"CA","requested":["CA/DEMO1","US/DEMO2"],
    "batches":[{"marketplace":"CA","asins":["DEMO1"],"pages":[{
      "periodStart":"2026-01-01","periodEnd":"2026-01-30",
      "summary":{"keywordCount":1,"asins":[{"asin":"DEMO1","analyzed":true}]},
      "page":{"cursor":0,"hasMore":false,"truncated":false},
      "items":[{"keyword":"shoe rack","searchVolume":100,"matchedAsins":[{"asin":"DEMO1","trafficShare":0.2,"rank":5,"adRank":null}]}]
    }]}],
    "checks":[],"scope_note":"示例只演示单款，不能推断整类需求"
  }
}
```

- `direct` 仅标直接竞品。父体未知留空。指定款未查保留 `skip_reason`。同站子体本轮只入一批，翻页加到原批次的 `pages`。按实际情况写 `filtered: true`。旧批次文件单存。保留原始响应，去掉凭据等无关内容。
- `checks` 每条含 `marketplace`（目标站）、`month`（返回值）、`keywords`（实际请求词）及 `items`（实际结果，含 keyword、searchVolume、purchaseRate 等）。保留未返回词的请求记录，绝不补零或填入外站数据。说明选择回查这些词的理由。
- 运行 `python -B -X utf8 scripts/research_check.py "<任务目录>/review-package.json" "<任务目录>/research-audit.json"`。输出用新文件名。先看 notes、warnings、competitors，再用 terms 建词库。按原词保留 sources 中全部站点、批次与指标和 matches 中逐款证据。local_families 是命中该词且已确认分析完成的目标站直接竞品的已知父体，缺数据的父体不参与计数。检查高份额是否被单一父体、广告或不相符的变体主导。
- 样本不足时按[竞品调研](listing-research.md)补查。程序在可确认的目标站直接出词父体少于三个时提醒。它只是发现集中风险的信号，三个也不保证足够。若品类小、证据已集中或用户限定范围，记录 `scope_note` 与结论边界。报告保留未查与不完整提示。
- 按[关键词策略](keyword-strategy.md)逐词分析。渲染时会重算反查范围、每款命中及命中保留词数。保留词是最终选择的前台或后台词，命中不代表独家贡献。研究员仍需复核相关性。对比历史版本时，旧有词要标批次并保留来源，不能将旧量当本期量。
