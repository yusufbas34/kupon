import json, os, urllib.request, urllib.error, urllib.parse, collections
T = os.environ["SPORTMONKS_TOKEN"]
def get(p, **q):
    try:
        with urllib.request.urlopen("https://api.sportmonks.com/v3" + p + "?" + urllib.parse.urlencode(q | {"api_token": T}), timeout=60) as r: b = r.read(); return len(b), json.loads(b)
    except urllib.error.HTTPError as e: return e.code, {"hata": e.read().decode()[:300].replace(T, "***")}
for inc in ("participants;scores;periods.statistics", "participants;scores;statistics"):
    n, d = get("/football/fixtures/between/2026-12-18/2026-12-21", include=inc, per_page=50)
    print(inc, n, d.get("hata"), len(d.get("data") or []), d.get("pagination"), d.get("rate_limit"))
    for x in (d.get("data") or [])[:2]:
        print(x["name"], x["league_id"], x["starting_at"], [(p.get("type_id"), p.get("description"), [s for s in p.get("statistics", []) if s["type_id"] == 34], len(p.get("statistics", []))) for p in x.get("periods", [])], [s for s in x.get("statistics", []) if s["type_id"] in (34, 33)][:4], x["scores"][:2])
n, d = get("/football/fixtures/date/2026-12-27", include="participants;odds", filters="markets:1,2,14,80,81,28,20,21,60,63,67,69,74", per_page=50)
print("oran", n, d.get("hata"), [(x["name"], len(x["odds"])) for x in d.get("data") or []])
for x in (d.get("data") or [])[:1]:
    for k in (28, 20, 21, 74, 63, 60, 67, 2, 14, 80, 81): print(k, [(o["bookmaker_id"], o["market_description"], o["label"], o["total"], o["name"], o["value"], o["stopped"]) for o in x["odds"] if o["market_id"] == k][:8])
