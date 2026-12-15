"""Reconcile exported keyword pages locally. No credentials or HTTP requests."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import unicodedata


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def reconcile(data):
    """Read current snapshots only. Preserve group boundaries and per-child observations."""
    cfg = data["research"]
    target = cfg["target"].strip().upper()
    if not target:
        raise ValueError("research.target 缺少目标站")
    declared = str(data.get("meta", {}).get("marketplace", "")).strip().upper()
    if len(declared) == 2 and declared.isalpha() and target != declared:
        raise ValueError("调研与商品目标站不一致")
    notes, warnings, terms, samples, seen = [], [], {}, {}, set()
    for comp in data.get("competitors", []):
        key = comp["marketplace"].upper() + "/" + comp["asin"].upper()
        if key in samples:
            raise ValueError("站点子体重复 " + key)
        samples[key] = comp
    for key in sorted(set(k.upper() for k in cfg.get("requested", [])) - samples.keys()):
        warnings.append("指定商品未登记 " + key)

    stats = defaultdict(lambda: {"hits": set(), "positive": set(), "missing": set()})
    for i, batch in enumerate(cfg.get("batches", []), 1):
        site = batch["marketplace"].upper()
        ids = {site + "/" + a.upper() for a in batch["asins"]}
        if seen & ids:
            raise ValueError("同一子体只保留本轮一个批次，历史数据另存 " + str(sorted(seen & ids)))
        seen.update(ids)
        pages = batch["pages"]
        if not ids:
            raise ValueError("批次缺少子体")
        if not pages:
            warnings.append(f"{site} 第 {i} 批缺少响应")
            continue
        counts, flags, found, dates = set(), {}, set(), set()
        cursor, gaps = 0, False
        for j, page in enumerate(pages):
            if (page.get("marketplace") or site).upper() != site:
                raise ValueError("响应站点与批次不符")
            meta = page.get("page", {})
            summary = page.get("summary", {})
            if summary.get("keywordCount") is not None:
                counts.add(summary["keywordCount"])
            dates.add((str(page.get("periodStart") or "")[:10], str(page.get("periodEnd") or "")[:10]))
            for a in summary.get("asins", []):
                key = site + "/" + a["asin"].upper()
                if key in flags and flags[key] != a.get("analyzed"):
                    gaps = True
                flags[key] = a.get("analyzed")
            items = page["items"]
            if meta.get("cursor") != cursor or meta.get("truncated") or meta.get("hasMore") != (j < len(pages)-1):
                gaps = True
            cursor += len(items)
            if meta.get("hasMore") and meta.get("nextCursor", cursor) != cursor:
                gaps = True
            for item in items:
                term = normalize(item["keyword"])
                if not term or term in found:
                    gaps = True
                    continue
                found.add(term)
                record = terms.setdefault(term, {"keyword": item["keyword"], "sources": [], "matches": {}})
                record["sources"].append((site, i, item))
                if not item.get("matchedAsins"):
                    gaps = True
                for hit in item.get("matchedAsins", []):
                    key = site + "/" + hit["asin"].upper()
                    if key not in ids:
                        raise ValueError(f"{key} 非本批当前子体，请分开处理其他变体")
                    if key in record["matches"]:
                        gaps = True
                        continue
                    record["matches"][key] = hit
                    stats[key]["hits"].add(term)
                    share = hit.get("trafficShare")
                    if share is None:
                        stats[key]["missing"].add(term)
                    elif share > 0:
                        stats[key]["positive"].add(term)
        total = next(iter(counts)) if len(counts) == 1 else None
        partial = gaps or total != len(found) or len(dates) != 1 or bool(batch.get("filtered"))
        if any(not start or not end for start, end in dates):
            warnings.append(f"{site} 第 {i} 批缺少数据日期，勿推断时效")
        window = "、".join(a + " 至 " + b if a and b else "日期未提供" for a, b in sorted(dates))
        msg = f"{site} 第 {i} 批 · {window} · 已取 {len(found)} / {total if total is not None else '未知'} 原词"
        if partial:
            warnings.append(msg + "，分页、总数、过滤或日期待核，不可称完整")
        notes.append(msg + ("（部分或待核）" if partial else "（本批取完）"))
        for key in sorted(ids):
            if key not in samples:
                warnings.append("已查商品未列入对标记录 " + key)
                continue
            d = stats[key]
            d["analyzed"] = flags.get(key)
            d["partial"] = partial
            if d["analyzed"] is not True:
                warnings.append(key + " 未确认分析完成")
    analyzed, contributing, families = 0, 0, {}
    for key, comp in samples.items():
        d = stats[key]
        n, pos = len(d["hits"]), len(d["positive"])
        if key not in seen:
            status = "未查"
            warnings.append(f"{key} 未反查 · " + (comp.get("skip_reason") or "需补查或说明原因"))
        elif d.get("analyzed") is not True:
            status = "分析未完成或未确认"
        else:
            analyzed += 1
            status = "部分结果" if d["partial"] else "已分析"
            if not n:
                warnings.append(key + " 当前结果无词，复核收录、变体和补样")
            if n:
                contributing += 1
                if key.startswith(target + "/") and comp.get("direct") is True and comp.get("parent_asin"):
                    families[key] = comp["parent_asin"].upper()
        if n or d.get("analyzed") is True:
            status += f" · {n} 词，{pos} 词有正份额"
            if d["missing"]:
                status += f"，{len(d['missing'])} 词份额未知"
        comp["research_status"] = status
    for term in terms.values():
        term["local_families"] = sorted({families[k] for k in term["matches"] if k in families})
    family_count = len(set(families.values()))
    notes.insert(0, f"共 {len(samples)} 条站点记录，确认分析 {analyzed} 条，其中出词 {contributing} 条。"
                    f"目标站出词的直接竞品中，可确认 {family_count} 个不同父体。")
    if family_count < 3 and not cfg.get("scope_note"):
        warnings.append("目标站独立直接样本较少或父体不明，请补查或说明样本能支持的结论")
    if cfg.get("scope_note"):
        notes.append(cfg["scope_note"])

    local = {k for k, v in terms.items() if any(s == target for s, _, _ in v["sources"])}
    foreign = terms.keys() - local
    checks = {}
    for check in cfg.get("checks", []):
        if check["marketplace"].upper() != target:
            raise ValueError("跨站回查必须使用目标站")
        results = {normalize(x["keyword"]): x for x in check["items"]}
        for word in check["keywords"]:
            k = normalize(word)
            if k in checks:
                raise ValueError("请保留一次可比的目标站回查 " + word)
            checks[k] = (check.get("month") or "月份未返回", results.get(k, {}))
    tested = foreign & checks.keys()
    measured = sum(checks[k][1].get("searchVolume") is not None for k in tested)
    if foreign:
        notes.append(f"外站独有 {len(foreign)} 词。目标站回查 {len(tested)}，有月搜 {measured}，"
                     f"未返回 {len(tested)-measured}，未查 {len(foreign)-len(tested)}。")
        if not tested and not cfg.get("scope_note"):
            warnings.append("外站独有词尚无本地回查，请核对关键候选或说明范围")
    return dict(target=target, analyzed=analyzed, notes=notes, warnings=warnings, terms=terms, checks=checks)


def attach(data, result):
    """Make raw pages authoritative for current metrics, without deriving copy decisions."""
    report = reconcile(data)
    result["warnings"].extend(report["warnings"])
    result["research_notes"] = report["notes"]
    data.setdefault("meta", {})["analyzed_asins"] = report["analyzed"]
    index = {normalize(r["keyword"]): r for r in data.get("keywords", [])}
    missing = report["terms"].keys() - index.keys()
    if missing:
        result["warnings"].append(f"反查原词未进入词库 {len(missing)} 个，包括 " + "、".join(sorted(missing)[:5]))
    fields = {"search_volume": "searchVolume", "purchase_rate": "purchaseRate", "best_rank": "bestRank",
              "traffic_share": "trafficShare", "products": "products", "title_density": "titleDensity",
              "traffic_types": "trafficWordTypes"}
    observations = []
    used = defaultdict(int)
    for k, evidence in report["terms"].items():
        sources, matches = evidence["sources"], evidence["matches"]
        for sample, hit in matches.items():
            observations.append([sample, evidence["keyword"], hit.get("trafficShare"), hit.get("rank"), hit.get("adRank")])
        if k not in index:
            continue
        row = index[k]
        if row.get("status") in ("保留·前台", "保留·后台"):
            for key in matches:
                used[key] += 1
        row["sample_keys"] = sorted(matches)
        row["matched_asins"] = ", ".join(row["sample_keys"])
        local = [raw for site, _, raw in sources if site == report["target"]]
        origin = []
        if local:
            origin.append(f"目标站直接竞品命中已知父体 {len(evidence['local_families'])} 个")
        for site, batch, raw in sources:
            amount = raw.get("searchVolume")
            origin.append(f"{site} 第 {batch} 批月搜 " + ("未返回" if amount is None else str(amount)))
        if not local:
            if k in report["checks"]:
                month, check = report["checks"][k]
                amount = check.get("searchVolume")
                origin.append(f"{report['target']} 回查 {month} 月搜 " + ("未返回" if amount is None else str(amount)))
                local = [check]
            else:
                origin.append("目标站未回查")
        for field, rawkey in fields.items():
            values = [r.get(rawkey) for r in local]
            row[field] = values[0] if values and all(v == values[0] for v in values) else None
        if len(local) > 1:
            row["traffic_share"] = None
            origin.append("分批份额不合并，冲突指标留空")
        if not (row.get("evidence") or "").strip():
            result["warnings"].append(f"{row['keyword']} 缺少产品证据")
        row["evidence"] = " · ".join([row.get("evidence") or "本品依据待补", *origin])
    for comp in data.get("competitors", []):
        key = comp["marketplace"].upper() + "/" + comp["asin"].upper()
        comp["research_status"] += f" · 命中保留词 {used[key]}"
    if report["terms"] and data.get("keywords") and not used:
        result["warnings"].append("本轮反查没有命中保留词，请核对样本与选词依据")
    result["observations"] = observations
    result["research_warnings"] = list(report["warnings"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="核对站点、样本、分页与跨站回查，不请求网络")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    package = json.loads(args.input.read_text("utf-8-sig"))
    report = reconcile(package)
    report["competitors"] = package.get("competitors", [])
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: report[k] for k in ("notes", "warnings")}, ensure_ascii=False))
