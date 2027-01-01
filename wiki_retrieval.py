"""Compact wiki tool responses; the model retains all retrieval decisions."""
import json

LIMIT = 5

def search_args(args, schema):
    args = dict(args)
    if "limit" in schema.get("properties", {}):
        val = args.get("limit", LIMIT)
        args["limit"] = min(LIMIT, val) if type(val) is int and val > 0 else LIMIT
    return args

def compact_response(key, out):
    try:
        data = json.loads(out)
    except (ValueError, TypeError):
        return out
    if key == "llm-wiki:wiki_search" and isinstance(data,list):
        # Preserve the original array and row structure, but remove precision noise.
        if not all(isinstance(row,dict) for row in data):
            return out
        data = [{k:v for k,v in row.items() if k!="score"} for row in data[:LIMIT]]
    elif key == "llm-wiki:wiki_get_page" and isinstance(data,dict) and isinstance(data.get("body"),str):
        data = {k:v for k,v in data.items() if k in ("slug","type","path","body","frontmatter")}
        if isinstance(data.get("frontmatter"),dict):
            data["frontmatter"] = {k:v for k,v in data["frontmatter"].items()
                                   if k in ("title","date","source","slug","type")}
    else:
        return out
    return json.dumps(data,ensure_ascii=False,separators=(",",":"))
