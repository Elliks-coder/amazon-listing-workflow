#!/usr/bin/env python3
"""Render the standard Amazon Listing review package from one JSON file."""

from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import mimetypes
import re
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from review_data import prepare, METADATA, label
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


KEYWORD_KEYS = [
    "keyword", "type", "intent", "status", "search_volume", "traffic_share",
    "purchase_rate", "products", "title_density", "best_rank", "traffic_types",
    "matched_asins", "placement", "evidence", "reason",
]

KEYWORD_HEADERS = [
    "关键词", "关键词类型", "搜索意图", "处理状态", "月搜索量估算", "流量份额",
    "购买率", "商品数", "标题密度", "最佳自然排名", "流量类型", "命中ASIN",
    "实际使用位置", "产品证据", "处理原因",
]

COMPETITOR_HEADERS = [
    "对标角色", "ASIN", "品牌", "入选原因", "取舍提醒", "商品标题", "价格",
    "评分", "评论数", "月销量估算", "销量口径", "BSR", "配送方式", "父ASIN",
    "Amazon商品链接", "主图链接",
]


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def replace_tokens(template: str, values: dict[str, str]) -> str:
    return re.sub(r"\{\{([A-Z_0-9]+)\}\}", lambda m: values[m[1]], template)


def link_ok(text):
    if not text:
        return False
    parsed = urlsplit(text)
    return parsed.scheme == "https" and bool(parsed.netloc)


def excel_safe(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def aplus_items(value):
    if isinstance(value, dict):
        if "headline" in value or "copy" in value:
            yield value.get("headline", ""), value.get("copy", "")
        else:
            for item in value.values():
                yield from aplus_items(item)
    elif isinstance(value, list):
        for item in value:
            yield from aplus_items(item)
    elif isinstance(value, str):
        yield "", value


def data_uri(path_value: str, input_dir: Path) -> str:
    if not path_value:
        return ""
    if link_ok(path_value):
        return path_value
    path = Path(path_value)
    if not path.is_absolute():
        path = input_dir / path
    if not path.is_file():
        raise ValueError(f"找不到图片 {path.name}")
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if mime not in ("image/jpeg", "image/png", "image/webp", "image/gif", "image/avif"):
        raise ValueError(f"图片格式不支持 {path.name}")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def competitor_image(item, input_dir):
    name = item.get("image_file")
    if not name:
        return None
    path = (input_dir / name).resolve()
    if path.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        raise ValueError("请提供 JPEG、PNG、WebP 或 GIF 竞品图片")
    if not path.is_relative_to(input_dir.resolve()) or not path.is_file():
        raise ValueError("竞品图须为任务目录内已核实的本地文件")
    return path


def competitor_cards(items: list[dict], input_dir: Path) -> str:
    cards = []
    for item in items:
        meta = "".join(
            f"<span>{esc(text)}</span>" for text in [
                item.get("marketplace"), item.get("asin"), item.get("research_status"),
                item.get("price"),
                f"评分 {item.get('rating')}（{item.get('reviews')}）" if item.get("rating") else "",
                f"月销量估算 {item.get('monthly_sales')}" if item.get("monthly_sales") is not None else "",
            ] if text
        )
        local = competitor_image(item, input_dir)
        src = data_uri(str(local), input_dir) if local else item.get("image")
        image = (f'<img src="{esc(src)}" alt="{esc(item.get("asin"))} 主图">'
                 if local or link_ok(src) else '<div class="missing">暂无可核实主图</div>')
        pick = ""
        if item.get("research_status"):
            sample = item["marketplace"].upper() + "/" + item["asin"].upper()
            pick = f'<button type="button" data-sample="{esc(sample)}">筛选这款的词</button>'
        link = f'<a href="{esc(item.get("amazon_url"))}" target="_blank" rel="noopener">打开 Amazon 商品页</a>' if link_ok(item.get("amazon_url")) else ""
        cards.append(
            '<article class="product-card">' + image + '<div class="product-copy">'
            f'<span class="role">{esc(item.get("role"))}</span><h3>{esc(item.get("title"))}</h3>'
            f'<div class="meta">{meta}</div><p><b>入选原因：</b>{esc(item.get("reason"))}</p>'
            f'<p class="caveat"><b>取舍提醒：</b>{esc(item.get("caveat"))}</p>{link} {pick}</div></article>'
        )
    return "".join(cards) or "<p>本次没有可核验的对标产品。</p>"


def top3_rows(items: list[dict]) -> str:
    return "".join(
        "<tr>" + "".join(f"<td>{esc(item.get(key))}</td>" for key in [
            "keyword", "type", "search_volume", "matched_asins", "field",
            "actual_text", "coverage", "why",
        ]) + "</tr>" for item in items
    )


def render_html(data: dict, assets: Path, output_dir: Path, input_dir: Path) -> None:
    meta = data.get("meta", {})
    competitors = data.get("competitors", [])
    top3 = data.get("top3", [])
    keywords = data.get("keywords", [])
    listing = data.get("listing", {})
    audit = data["audit"]
    analyzed = meta.get("analyzed_asins")
    coverage_label = "反查已分析（含零词）" if "research" in data else "填报已分析（未逐款核验）"
    coverage = f"{analyzed}/{len(competitors)}" if analyzed is not None else "待核实"
    hits = f"{audit['phrase_hits']}/{len(top3)}" if top3 else "未选取"
    summary_cards = "".join([
        f'<div class="stat"><b>{len(competitors)}</b><span>对标站点记录</span></div>',
        f'<div class="stat"><b>{len(keywords)}</b><span>词库收录</span></div>',
        f'<div class="stat"><b>{coverage}</b><span>{coverage_label}</span></div>',
        f'<div class="stat"><b>{hits}</b><span>Top 3 原词或变体</span></div>',
    ])
    keyword_json = json.dumps(keywords, ensure_ascii=False).replace("</", "<\\/")
    review_html = replace_tokens((assets / "keyword-review.html").read_text(encoding="utf-8"), {
        "REPORT_TITLE": esc(meta.get("report_title", "对标产品与关键词审阅报告")),
        "REPORT_SUBTITLE": esc(meta.get("report_subtitle", "")),
        "SUMMARY_CARDS": summary_cards,
        "DATA_NOTE": "<br>".join(esc(x) for x in [meta.get("data_note", "请在交付前补充数据口径。"),
                                                     *audit.get("research_notes", []), *audit.get("research_warnings", [])]),
        "PLACEMENT_REVIEW": "".join(f'<p class="caveat">{esc(x)}</p>' for x in audit["placement_review"]),
        "COMPETITOR_CARDS": competitor_cards(competitors, input_dir),
        "TOP3_NOTE": f'<p>{esc(audit["status"])} · 标题或亮点中命中 {audit["first_screen"]} 项。仅语义表达不计入词组命中。{esc(meta.get("top3_note", ""))}</p>',
        "TOP3_ROWS": top3_rows(top3),
        "KEYWORD_ROWS_JSON": keyword_json,
    })
    (output_dir / "关键词审阅报告.html").write_text(review_html, encoding="utf-8")

    details = listing.get("product_details", [])
    detail_items = "".join(f"<dt>{esc(item.get('label'))}</dt><dd>{esc(item.get('value'))}</dd>" for item in details)
    product_details = f"<dl>{detail_items}</dl>" if detail_items else "<p>暂无已确认的结构化商品信息。</p>"
    supplied = {x["label"]: x.get("value") for x in listing.get("seller_review_fields", [])}
    seller_fields = [{"label": key, "value": "待确认" if supplied.get(key) in (None, "") else supplied[key]}
                     for key in dict.fromkeys([*METADATA, *supplied])]
    seller_html = "".join(f"<dt>{esc(item.get('label'))}</dt><dd>{esc(item.get('value'))}</dd>" for item in seller_fields)
    bullets_html = "".join(f"<li>{esc(bullet)}</li>" for bullet in listing.get("bullet_points", []))
    image_src = data_uri(str(listing.get("product_image_src", "")), input_dir)
    aplus = "".join(f"<h3>{esc(head)}</h3><p>{esc(body)}</p>"
                    for head, body in aplus_items(listing.get("aplus", [])))
    highlight = listing.get("item_highlights")
    picture = (f'<img src="{esc(image_src)}" alt="{esc(listing.get("product_image_alt", ""))}">'
               if image_src else '<p class="review-note">待提供商品原图</p>')
    listing_html = replace_tokens((assets / "listing-preview.html").read_text(encoding="utf-8"), {
        "PAGE_LANG": esc(listing.get("page_lang", "en-CA")),
        "MARKETPLACE_LABEL": esc(meta.get("marketplace", "Amazon.ca")),
        "LISTING_LANGUAGE": esc(meta.get("listing_language", "加拿大英语")),
        "PRODUCT_IMAGE": picture,
        "AUDIT_STATUS": esc(audit["status"]),
        "HIGHLIGHT_BLOCK": (f'<p class="item-highlights"><strong>Item Highlights</strong> · {esc(highlight)}</p>'
                            if highlight else ""),
        "APLUS_BLOCK": (f'<section class="description"><h2>A+ 草稿</h2>{aplus}</section>' if aplus else ""),
        "LISTING_TITLE": esc(listing.get("title", "")),
        "BULLET_POINTS": bullets_html,
        "SELLER_REVIEW_FIELDS": seller_html,
        "PRODUCT_DETAILS": product_details,
        "DESCRIPTION": esc(listing.get("description", "")),
    })
    (output_dir / "Listing预览.html").write_text(listing_html, encoding="utf-8")


def write_csv(keywords: list[dict], output_dir: Path) -> None:
    with (output_dir / "关键词原始表.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(KEYWORD_HEADERS)
        writer.writerows([[excel_safe(item.get(key, "")) for key in KEYWORD_KEYS] for item in keywords])


def write_excel(data: dict, output_dir: Path, input_dir: Path) -> None:
    wb = Workbook()
    meta = data.get("meta", {})
    competitors = data.get("competitors", [])
    top3 = data.get("top3", [])
    keywords = data.get("keywords", [])
    listing = data.get("listing", {})

    overview = wb.active
    overview.title = "概览"
    for row in [
        ("站点", meta.get("marketplace", "")), ("Listing 语言", meta.get("listing_language", "")),
        ("数据窗口", meta.get("data_window", "")), ("入选对标产品数", len(competitors)),
        ("词库收录数", len(keywords)), ("数据说明", meta.get("data_note", "")),
    ]:
        overview.append(row)

    comp_ws = wb.create_sheet("对标产品")
    comp_ws.append(["主图", "站点", "反查结果", *COMPETITOR_HEADERS])
    comp_keys = ["role", "asin", "brand", "reason", "caveat", "title", "price", "rating", "reviews", "monthly_sales", "sales_scope", "bsr", "fulfillment", "parent_asin", "amazon_url", "image"]
    for number, item in enumerate(competitors, 2):
        comp_ws.append(["", item.get("marketplace"), item.get("research_status"),
                        *(item.get(key, "") for key in comp_keys)])
        local = competitor_image(item, input_dir)
        if local:
            from openpyxl.drawing.image import Image
            pic = Image(str(local))
            ratio = min(110 / pic.width, 110 / pic.height)
            pic.width, pic.height = pic.width * ratio, pic.height * ratio
            comp_ws.add_image(pic, f"A{number}")
            comp_ws.row_dimensions[number].height = 96
    audit = data["audit"]
    for note in audit.get("research_notes", []):
        overview.append(["反查范围", note])
    for note in audit.get("research_warnings", []):
        overview.append(["反查待核", note])
    for note in audit["placement_review"]:
        overview.append(["优先词取舍", note])
    if audit.get("observations"):
        obs = wb.create_sheet("逐款反查")
        obs.append(["站点与子体", "原词", "单品流量份额", "自然位", "广告位"])
        for line in audit["observations"]:
            obs.append(line)

    top_ws = wb.create_sheet("Top3落位")
    top_ws.append(["关键词", "关键词类型", "月搜索量估算", "命中ASIN", "实际字段", "实际文案", "覆盖情况", "选择理由"])
    for item in top3:
        top_ws.append([item.get(key, "") for key in ["keyword", "type", "search_volume", "matched_asins", "field", "actual_text", "coverage", "why"]])

    kw_ws = wb.create_sheet("关键词库")
    kw_ws.append(KEYWORD_HEADERS)
    for item in keywords:
        kw_ws.append([item.get(key, "") for key in KEYWORD_KEYS])

    excluded_ws = wb.create_sheet("暂缓与剔除")
    excluded_ws.append(KEYWORD_HEADERS)
    for item in keywords:
        if item.get("status") in {"暂缓", "剔除"}:
            excluded_ws.append([item.get(key, "") for key in KEYWORD_KEYS])

    listing_ws = wb.create_sheet("当前Listing")
    listing_ws.append(["字段", "文案"])
    listing_ws.append(["标题（Title）", listing.get("title", "")])
    listing_ws.append(["标题下亮点（Item Highlights）", listing.get("item_highlights", "")])
    for index, bullet in enumerate(listing.get("bullet_points", []), 1):
        listing_ws.append([f"五点描述 {index}", bullet])
    listing_ws.append(["长描述（Description）", listing.get("description", "")])
    listing_ws.append(["后台搜索词（Search Terms）", listing.get("search_terms", "")])

    for i, (headline, body) in enumerate(aplus_items(listing.get("aplus", [])), 1):
        listing_ws.append([f"A+ {i}", "\n".join(t for t in (headline, body) if t)])
    overview.append(["文案状态", data["audit"]["status"]])
    header_fill = PatternFill("solid", fgColor="232F3E")
    header_font = Font(color="FFFFFF", bold=True)
    for ws in wb.worksheets:
        if ws.max_row:
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
        for row in ws.iter_rows():
            for cell in row:
                if cell.data_type == "f":
                    cell.data_type = "s"
                cell.alignment = Alignment(vertical="top", wrap_text=True)
        for column in range(1, ws.max_column + 1):
            values = [str(ws.cell(row, column).value or "") for row in range(1, min(ws.max_row, 100) + 1)]
            ws.column_dimensions[get_column_letter(column)].width = min(max(max(map(len, values), default=10) + 2, 12), 55)
    comp_ws.column_dimensions["A"].width = 18
    comp_ws.column_dimensions["C"].width = 30
    wb.save(output_dir / "关键词审阅报告.xlsx")



def write_summary(data: dict, output_dir: Path) -> None:
    meta, listing, audit = data["meta"], data["listing"], data["audit"]
    strategy, review = data.get("strategy", {}), data.get("review", {})
    competitors, keywords = data.get("competitors", []), data.get("keywords", [])
    lines = ["# Listing 卖家审阅摘要", "", f"**{audit['status']}**", "",
             f"{meta.get('marketplace', '待确认')} · {meta.get('sku', '待确认')} · {meta.get('product_type', '待确认')}",
             "", f"数据窗口 {meta.get('data_window', '待确认')}。收录 {len(competitors)} 条站点记录，记录 {len(keywords)} 个词。",
             "", meta.get("data_note", "尚无反查数据")]

    def section(title, values):
        lines.extend(["", "## " + title, ""])
        if isinstance(values, str):
            values = [values]
        lines.extend([f"- {v}" for v in values if v] or ["- 待核实"])

    for key, title in (("positioning", "产品定位"), ("insights", "买家需求与证据"),
                       ("decisions", "卖点顺序与取舍"), ("visual_notes", "配图建议")):
        if strategy.get(key) or key != "visual_notes":
            section(title, strategy.get(key, []))
    record = audit["marketing"]
    marketing = [record["status"], record.get("note")]
    if "quote" in record:
        marketing.extend([f'{record["field"]} 原文 · “{record["quote"]}”',
                          "购买理由 · " + record["why"], "最弱处与取舍 · " + record["weakest"]])
    section("营销质量独立验收", marketing)
    if audit.get("research_notes"):
        section("反查范围", audit["research_notes"])
    if audit["placement_review"]:
        section("优先词取舍", audit["placement_review"])
    section("竞品取舍", [f"{i.get('marketplace', '')} {i.get('asin', '')} · {i.get('research_status', '')} · {i.get('role', '')} · {i.get('reason', '')}。{i.get('caveat', '')}"
                      for i in competitors])
    section("优先关键词与实际落位", [
        f"{i['keyword']} ｜ {i['coverage']} ｜ {i['field']} ｜ {i['actual_text']} ｜ {i['why']}"
        for i in data["top3"]])
    lines.extend(["", f"前台原词或变体命中 {audit['phrase_hits']} 项，其中标题或亮点命中 {audit['first_screen']} 项。",
                  "", "## 后台 Search Terms", "", listing.get("search_terms") or meta.get("no_backend_reason", "待核实"),
                  "", "## 字段检查", "", "| 字段 | 字符 | UTF-8 字节 | 去分隔字节 | 强制上限 |",
                  "|---|---:|---:|---:|---|"])
    names = {"characters": "字符", "utf8_bytes": "字节", "non_separator_utf8_bytes": "去分隔字节"}
    for field, counts in audit["fields"].items():
        limits = "，".join(f"{names[key]} {n}" for key, n in counts["limits"].items()) or "未配置"
        lines.append(f"| {label(field)} | {counts['characters']} | {counts['utf8_bytes']} | "
                     f"{counts['non_separator_utf8_bytes']} | {limits} |")
    if audit["advisories"]:
        section("编辑建议（不阻止出稿）", [
            f'{label(item["field"])} · {names[item["metric"]]}实际 {item["actual"]}，'
            f'建议至多 {item["limit"]}，超出 {item["actual"] - item["limit"]}'
            for item in audit["advisories"]])
    rules = data["rules"]
    if data.get("specs"):
        section("规格依据", [
            f"{key} · {fact.get('value', '待确认')} · {fact.get('source', '待核实')}"
            for key, fact in data["specs"].items()
            if fact.get("sku", meta.get("sku")) in ("*", meta.get("sku"))])
    section("规则与核对日 " + rules.get("checked_on", "待核实"), rules.get("sources", []))
    section("复核事项", [*audit["warnings"], *listing.get("pending_fields", []),
                     *review.get("notes", [])] or ["未列出待补事项，仍需查看独立审核状态"])
    section("商品与发布准备", [
        "主图 · " + review.get("image", "待确认"),
        "上架资料 · " + review.get("attributes", "待确认"),
        "平台预检 · " + review.get("platform", "未执行")])
    (output_dir / "卖家审阅摘要.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build(source: Path, output: Path, draft=False):
    raw = json.loads(source.read_text(encoding="utf-8-sig"))
    if "listing" not in raw:
        raise ValueError("交付使用 listing 数据包。旧版 fields 只供单独审核")
    data, audit = prepare(raw)
    allowed = {"missing_field", "bullet_count"} if draft else set()
    blockers = [i for i in audit["issues"] if i["type"] not in allowed]
    if blockers:
        raise ValueError("请修正后再生成 " + json.dumps(blockers, ensure_ascii=False))
    if draft:
        if any(i["type"] == "bullet_count" and i["actual"] > i["max"] for i in audit["issues"]):
            raise ValueError("草稿也不能超过已配置条数上限")
        audit["status"] = "草稿 · 待复核"
        for item in audit["issues"]:
            audit["warnings"].append("未完成 " + label(item["field"]))
    assets = Path(__file__).resolve().parent.parent / "assets" / "review-template"
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as work:
        tmp = Path(work)
        render_html(data, assets, tmp, source.parent)
        write_csv(data.get("keywords", []), tmp)
        write_excel(data, tmp, source.parent)
        write_summary(data, tmp)
        files = sorted(f.name for f in tmp.iterdir())
        for name in files:
            try:
                (tmp / name).replace(output / name)
            except OSError as exc:
                if getattr(exc, "winerror", None) != 650:
                    raise
                # Some sandboxed Windows temp volumes cannot rename across folders.
                shutil.copyfile(tmp / name, output / name)
    return {"output": str(output), "files": files, "status": audit["status"], "warnings": audit["warnings"]}


def main() -> None:
    parser = argparse.ArgumentParser(description="生成标准 Listing 审阅交付包")
    parser.add_argument("input", type=Path, help="审阅数据 JSON")
    parser.add_argument("output", type=Path, help="输出目录")
    parser.add_argument("--draft", action="store_true", help="允许字段缺失或条目不全的草稿")
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.input, args.output, args.draft), ensure_ascii=False))
    except (KeyError, AttributeError, ValueError, TypeError, OSError) as exc:
        parser.exit(2, f"交付未完成 {exc}\n")


if __name__ == "__main__":
    main()
