"""Normalize one listing package and derive auditable keyword placements."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import re
from research_check import normalize, attach

from audit_listing import FRONTEND_FIELDS, field_texts, measure_fields, phrase_appears, words

TYPES = ("大词", "核心词", "长尾精准词")
STATES = ("保留·前台", "保留·后台", "备用", "观察", "合并", "暂缓", "剔除")
EXACT, VARIANT, SEMANTIC, ABSENT = "完整原词", "自然变体", "语义表达", "未覆盖"
LABELS = {"title": "标题", "item_highlights": "Item Highlights", "bullet_points": "五点",
          "description": "长描述", "search_terms": "后台", "aplus": "A+", "attributes": "属性"}
TOKEN = re.compile(r"\{\{spec\.([a-zA-Z_0-9-]+)}}")
PENDING = re.compile(r"\{\{|\}\}|待补|待确认|待核实|待填写|未提供|\b(?:TBD|TODO|TBC|PLACEHOLDER)\b|\[(?:insert|specify|brand|size)\b", re.I)
METADATA = ("售价", "库存", "配送", "品牌", "卖家", "退货政策")


def label(path):
    return re.sub(r"^[a-z_]+", lambda m: LABELS.get(m[0], m[0]), path)


def canonical(mapping):
    mapped = dict(mapping)
    if "backend_search_terms" in mapped:
        old = mapped.pop("backend_search_terms")
        if "search_terms" in mapped and mapped["search_terms"] != old:
            raise ValueError("search_terms 与旧键 backend_search_terms 不一致")
        mapped["search_terms"] = old
    return mapped


def expand(value, facts, sku):
    def resolve(match):
        key = match[1]
        fact = facts.get(key, {})
        if fact.get("value") is None or not str(fact["value"]).strip() or not fact.get("source"):
            raise ValueError(f"未确认的规格引用 {key}，请删除相关承诺或补证")
        if fact.get("sku", sku) not in ("*", sku) or fact.get("confirmed", True) is not True:
            raise ValueError(f"规格 {key} 未确认或不属于当前 SKU")
        return str(fact["value"])
    if isinstance(value, str):
        return TOKEN.sub(resolve, value)
    if isinstance(value, list):
        return [expand(item, facts, sku) for item in value]
    if isinstance(value, dict):
        return {k: expand(v, facts, sku) for k, v in value.items()}
    return value


def get_fields(listing):
    fields = {key: listing[key] for key in (*FRONTEND_FIELDS, "search_terms") if key in listing}
    for k, value in fields.items():
        if k == "bullet_points":
            if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
                raise ValueError("bullet_points 须为字符串列表")
        elif not isinstance(value, str):
            raise ValueError(f"{k} 须为字符串")
    details = listing.get("product_details", [])
    if not isinstance(details, list) or any(not isinstance(i, dict) or not i.get("label")
                                            or not isinstance(i.get("value"), str) for i in details):
        raise ValueError("product_details 需逐项给出 label 和字符串 value")
    if details or listing.get("attributes"):
        fields["attributes"] = {**listing.get("attributes", {}),
                                **{f"detail_{i}": x["value"] for i, x in enumerate(details, 1)}}
    if "aplus" in listing:
        fields["aplus"] = listing["aplus"]
    return fields


def match_row(row, frontend, backend):
    """Require actual text for every hit. Variants and meaning require explicit evidence."""
    term = row["keyword"]
    hits = []
    variants = row.get("variants", [])
    if not isinstance(variants, list) or any(not isinstance(v, str) or not v.strip() for v in variants):
        raise ValueError(f"{term} 的 variants 需为有效词组列表")
    for kind, phrases in [(EXACT, [term]), (VARIANT, variants)]:
        for phrase in phrases:
            pattern = r"(?<!\w)" + r"\s+".join(map(re.escape, phrase.strip().split())) + r"(?!\w)"
            for key, text in frontend.items():
                found = re.search(pattern, text, re.I)
                if found:
                    hits.append((kind, key, found[0]))
    for item in row.get("semantic_matches", []):
        key, quote = item["field"], item["quote"].strip()
        if not quote or quote not in frontend.get(key, ""):
            raise ValueError(f"{term} 的语义证据与终稿不符，请重新核对 {key}")
        hits.append((SEMANTIC, key, quote))
    backend_tokens = words(backend)
    parts = list(dict.fromkeys(w for w in words(term) if w in backend_tokens))
    if hits:
        kind, field, actual = hits[0]
        place = "、".join(dict.fromkeys(f"{label(k)}（{m}）" for m, k, _ in hits))
    else:
        kind, field, actual, place = ABSENT, "", "", "未使用"
    if parts and row["status"] == "保留·后台":
        backend_place = "后台（原词）" if phrase_appears(backend_tokens, term) else "后台成分 " + " ".join(parts)
        place = place + "、" + backend_place if hits else backend_place
    row["placement"] = place
    return {"coverage": kind, "field": label(field) if field else "未使用", "actual_text": actual,
            "exact_first": any(k in ("title", "item_highlights") and m == EXACT for m, k, _ in hits),
            "first_screen": any(k in ("title", "item_highlights") and m in (EXACT, VARIANT)
                                for m, k, _ in hits)}, bool(parts)


def keyword_report(data, fields, result):
    front = {p: t for k in FRONTEND_FIELDS if k in fields for p, t in field_texts(fields[k], k)}
    backend = fields.get("search_terms", "")
    index, matches, provenance = {}, {}, set()
    for row in data.get("keywords", []):
        term = row["keyword"].strip()
        key = normalize(term)
        if not key or key in index:
            raise ValueError(f"原词为空或重复，请合并同词的来源 {term}")
        index[key] = row
        if row.get("type") not in TYPES or row.get("status") not in STATES:
            raise ValueError(f"{term} 的关键词类型或状态无效")
        for metric in ("traffic_share", "purchase_rate"):
            val = row.get(metric)
            if val is not None and (type(val) not in (float, int) or not 0 <= val <= 1):
                raise ValueError(f"{term} 的 {metric} 需使用 0 到 1 的小数或 null")
        for column in ("matched_asins", "traffic_types"):
            if isinstance(row.get(column), list):
                row[column] = ", ".join(row[column])
        if not all(str(row.get(k) or "").strip() for k in ("reason", "intent", "evidence")):
            result["warnings"].append(f"{term} 缺少意图、产品证据或取舍理由")
        hit, some = match_row(row, front, backend)
        matches[key] = hit
        if row["status"] == "保留·前台" and hit["coverage"] == ABSENT:
            result["issues"].append(dict(type="placement_mismatch", field="keywords", term=term))
        if row["status"] == "保留·后台":
            if not some:
                result["issues"].append(dict(type="backend_mismatch", field="keywords", term=term))
            provenance.update(words(term))
            if hit["coverage"] in (EXACT, VARIANT):
                result["warnings"].append(f"{term} 前台已用，请复核后台去重")
        if row["status"] in ("暂缓", "剔除", "备用", "观察") and hit["coverage"] != ABSENT:
            result["warnings"].append(f"{term} 的实际位置与 {row['status']} 不一致，请判断语境")
    for key, row in index.items():
        if row["status"] == "合并":
            dest = normalize(row.get("merge_into", ""))
            if not dest or dest == key or dest not in index or index[dest]["status"] in ("合并", "剔除", "暂缓"):
                result["issues"].append(dict(field="keywords", type="bad_merge", term=row["keyword"]))
            elif row["intent"] != index[dest]["intent"]:
                result["warnings"].append(f"{row['keyword']} 和 {dest} 意图不同，请检查合并")
    if index:
        missing = sorted(set(words(backend)) - provenance)
        if missing:
            result["warnings"].append("后台词未登记来源 " + " ".join(missing))
    top = []
    selected = set()
    for item in data.get("top3", []):
        key = normalize(item if isinstance(item, str) else item["keyword"])
        if key not in index or key in selected or len(top) >= 3:
            raise ValueError("Top 3 只能选取词库中至多三个不同原词")
        selected.add(key)
        row = index[key]
        hit = matches[key]
        why = (item.get("why") if isinstance(item, dict) else None) or row.get("reason", "")
        if row["status"] in ("剔除", "暂缓", "合并", "保留·后台"):
            result["issues"].append(dict(field="top3", type="ineligible_top", term=key))
        if hit["coverage"] == ABSENT or not why:
            result["warnings"].append(f"优先词 {key} 未落位或缺少理由，请说明具体取舍")
        top.append({**row, **hit, "why": why})
    reviews = []
    for key, row in index.items():
        if key not in selected and not row.get("priority"):
            continue
        hit = matches[key]
        wanted = row.get("priority", "first_screen")
        if wanted not in ("first_screen", "front", "exact_first"):
            raise ValueError("关键词优先级需为 first_screen、exact_first 或 front")
        satisfied = {"exact_first": hit["exact_first"], "first_screen": hit["first_screen"],
                     "front": hit["coverage"] in (EXACT, VARIANT)}[wanted]
        if not satisfied:
            goal = {"first_screen": "标题或亮点", "exact_first": "首屏完整原词", "front": "前台原词或变体"}[wanted]
            reason = (row.get("defer_reason") or "").strip()
            note = f"{row['keyword']} · 目标为{goal} · 实际{row['placement']} · {reason or '复核是否能自然补入'}"
            reviews.append(note)
            if not reason:
                result["warnings"].append(note)
    result["placement_review"] = reviews
    data["top3"] = top
    result["top3"] = [{k: r[k] for k in ("keyword", "field", "actual_text", "coverage", "first_screen")}
                      for r in top]
    result["phrase_hits"] = sum(r["coverage"] in (EXACT, VARIANT) for r in top)
    result["first_screen"] = sum(r["first_screen"] for r in top)


def marketing_record(review, fields, digest):
    """Check attribution and freshness only. The editorial verdict belongs to the reviewer."""
    entry = review.get("marketing")
    if not entry:
        return {"status": "待验收"}
    if not isinstance(entry, dict) or entry.get("verdict") not in ("通过", "需修改"):
        return {"status": "待验收", "note": "请给出通过或需修改的判断"}
    keys = ("quote", "why", "weakest")
    if not all(isinstance(entry.get(k), str) and entry[k].strip() for k in keys):
        return {"status": "待验收", "note": "缺少原句、购买理由或最弱处的处理意见"}
    quote = entry["quote"].strip()
    field = next((path for key in FRONTEND_FIELDS if key in fields
                  for path, text in field_texts(fields[key], key) if quote in text), None)
    if not field:
        return {"status": "待重审", "note": "原句已不在当前前台文案中"}
    if review.get("digest") != digest:
        return {"status": "待重审", "note": "请复读当前版本并确认验收记录"}
    return {"status": entry["verdict"], "field": label(field), "quote": quote,
            "why": entry["why"], "weakest": entry["weakest"]}


def prepare(raw):
    if not isinstance(raw, dict) or ("listing" in raw) == ("fields" in raw):
        raise ValueError("只传入一种文案对象 listing 或旧版 fields")
    legacy = "fields" in raw
    data = deepcopy(raw)
    if legacy:
        data["listing"] = data.pop("fields")
    meta = data.setdefault("meta", {})
    rules = data.get("rules", {})
    for key in ("limits", "advisory_limits", "blocked_terms", "blocked_characters", "title_repetition",
                "search_terms_exclude_frontend", "highlights_applicable", "bullet_min", "bullet_max"):
        if key in data:
            if key in rules and rules[key] != data[key]:
                raise ValueError(f"两处 {key} 规则冲突")
            rules[key] = data[key]
    for key in ("limits", "blocked_terms", "blocked_characters", "advisory_limits"):
        if key == "advisory_limits" and key not in rules:
            continue
        if not isinstance(rules.get(key, {}), dict):
            raise ValueError(f"{key} 应为按字段配置的对象")
        rules[key] = canonical(rules.get(key, {}))
    rules.setdefault("search_terms_exclude_frontend", True)
    if not legacy:
        rules["search_terms_exclude_frontend"] = True
    data["rules"] = rules
    facts = data.get("specs", {})
    for name in ("listing", "keywords", "review", "strategy", "top3"):
        if name in data:
            data[name] = expand(data[name], facts, meta.get("sku"))
    listing = data["listing"] = canonical(data["listing"])
    fields = get_fields(listing)
    result = measure_fields({**rules, "fields": fields})
    errors, warnings = result["issues"], []
    result["warnings"] = warnings
    required = ["title", "description", "bullet_points", "search_terms"]
    if rules.get("highlights_applicable", True):
        required.append("item_highlights")
    elif fields.get("item_highlights"):
        errors.append(dict(type="inapplicable_field", field="item_highlights"))
    if fields.get("search_terms") == "" and str(meta.get("no_backend_reason") or "").strip():
        required.remove("search_terms")
    for key in required:
        if not fields.get(key) or not (isinstance(fields[key], list) or fields[key].strip()):
            errors.append(dict(type="missing_field", field=key))
    title = words(fields.get("title", ""))
    highlights = words(fields.get("item_highlights", ""))
    for n in range(min(len(title), len(highlights), 10), 2, -1):
        shared = next((" ".join(title[i:i+n]) for i in range(len(title) - n + 1)
                       if phrase_appears(highlights, " ".join(title[i:i+n]))), "")
        if shared:
            warnings.append("标题与亮点重复词组，请检查是否提供新信息 " + shared)
            break
    bullets = fields.get("bullet_points", [])
    low, high = rules.get("bullet_min", 5), rules.get("bullet_max", 5)
    if type(low) is not int or type(high) is not int or not 1 <= low <= high:
        raise ValueError("五点条数范围无效")
    if bullets and not low <= len(bullets) <= high:
        errors.append(dict(type="bullet_count", field="bullet_points", actual=len(bullets), min=low, max=high))
    if len({normalize(b) for b in bullets}) != len(bullets):
        errors.append(dict(type="duplicate_bullet", field="bullet_points"))
    for path, copy in field_texts(fields, ""):
        if PENDING.search(copy) or (not copy.strip() and path.startswith("bullet_points[")):
            errors.append(dict(type="placeholder", field=path))
        for obsolete in data.get("retired_phrases", []):
            if obsolete and phrase_appears(words(copy), obsolete):
                errors.append(dict(type="retired_phrase", field=path, term=obsolete))
    for aux in (listing.get("product_image_alt", ""), *(i["label"] for i in listing.get("product_details", []))):
        if PENDING.search(aux):
            errors.append(dict(type="placeholder", field="图片或属性名"))
    if not legacy:
        if not isinstance(data.get("review", {}).get("notes", []), list):
            raise ValueError("review.notes 须为字符串列表")
        if not isinstance(listing.get("pending_fields", []), list):
            raise ValueError("pending_fields 须为字符串列表")
    for name, fact in facts.items():
        if not fact.get("source") or fact.get("confirmed", True) is not True:
            warnings.append(f"规格 {name} 待确认")
    for source in ("limits", "advisory_limits"):
        for path in rules.get(source, {}):
            if path not in result["fields"] and not any(k.startswith(path + "[") for k in result["fields"]):
                warnings.append(f"{source} 未匹配终稿字段 {path}")
    for key in required:
        if key not in rules["limits"] or not rules["limits"][key]:
            warnings.append(f"{label(key)} 未配置已核实的上限")
    if re.search(r"\bB0[A-Z0-9]{8}\b", fields.get("search_terms", ""), re.I):
        errors.append(dict(type="possible_asin", field="search_terms"))
    if not legacy and "research" in data:
        attach(data, result)
    if not legacy or "keywords" in data:
        keyword_report(data, fields, result)
    if not legacy:
        for k in ("marketplace", "listing_language", "sku", "product_type", "data_window", "data_note"):
            if not meta.get(k):
                warnings.append(f"缺少 meta.{k}")
        if not rules.get("sources") or not rules.get("checked_on"):
            warnings.append("平台规则来源或核对日期待补")
        if not data.get("keywords") or not data.get("top3"):
            warnings.append("词库或优先词为空，检查调研覆盖")
        competitors = data.get("competitors", [])
        analyzed = meta.get("analyzed_asins")
        if analyzed is not None and (type(analyzed) is not int or not 0 <= analyzed <= len(competitors)):
            raise ValueError("已分析数量必须在 0 与对标数量之间")
        if "research" not in data and analyzed is not None and analyzed < len(competitors):
            warnings.append(f"仅填报分析 {analyzed}/{len(competitors)} 款，缺少逐款反查记录")
        if not competitors or analyzed is None:
            warnings.append("竞品或反查范围待核实")
        if not all(data.get("strategy", {}).get(k) for k in ("positioning", "insights", "decisions")):
            warnings.append("需补定位、买家依据或卖点取舍")
        if not listing.get("product_image_src"):
            warnings.append("待提供商品原图")
    digest_data = {k: v for k, v in data.items() if k != "review"}
    digest = sha256(json.dumps(digest_data, sort_keys=True, ensure_ascii=False,
                               allow_nan=False).encode("utf8")).hexdigest()
    result["digest"] = digest
    review = data.get("review", {})
    result["marketing"] = marketing_record(review, fields, digest)
    if not legacy and result["marketing"]["status"] != "通过":
        warnings.append("营销质量独立验收 · " + result["marketing"]["status"])
    reviewed = review.get("digest") == digest and all(
        review.get(key) is True for key in ("facts_checked", "copy_checked", "policy_checked"))
    if review.get("digest") and review["digest"] != digest:
        warnings.append("终稿已更新，原审核记录失效")
    if not legacy and not reviewed:
        warnings.append("本版的事实、文案或政策尚未完成独立复核")
    if errors:
        result["status"] = "草稿 · 有待修正项"
    elif warnings or not reviewed:
        result["status"] = "草稿 · 待复核"
    else:
        result["status"] = "文案已复核 · 平台结果另列"
    data["audit"] = result
    return data, result
