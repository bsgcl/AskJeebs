"""Compact Wiki MCP responses and topic-agnostic !!recall planning."""
import json
import re

LIMIT = 5
MAX_PAGES = 2
CURRENT_STATE_TERM = "current-state"

_STOP_WORDS = {
    "a", "about", "all", "an", "and", "are", "as", "at", "be", "been", "before",
    "but", "by", "did", "do", "does", "for", "from", "had", "has", "have", "how",
    "i", "in", "is", "it", "me", "my", "of", "on", "or", "please", "the", "their",
    "them", "there", "these", "they", "this", "to", "was", "were", "what", "when",
    "current", "currently", "state", "today", "now",
    "where", "which", "who", "why", "with", "would", "you", "your", "previous",
    "previously", "historical", "history", "earlier", "tested", "test", "evaluated", "candidate",
}


def search_args(args, schema):
    args = dict(args)
    properties = schema.get("properties", {})
    if "limit" in properties:
        val = args.get("limit", LIMIT)
        args["limit"] = min(LIMIT, val) if type(val) is int and val > 0 else LIMIT
    return args


def compact_response(key, out):
    try:
        data = json.loads(out)
    except (ValueError, TypeError):
        data = None
        # MCPProxy can serialize a complex page result as a Go map string with
        # trailing map metadata. Decode only the leading JSON page object.
        if key == "llm-wiki:wiki_get_page" and isinstance(out, str) and out.startswith("[map[text:"):
            try:
                data, _ = json.JSONDecoder().raw_decode(out[len("[map[text:"):].lstrip())
            except (ValueError, TypeError):
                data = None
        if not isinstance(data, dict) or not isinstance(data.get("body"), str):
            return out
    if key == "llm-wiki:wiki_search" and isinstance(data, list):
        if not all(isinstance(row, dict) for row in data):
            return out
        data = [{k: v for k, v in row.items() if k != "score"} for row in data[:LIMIT]]
    elif key == "llm-wiki:wiki_get_page" and isinstance(data, dict) and isinstance(data.get("body"), str):
        data = {k: v for k, v in data.items() if k in ("slug", "type", "path", "body", "frontmatter")}
        if isinstance(data.get("frontmatter"), dict):
            data["frontmatter"] = {k: v for k, v in data["frontmatter"].items()
                                   if k in ("title", "date", "source", "slug", "type", "tags")}
    else:
        return out
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def recall_question(raw):
    """Return the text after !!recall, or None when this is not that command."""
    if not isinstance(raw, str):
        return None
    match = re.match(r"^!!recall(?:\s+|$)", raw, re.IGNORECASE)
    if not match:
        return None
    question = raw[match.end():].strip()
    if not question:
        raise ValueError("Enter a question after !!recall.")
    return question


def current_state_query(question):
    """Use indexed convention terms plus the user's own topic words for discovery."""
    return CURRENT_STATE_TERM + " " + " ".join(str(question).split())


def is_historical_question(question):
    q = " ".join(str(question).casefold().split())
    return bool(re.search(
        r"\b(previous(?:ly)?|historical|history|tested|evaluated|candidate|before|earlier|past|"
        r"used to|last year|20\d{2})\b", q))


def _valid_rows(rows):
    result = []
    seen = set()
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        slug, page_type = row.get("slug"), row.get("type")
        if not isinstance(slug, str) or not isinstance(page_type, str) or (page_type, slug) in seen:
            continue
        seen.add((page_type, slug))
        result.append(row)
    return result[:LIMIT]


def _query_terms(text):
    words = re.findall(r"[a-z0-9]+", str(text).casefold())
    normalized = {"gpus": "gpu", "videos": "video", "services": "service", "servers": "server",
                  "containers": "container", "media": "media"}
    return {normalized.get(word, word) for word in words if word not in _STOP_WORDS and len(word) > 1}


def _row_overlap(question, row):
    terms = _query_terms(question)
    content = " ".join(str(row.get(key, "")) for key in ("slug", "name", "snippet"))
    return len(terms & _query_terms(content))


def _ranked_relevant(question, rows):
    rows = _valid_rows(rows)
    if not rows:
        return []
    ranked = sorted(enumerate(rows), key=lambda item: (-_row_overlap(question, item[1]), item[0]))
    return [row for _, row in ranked]


def recall_page_plan(question, search_rows, current_rows=None):
    """Prefer convention-discovered current pages, retaining ranked historical fallback."""
    ordinary = _ranked_relevant(question, search_rows)
    state_results = _valid_rows(current_rows or [])
    historical = is_historical_question(question)
    if historical:
        fallback = _ranked_relevant(question, state_results) + ordinary
        fallback = [row for row in fallback if not row["slug"].casefold().startswith("current-")]
        unique = {}
        for row in fallback:
            unique.setdefault((row["type"], row["slug"]), row)
        fallback = list(unique.values())
    else:
        fallback = ordinary
    state_rows = [row for row in state_results if row["slug"].casefold().startswith("current-")]
    state_relevant = [row for row in state_rows if _row_overlap(question, row) > 0]
    if state_relevant:
        state_rows = state_relevant
    elif state_rows:
        # A low-overlap current page may still be a semantic match found in its
        # full indexed body; keep the best-ranked candidate from the enriched query.
        state_rows = state_rows[:1]

    plan = []
    if state_rows:
        selected_state = state_rows[:MAX_PAGES] if state_relevant else state_rows[:1]
        plan.extend((row["type"], row["slug"]) for row in selected_state)
        for row in fallback:
            pair = (row["type"], row["slug"])
            if pair not in plan:
                plan.append(pair)
                break
    else:
        base = fallback if historical else ordinary
        plan.extend((row["type"], row["slug"]) for row in base[:MAX_PAGES])
    return plan[:MAX_PAGES]


def is_current_state_page(page):
    """Validate the page convention, with a dated structural bridge for legacy pages."""
    if not isinstance(page, dict) or not isinstance(page.get("body"), str):
        return False
    body = page["body"]
    frontmatter = page.get("frontmatter") if isinstance(page.get("frontmatter"), dict) else {}
    tags = frontmatter.get("tags", [])
    if isinstance(tags, str):
        tags = [tags]
    tagged = isinstance(tags, list) and any(
        isinstance(tag, str) and re.sub(r"\s+", "-", tag.strip().casefold()) == CURRENT_STATE_TERM
        for tag in tags
    )
    dated = bool(re.search(r"\b(?:verified|checked|updated)\s+(?:on\s+)?20\d{2}-\d{2}-\d{2}\b", body, re.I))
    headings = re.findall(r"^#{1,6}\s+(.+?)\s*#*\s*$", body, re.M)
    has_current_section = any(re.search(r"\b(?:current|live|confirmed)\b", heading, re.I) for heading in headings)
    return dated and has_current_section and (tagged or bool(re.search(r"^#{1,6}\s+Verification date and (?:scope|method)\s*$", body, re.I | re.M)))
