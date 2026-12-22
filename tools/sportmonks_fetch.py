"""Sportmonks verisini çeker, data/sportmonks/ altına JSON yazar. Anahtar sadece SPORTMONKS_TOKEN ortam değişkeninden okunur, dosyaya yazılmaz."""
import json, os, sys, datetime, urllib.request, urllib.error, urllib.parse
TOKEN = os.environ.get("SPORTMONKS_TOKEN", "")
BASE = "https://api.sportmonks.com/v3"
out_dir = "data/sportmonks"; os.makedirs(out_dir, exist_ok=True)
tz = datetime.timezone(datetime.timedelta(hours=3))
today = datetime.datetime.now(tz).date()
def get(path, params):
    q = dict(params); q["api_token"] = TOKEN
    url = f"{BASE}{path}?{urllib.parse.urlencode(q)}"
    try:
        with urllib.request.urlopen(url, timeout=40) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try: body = json.loads(e.read().decode())
        except Exception: body = {}
        return e.code, {"error": body.get("message", str(e))}
    except Exception as e:
        return 0, {"error": str(e)}
report = {"generated": datetime.datetime.now(tz).isoformat(), "token_present": bool(TOKEN), "calls": {}}
if not TOKEN:
    report["error"] = "SPORTMONKS_TOKEN secret bulunamadı"
else:
    st, leagues = get("/football/leagues", {"per_page": 50})
    report["calls"]["leagues"] = st
    report["leagues"] = [{"id": l.get("id"), "name": l.get("name")} for l in (leagues.get("data") or [])] or leagues.get("error")
    for d in (today, today + datetime.timedelta(days=1)):
        inc = ["participants", "league", "scores", "statistics", "predictions", "odds", "xGFixture"]
        while True:
            st, fx = get(f"/football/fixtures/date/{d.isoformat()}", {"include": ";".join(inc), "per_page": 50})
            msg = str(fx.get("error", ""))
            bad = [i for i in inc if st == 403 and f"'{i.lower()}'" in msg.lower()]
            if not bad: break
            inc = [i for i in inc if i not in bad]
            report.setdefault("dropped_includes", []).extend(bad)
        report["calls"][f"fixtures_{d}"] = st
        json.dump(fx, open(f"{out_dir}/fixtures_{d}.json", "w"), ensure_ascii=False)
        report[f"fixtures_{d}_count"] = len(fx.get("data") or []) if isinstance(fx.get("data"), list) else fx.get("error")
json.dump(report, open(f"{out_dir}/status.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(report, ensure_ascii=False)[:2000])
