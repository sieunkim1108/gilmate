"""Targeted contract/fixture checks, not a general OpenAPI or JSON Schema validator."""
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
import json
import math

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "contracts" / "openapi.json").read_text(encoding="utf-8-sig"))

def require(condition, message):
    if not condition:
        raise ValueError(message)

def resolve(ref):
    require(ref.startswith("#/"), f"Unsupported reference: {ref}")
    obj = SPEC
    for key in ref[2:].split("/"):
        obj = obj[key.replace("~1", "/").replace("~0", "~")]
    return obj

def refs(node):
    if isinstance(node, dict):
        if "$ref" in node:
            resolve(node["$ref"])
        for val in node.values():
            refs(val)
    elif isinstance(node, list):
        for val in node:
            refs(val)

def valid(value, schema):
    try:
        validate(value, schema)
        return True
    except ValueError:
        return False

def validate(value, s, path="$"):
    """Only the validation keywords used in this project's contract are covered."""
    if isinstance(s, bool):
        require(s, f"{path}: forbidden")
        return
    if "$ref" in s:
        validate(value, resolve(s["$ref"]), path)
    kinds = {
        "object": lambda x: isinstance(x, dict),
        "array": lambda x: isinstance(x, list),
        "string": lambda x: isinstance(x, str),
        "number": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
        "integer": lambda x: isinstance(x, int) and not isinstance(x, bool),
        "boolean": lambda x: isinstance(x, bool),
    }
    if "type" in s:
        require(kinds[s["type"]](value), f"{path}: type")
    if "enum" in s:
        require(value in s["enum"], f"{path}: enum")
    if "const" in s:
        require(type(value) is type(s["const"]) and value == s["const"], f"{path}: const")
    if isinstance(value, dict):
        for k in s.get("required", []):
            require(k in value, f"{path}: missing {k}")
        props = s.get("properties", {})
        if s.get("additionalProperties") is False:
            require(set(value).issubset(props), f"{path}: unexpected keys")
        for k, prop in props.items():
            if k in value:
                validate(value[k], prop, f"{path}.{k}")
    if isinstance(value, list):
        require(len(value) >= s.get("minItems", 0), f"{path}: minItems")
        require(len(value) <= s.get("maxItems", math.inf), f"{path}: maxItems")
        if s.get("uniqueItems"):
            require(len({json.dumps(x, sort_keys=True) for x in value}) == len(value), f"{path}: duplicate")
        prefix = s.get("prefixItems", [])
        for i, item in enumerate(value):
            if i < len(prefix):
                validate(item, prefix[i], f"{path}[{i}]")
            elif "items" in s:
                validate(item, s["items"], f"{path}[{i}]")
    if isinstance(value, str):
        require(len(value) >= s.get("minLength", 0), f"{path}: minLength")
        require(len(value) <= s.get("maxLength", math.inf), f"{path}: maxLength")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        require(math.isfinite(value), f"{path}: nonfinite")
        if "minimum" in s:
            require(value >= s["minimum"], f"{path}: minimum")
        if "maximum" in s:
            require(value <= s["maximum"], f"{path}: maximum")
        if "exclusiveMinimum" in s:
            require(value > s["exclusiveMinimum"], f"{path}: exclusiveMinimum")
    for part in s.get("allOf", []):
        validate(value, part, path)
    if "if" in s:
        key = "then" if valid(value, s["if"]) else "else"
        if key in s:
            validate(value, s[key], path)
    if "not" in s:
        require(not valid(value, s["not"]), f"{path}: prohibited")

def load(name):
    return json.loads((ROOT / "fixtures" / name).read_text(encoding="utf-8-sig"))

def schema(name):
    return SPEC["components"]["schemas"][name]

def haversine(a, b):
    """Both position tuples in [longitude, latitude] order."""
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    dlon, dlat = lon2-lon1, lat2-lat1
    h = math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
    return 2 * 6371000 * math.asin(math.sqrt(min(1, max(0, h))))

def semantic_synthetic_check(request, response):
    require(response["data_mode"] == "synthetic", "Test fixture must never be labelled live")
    target = request["duration_minutes"]*60
    start = [request["start"]["lng"], request["start"]["lat"]]
    seen = set()
    for route in response["routes"]:
        require(route["id"] not in seen, "Duplicate candidate ID")
        seen.add(route["id"])
        require(target*0.8 <= route["duration_seconds"] <= target*1.2, "Outside inclusive target window")
        require({e["kind"] for e in route["evidence"]} == {"park", "low_incline"}, "Evidence kinds missing or duplicated")
        positions=route["geometry"]["coordinates"]
        computed = [haversine(start, positions[0]),haversine(start, positions[-1]),haversine(positions[0], positions[-1])]
        fields=["start_offset_meters","end_offset_meters","return_gap_meters"]
        for field, val in zip(fields, computed):
            require(abs(route[field]-val)<=2, f"Fixture offset {field} differs from computed straight-line distance")
    # This check does NOT establish traversability, overlap, route length, or provider provenance.

def reject(name, value, schema_name=None, request=None):
    try:
        if schema_name:
            validate(value, schema(schema_name))
        if request:
            semantic_synthetic_check(request, value)
    except ValueError:
        print(f"PASS reject: {name}")
        return
    raise ValueError(f"Unexpected acceptance: {name}")

def main():
    refs(SPEC)
    require(SPEC["openapi"]=="3.1.0" and SPEC["info"]["version"]=="0.3.0", "Contract version")
    for path in ["/api/v1/places/search", "/api/v1/recommendations"]:
        endpoint=SPEC["paths"][path]
        require(set(endpoint)=={"post"}, f"{path}: POST-only")
        require(set(endpoint["post"]["responses"])=={"200","400","422","429","502","503","504"}, "HTTP error categories")
    require(SPEC["components"]["responses"]["RateLimited"]["headers"]["Retry-After"]["required"],"Retry-After missing")
    require(set(SPEC["paths"]["/api/v1/config"])=={"get"}, "Config GET missing")
    validate(load("config_synthetic.json"),schema("ConfigResponse"))
    print("PASS mode-config fixture")
    print("PASS static references, endpoint methods and status map")
    request=load("recommendation_request_synthetic.json")
    validate(request,schema("RecommendationRequest"))
    print("PASS synthetic recommendation request")
    for fname in ["ok_synthetic.json","partial_synthetic.json","no_results.json","unsupported_area.json"]:
        data=load(fname)
        validate(data,schema("RecommendationResponse"))
        semantic_synthetic_check(request,data)
        print(f"PASS {fname}")
    places=load("places_empty_synthetic.json")
    validate(places,schema("PlaceSearchResponse"))
    require(places["data_mode"]=="synthetic","Place fixture must never be labelled live")
    validate(load("timeout_error.json"),schema("Error"))
    require(load("timeout_error.json")["code"]=="provider_timeout","Timeout error code")
    print("PASS empty place search and provider timeout response")
    good=load("ok_synthetic.json")
    partial=load("partial_synthetic.json")
    empty=load("no_results.json")
    bad=deepcopy(good); bad["routes"]=[]
    reject("ok with zero routes",bad,"RecommendationResponse")
    bad=deepcopy(empty); bad["partial"]=True
    reject("no_results marked partial",bad,"RecommendationResponse")
    bad=deepcopy(partial); bad["warnings"]=[]
    reject("partial missing warning",bad,"RecommendationResponse")
    bad=deepcopy(good); bad["routes"][0]["start_offset_meters"]=101
    reject("start offset exceeds tentative limit",bad,"RecommendationResponse")
    bad=deepcopy(good); bad["routes"][0]["evidence"][0]["status"]="verified"
    reject("verified evidence without source and detail",bad,"RecommendationResponse")
    bad=deepcopy(good); bad["routes"][0]["evidence"][0]["status"]="not_present"
    reject("not_present evidence without source and detail",bad,"RecommendationResponse")
    bad=deepcopy(empty); del bad["reason"]
    reject("no_results missing reason",bad,"RecommendationResponse")
    bad=deepcopy(good); bad["routes"][0]["duration_seconds"]=2161
    reject("candidate exceeds inclusive 30 minute target window",bad,"RecommendationResponse",request)
    for secs in [1440,2160]:
        test=deepcopy(good); test["routes"][0]["duration_seconds"]=secs
        validate(test,schema("RecommendationResponse"))
        semantic_synthetic_check(request,test)
    print("PASS inclusive 24-36min boundaries for 30min target")
    bad=deepcopy(good); bad["routes"][0]["evidence"][1]["kind"]="park"
    reject("duplicate evidence kind",bad,"RecommendationResponse",request)
    bad=deepcopy(good); bad["data_mode"]="live"
    reject("synthetic fixture incorrectly labelled live",bad,"RecommendationResponse",request)
    bad=deepcopy(good); bad["routes"][0]["description_source"]="ai"
    reject("non-MVP AI source",bad,"RecommendationResponse")
    print("All focused checks passed. No live provider, browser, API server or deployment tested.")

if __name__=="__main__":
    main()
