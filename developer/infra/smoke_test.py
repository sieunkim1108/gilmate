"""Local demo server smoke tests, without internet access or live provider calls."""
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE=os.environ.get("GILMATE_BASE_URL","http://127.0.0.1:8000").rstrip("/")

def get(path):
    with urlopen(BASE+path, timeout=8) as response:
        return response.status, response.read()

def post(path,payload):
    request=Request(BASE+path, data=json.dumps(payload).encode(), headers={"Content-Type":"application/json"}, method="POST")
    try:
        with urlopen(request, timeout=8) as response:
            return response.status,json.loads(response.read())
    except HTTPError as exc:
        return exc.code,json.loads(exc.read())

def check(condition,description):
    if not condition:
        raise AssertionError(description)
    print("PASS",description)

def main():
    status,html=get("/")
    check(status==200 and b"GilMate" in html,"index served")
    for path in ["/styles.css","/app.js"]:
        code,body=get(path)
        check(code==200 and len(body)>100,"static asset "+path)
    code,raw=get("/health")
    check(code==200 and json.loads(raw)["status"]=="ok","health")
    code,raw=get("/api/v1/config")
    config=json.loads(raw)
    check(code==200 and config=={"data_mode":"synthetic","live_ready":False},"synthetic mode explicitly identified")
    code,data=post("/api/v1/places/search",{"q":"demo"})
    check(code==200 and data["data_mode"]=="synthetic" and len(data["places"])>=1,"demo place lookup")
    start=data["places"][0]["coordinate"]
    code,data=post("/api/v1/places/search",{"q":"서울특별시"})
    check(code==200 and data["places"]==[],"actual addresses are not fabricated in demo mode")
    for minutes in (20,30,45,60):
        code,data=post("/api/v1/recommendations",{"start":start,"duration_minutes":minutes,"preference":"balanced"})
        check(code==200 and data["data_mode"]=="synthetic" and data["status"]=="ok" and 1<=len(data["routes"])<=3,f"{minutes}min demo results")
        check(all(r["mode"]=="walking" and minutes*60*0.8<=r["duration_seconds"]<=minutes*60*1.2 and r["geometry"]["type"]=="LineString" for r in data["routes"]),f"{minutes}min route contract bounds")
    code,data=post("/api/v1/recommendations",{"start":start,"duration_minutes":17,"preference":"balanced"})
    check(code in (400,422) and data["code"]=="invalid_request","invalid duration handled")
    code,data=post("/api/v1/recommendations",{"start":{"lat":37.5,"lng":126.9},"duration_minutes":30,"preference":"balanced"})
    check(code==200 and data["status"]=="no_results" and data["reason"]=="unsupported_area","demo never generates fictitious route for a real coordinate")
    print("Local smoke tests completed; no live routing, tile map, performance or deployment verification.")

if __name__=="__main__":
    if "--in-process" in sys.argv:
        # Run the same HTTP assertions through ASGI without a loopback socket.
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from fastapi.testclient import TestClient
        from developer.backend.app import app
        with TestClient(app) as client:
            def get(path):
                response = client.get(path)
                return response.status_code, response.content
            def post(path, payload):
                response = client.post(path, json=payload)
                return response.status_code, response.json()
            print("ASGI in-process checks (not a browser or network test)")
            main()
    else:
        main()
