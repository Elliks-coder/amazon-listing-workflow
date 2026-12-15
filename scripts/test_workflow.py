"""Offline regression tests. Synthetic inputs only. Run with Python -B."""
import base64
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from openpyxl import load_workbook
from audit_listing import audit, measures
from review_data import prepare
from research_check import reconcile
from render_review_delivery import build


def row(term, status="保留·前台", **other):
    return dict(keyword=term, type="核心词", status=status, intent="外形",
                reason="模拟选择", evidence="测试资料", **other)


def sample():
    return {
        "meta": dict(sku="A", marketplace="Amazon.ca", listing_language="加拿大英语",
                     product_type="测试品类", analyzed_asins=1, data_window="模拟", data_note="测试数据"),
        "strategy": dict(insights=["测试"], positioning="测试", decisions=["测试"]),
        "specs": {"duration": {"value": "15", "source": "测试", "sku": "A"}},
        "listing": dict(title="Amber Table Lamps", item_highlights="Two settings",
                        bullet_points=["Soft light", "Glass shade", "Push button", "Two lamps",
                                       "Up to {{spec.duration}} hours at low brightness"],
                        description="Turn the lamp on with one touch", search_terms="desk",
                        seller_review_fields=[dict(label="库存", value=0)]),
        "rules": dict(checked_on="模拟", sources=["测试规则"],
                      limits={"title": {"characters": 80}, "item_highlights": {"characters": 120},
                              "bullet_points": {"characters": 200}, "description": {"characters": 300},
                              "search_terms": {"non_separator_utf8_bytes": 10}}),
        "competitors": [{"asin": "SAMPLE"}],
        "keywords": [row("table lamps"), row("desk", "保留·后台")],
        "top3": ["table lamps"]
    }


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.d = sample()

    def types(self):
        return {item["type"] for item in audit(self.d)["issues"]}

    def test_required(self):
        self.assertIn("missing_field", {i["type"] for i in audit({"fields": {"title": "Lamp"}})["issues"]})
        self.d["listing"]["bullet_points"].pop()
        self.assertIn("bullet_count", self.types())

    def test_placeholder(self):
        self.d["listing"]["aplus"] = {"hero": {"headline": "[待补：规格]"}}
        self.assertIn("placeholder", self.types())

    def test_legacy_name_and_clashes(self):
        listing = self.d["listing"]
        listing["backend_search_terms"] = "lamp lamp lamp lamp"
        with self.assertRaises(ValueError):
            audit(self.d)
        del listing["search_terms"]
        self.assertTrue({"over_limit", "repeated_search_term", "search_term_in_frontend"} <= self.types())

    def test_byte_limit(self):
        self.assertEqual(measures("é—a b")["non_separator_utf8_bytes"], 4)
        self.d["rules"]["limits"]["search_terms"] = {"utf8_bytes": 4}
        self.assertNotIn("over_limit", self.types())
        self.d["listing"]["search_terms"] = "déjà"
        self.assertIn("over_limit", self.types())

    def test_placement_is_measured(self):
        self.d["keywords"] += [row("lantern", "备用"), row("warm", "备用")]
        self.d["top3"] = [{"keyword": k, "coverage": v} for k, v in
                          zip(("table lamps", "lantern", "warm"), ("未覆盖", "已覆盖", "🔴 未覆盖"))]
        report = audit(self.d)
        self.assertEqual(report["phrase_hits"], 1)
        self.assertEqual(report["top3"][1]["coverage"], "未覆盖")

    def test_grammar_variant_and_semantic(self):
        self.d["keywords"] += [
            row("glass shades", variants=["glass shade"]),
            row("single tap", semantic_matches=[dict(field="description", quote="one touch")])]
        self.d["top3"] += ["glass shades", "single tap"]
        result = audit(self.d)
        self.assertEqual([r["coverage"] for r in result["top3"]], ["完整原词", "自然变体", "语义表达"])
        self.assertEqual((result["phrase_hits"], result["first_screen"]), (2, 1))
        self.d["listing"]["description"] = "Changed"
        with self.assertRaises(ValueError):
            audit(self.d)

    def test_bad_placement_and_merge(self):
        self.d["keywords"] += [row("nonexistent"), row("light", "合并"), row("indoor", "保留·后台")]
        self.assertTrue({"placement_mismatch", "bad_merge", "backend_mismatch"} <= self.types())

    def test_structured_attribute(self):
        self.d["listing"]["product_details"] = [dict(label="Placement", value="Desk")]
        self.assertIn("search_term_in_frontend", self.types())

    def test_facts_and_sku(self):
        self.d["listing"]["aplus"] = {"hero": {"headline": "{{spec.duration}} hours"}}
        self.d["specs"]["duration"]["value"] = "30"
        data, _ = prepare(self.d)
        self.assertEqual(data["listing"]["aplus"]["hero"]["headline"], "30 hours")
        self.assertIn("30 hours", data["listing"]["bullet_points"][4])
        self.d["meta"]["sku"] = "B"
        with self.assertRaises(ValueError):
            prepare(self.d)

    def test_old_claim(self):
        self.d["retired_phrases"] = ["15 hours"]
        self.assertIn("retired_phrase", self.types())

    def test_scope_and_blocklist(self):
        self.d["rules"].update(highlights_applicable=False, blocked_terms={"bullet_points": ["glass shade"]})
        self.assertTrue({"inapplicable_field", "blocked_term_match"} <= self.types())
        del self.d["listing"]["item_highlights"]
        del self.d["rules"]["limits"]["item_highlights"]
        self.assertNotIn("missing_field", self.types())

    def test_advice_and_hard_limits_are_independent(self):
        self.d["rules"]["advisory_limits"] = {
            "bullet_points": {"characters": 100}, "bullet_points[2]": {"characters": 120}}
        bullets = self.d["listing"]["bullet_points"]
        bullets[:2] = ["a" * 110, "b" * 110]
        report = audit(self.d)
        self.assertFalse(report["issues"])
        self.assertEqual([v["field"] for v in report["advisories"]], ["bullet_points[1]"])
        self.assertEqual(report["fields"]["bullet_points[2]"]["limits"]["characters"], 200)
        bullets[1] = "b" * 201
        self.assertIn("over_limit", self.types())
        self.d["rules"]["advisory_limits"]["title"] = {"characters": -1}
        with self.assertRaises(ValueError):
            audit(self.d)

    def test_advisory_delivery(self):
        del self.d["rules"]["limits"]["bullet_points"]
        self.d["rules"]["advisory_limits"] = {"bullet_points": {"characters": 22}}
        with TemporaryDirectory() as temp:
            path, out = Path(temp) / "input.json", Path(temp) / "out"
            path.write_text(json.dumps(self.d), encoding="utf8")
            result = build(path, out)
            self.assertIn("待复核", result["status"])
            self.assertTrue(any("五点" in w and "上限" in w for w in result["warnings"]))
            self.assertIn("建议至多 22", (out / "卖家审阅摘要.md").read_text("utf8"))
            self.d["rules"]["limits"]["bullet_points"] = {"characters": 22}
            path.write_text(json.dumps(self.d), encoding="utf8")
            with self.assertRaises(ValueError):
                build(path, out, draft=True)

    def test_verified_only_for_current_input(self):
        self.d["listing"]["product_image_src"] = "image.png"
        report = audit(self.d)
        self.assertIn("待复核", report["status"])
        self.d["review"] = dict(digest=report["digest"], facts_checked=True,
                                copy_checked=True, policy_checked=True)
        self.assertIn("待复核", audit(self.d)["status"])
        self.d["review"]["marketing"] = dict(verdict="通过", quote="one touch",
                                             why="触控减少开关步骤", weakest="补足低亮条件")
        self.assertIn("文案已复核", audit(self.d)["status"])
        self.d["listing"]["title"] += " Set"
        self.assertIn("待复核", audit(self.d)["status"])
        self.assertEqual(audit(self.d)["marketing"]["status"], "待重审")

    def test_editorial_record_requires_real_frontend_evidence(self):
        record = dict(verdict="通过", quote="desk", why="说明价值", weakest="补操作")
        self.d["review"] = dict(marketing=record, digest=audit(self.d)["digest"])
        self.assertEqual(audit(self.d)["marketing"]["status"], "待重审")
        record.update(quote="15 hours", weakest=" ")
        self.assertEqual(audit(self.d)["marketing"]["status"], "待验收")
        record.update(weakest="需补充使用场景", verdict="需修改")
        report = audit(self.d)
        self.assertEqual(report["marketing"]["field"], "五点[5]")
        self.assertEqual(report["marketing"]["status"], "需修改")
        self.assertFalse(report["issues"])
        with TemporaryDirectory() as temp:
            path, out = Path(temp) / "input.json", Path(temp) / "out"
            path.write_text(json.dumps(self.d), encoding="utf8")
            build(path, out)
            self.assertIn(record["weakest"], (out / "卖家审阅摘要.md").read_text("utf8"))
            self.assertNotIn(record["weakest"], (out / "Listing预览.html").read_text("utf8"))

    def test_duplicate_across_title_and_highlights(self):
        self.d["listing"]["item_highlights"] = "Amber table lamps, two settings"
        self.assertTrue(any("amber table lamps" in s for s in audit(self.d)["warnings"]))

    def test_empty_backend_requires_explanation(self):
        self.d["listing"]["search_terms"] = ""
        self.d["keywords"].pop()
        self.assertIn("missing_field", self.types())
        self.d["meta"]["no_backend_reason"] = "相关词均已在前台表达"
        self.assertNotIn("missing_field", self.types())

    def test_delivery(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            path, out = root / "data.json", root / "out"
            self.d["keywords"].append(row("=test()", "剔除"))
            self.d["listing"]["aplus"] = {"hero": {"headline": "Sample Heading"}}
            path.write_text(json.dumps(self.d), encoding="utf8")
            self.assertEqual(len(build(path, out)["files"]), 5)
            page = (out / "Listing预览.html").read_text("utf8")
            self.assertIn("待复核", page)
            self.assertIn("Sample Heading", page)
            self.assertEqual(page.count("<dd>待确认</dd>"), 5)
            self.assertIn("<dd>0</dd>", page)
            self.assertNotIn("{{", page)
            with (out / "关键词原始表.csv").open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
            wb = load_workbook(out / "关键词审阅报告.xlsx")
            ws = wb["关键词库"]
            self.assertEqual([c.value for c in ws[1]], rows[0])
            self.assertEqual(ws.max_row, len(rows))
            self.assertNotEqual(ws["A4"].data_type, "f")
            self.assertTrue(rows[-1][0].startswith("'="))
            self.assertTrue(ws.auto_filter.ref)
            self.assertIn("desk", [r[1].value for r in wb["当前Listing"].rows])
            wb.close()
            self.d["listing"]["bullet_points"] = []
            path.write_text(json.dumps(self.d), encoding="utf8")
            with self.assertRaises(ValueError):
                build(path, out)
            self.assertIn("草稿", build(path, out, draft=True)["status"])
            self.d["listing"]["title"] = "[待补]"
            path.write_text(json.dumps(self.d), encoding="utf8")
            with self.assertRaises(ValueError):
                build(path, out, draft=True)


def research_sample():
    d = sample()
    d["competitors"] = [dict(marketplace=m, asin=a, parent_asin="P", direct=True)
                        for m, a in [("CA", "A"), ("CA", "B"), ("US", "A")]]
    ca = [dict(keyword="Table Lamps", searchVolume=120,
               matchedAsins=[dict(asin="A", trafficShare=0, rank=42), dict(asin="B", trafficShare=0.3)])]
    us = [dict(keyword=k, searchVolume=9999, matchedAsins=[dict(asin="A")])
          for k in ["table  lamps", "desk", "touch", "button"]]
    batches = []
    for site, ids, rows in [("CA", ["A", "B"], ca), ("US", ["A"], us)]:
        info = dict(keywordCount=len(rows), asins=[dict(asin=a, analyzed=True) for a in ids])
        page = dict(summary=info, items=rows, page=dict(cursor=0, hasMore=False, truncated=False),
                    periodStart="2026-01-01", periodEnd="2026-01-30")
        batches.append(dict(marketplace=site, asins=ids, pages=[page]))
    checks = [dict(marketplace="CA", keywords=["desk", "touch"], month="202601",
                   items=[dict(keyword="desk", searchVolume=0)])]
    d["research"] = dict(target="CA", requested=["CA/A", "CA/B", "US/A"], batches=batches, checks=checks)
    d["keywords"] += [row("touch", search_volume=9999), row("button", search_volume=9999)]
    return d


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.d = research_sample()
        self.ca = self.d["research"]["batches"][0]["pages"][0]

    def test_market_metrics_and_provenance(self):
        data, r = prepare(self.d)
        self.assertEqual(len(r["observations"]), 6)
        self.assertEqual([k["search_volume"] for k in data["keywords"]], [120, 0, None, None])
        self.assertEqual(data["keywords"][0]["sample_keys"], ["CA/A", "CA/B", "US/A"])
        self.assertIn("1 个不同父体", r["research_notes"][0])
        self.assertEqual(reconcile(self.d)["terms"]["table lamps"]["local_families"], ["P"])
        self.assertEqual(reconcile(self.d)["terms"]["desk"]["local_families"], [])
        self.assertIn("未返回 1，未查 1", r["research_notes"][-1])
        self.assertIn("0 词有正份额", data["competitors"][0]["research_status"])
        self.assertIn("份额未知", data["competitors"][2]["research_status"])
        self.assertEqual(prepare(self.d)[1]["digest"], r["digest"])

    def test_missing_and_zero_are_separate(self):
        self.d["research"]["requested"].append("CA/D")
        self.d["competitors"].append(dict(asin="C", marketplace="CA"))
        self.ca["items"][0]["matchedAsins"].pop()
        self.ca["summary"]["asins"][0]["analyzed"] = False
        report = reconcile(self.d)
        self.assertEqual(report["analyzed"], 2)
        for message in ["CA/A 未确认", "CA/B 当前结果无词", "CA/C 未反查", "未登记 CA/D"]:
            self.assertTrue(any(message in msg for msg in report["warnings"]))

    def test_pages_and_missing_candidates(self):
        self.ca["page"]["hasMore"] = True
        self.d["keywords"].pop()
        r = audit(self.d)
        self.assertTrue(any("不可称完整" in msg for msg in r["warnings"]))
        self.assertTrue(any("未进入词库 1" in msg for msg in r["warnings"]))
        self.ca["page"]["hasMore"] = False
        self.ca["page"]["cursor"] = 10
        self.assertTrue(any("不可称完整" in w for w in audit(self.d)["warnings"]))

    def test_conflicting_local_batches(self):
        import copy
        extra = copy.deepcopy(self.d["research"]["batches"][0])
        extra["asins"] = ["D"]
        extra["pages"][0]["summary"]["asins"] = [dict(asin="D", analyzed=True)]
        extra["pages"][0]["items"][0].update(searchVolume=320, matchedAsins=[dict(asin="D")])
        self.d["competitors"].append(dict(marketplace="CA", asin="D", parent_asin="Q", direct=True))
        self.d["research"]["batches"].append(extra)
        data, r = prepare(self.d)
        self.assertIsNone(data["keywords"][0]["search_volume"])
        self.assertIn("2 个不同父体", r["research_notes"][0])
        self.d["research"]["batches"].append(extra)
        with self.assertRaises(ValueError):
            reconcile(self.d)

    def test_research_is_not_product_evidence(self):
        del self.d["keywords"][0]["evidence"]
        self.assertIn("table lamps 缺少产品证据", audit(self.d)["warnings"])

    def test_wrong_scope(self):
        self.d["research"]["checks"][0]["marketplace"] = "US"
        with self.assertRaises(ValueError):
            reconcile(self.d)
        self.d["research"]["checks"] = []
        self.ca["items"][0]["matchedAsins"][0]["asin"] = "WRONG"
        with self.assertRaises(ValueError):
            reconcile(self.d)

    def test_unselected_priority_and_tradeoff(self):
        self.d["keywords"].append(row("glass shade", priority="first_screen"))
        r = audit(self.d)
        self.assertIn("五点[2]", r["placement_review"][0])
        self.assertIn(r["placement_review"][0], r["warnings"])
        self.d["keywords"][-1]["defer_reason"] = "首屏优先说明功能"
        r = audit(self.d)
        self.assertIn("首屏优先说明功能", r["placement_review"][0])
        self.assertNotIn(r["placement_review"][0], r["warnings"])

    def test_exact_variant_and_meaning(self):
        self.d["keywords"].extend([row("table lamp", priority="exact_first", variants=["table lamps"]),
                                   row("one tap", priority="front",
                                       semantic_matches=[dict(field="description", quote="one touch")])])
        self.assertEqual(len(audit(self.d)["placement_review"]), 2)
        self.d["keywords"][-2]["priority"] = "first_screen"
        self.assertEqual(len(audit(self.d)["placement_review"]), 1)

    def test_embedded_images_and_observations(self):
        with TemporaryDirectory() as temp:
            path, out = Path(temp) / "input.json", Path(temp) / "out"
            self.d["competitors"][0]["image_file"] = "test.png"
            (path.parent / "test.png").write_bytes(base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="))
            path.write_text(json.dumps(self.d), encoding="utf8")
            build(path, out)
            page = (out / "关键词审阅报告.html").read_text("utf8")
            self.assertIn("data:image/png;base64,", page)
            self.assertIn('data-sample="US/A"', page)
            wb = load_workbook(out / "关键词审阅报告.xlsx")
            self.assertEqual(len(wb["对标产品"]._images), 1)
            self.assertEqual(wb["逐款反查"].max_row, 7)
            wb.close()


if __name__ == "__main__":
    unittest.main()
