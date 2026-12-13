"""Offline regression tests. Synthetic inputs only. Run with Python -B."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from openpyxl import load_workbook
from audit_listing import audit, measures
from review_data import prepare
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


if __name__ == "__main__":
    unittest.main()
