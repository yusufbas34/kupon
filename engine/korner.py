"""Takımların korner ortalamaları (BSD): bizim liglerin sezon maçları her gün sınırlı istekle işlenir -> data/auto/korner.json. Yapay zekâ kullanmaz.

Lisans ham veriyi toplu dağıtmayı yasakladığı için maç kaydı saklanmaz, yalnızca takım ve lig ortalaması durur. Ortalama kayandır:
yeni maç 1/20 ağırlıkla girer; son 20 maçın düz ortalamasıyla aynı isabeti verdi (1.154 maç, SISTEM.md)."""
import datetime as dt, json, os, re, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from dis_gorus import esle

AUTO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "auto"); YOL = os.path.join(AUTO, "korner.json")
U = "https://sports.bzzoiro.com/api/v2"; BAS = "2026-07-01"
BUTCE, TUR_BUTCE = 700, 350      # UTC gününde ve tek çalışmada en çok istek; ücretsiz hak 7.500, kadro ve hakem de aynı haktan yer
SON, KISA = 20, 5
LIG = [(11, r"Türkiye Süper Lig"), (107, r"Türkiye 1\. Lig"), (1, r"İngiltere Premier"), (12, r"İngiltere Championship"), (3, r"İspanya La Liga"), (4, r"İtalya Serie A"), (94, r"Almanya (Bundesliga 2|2\. Bundesliga)"), (5, r"Almanya Bundesliga"),
       (6, r"Fransa Ligue 1"), (89, r"Fransa Ligue 2"), (14, r"Belçika Pro"), (2, r"Portekiz (Premier|Liga Portugal)"), (10, r"Hollanda Eredivisie"), (13, r"İskoçya Premiership"), (84, r"Danimarka S"), (17, r"Suudi Arabistan Pro"),
       (85, r"Arjantin"), (9, r"Brezilya S[eé]rie? A"), (18, r"(ABD |Amerika )?(MLS|Major)"), (26, r"İsveç Allsvenskan")]

class Doldu(Exception): pass

def al(yol):
    k = os.environ.get("BSD_KEY", "").strip()
    if not k: raise ValueError("anahtar bekliyor")
    for d in (1, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(U + yol, headers={"Authorization": f"Token {k}", "User-Agent": "Mozilla/5.0"}), timeout=30) as r: return json.load(r)
        except urllib.error.HTTPError as h:
            if h.code != 429: raise
            if not d or b"rate_limited" not in h.read(): raise Doldu()
            time.sleep(2)

def oku():
    try:
        with open(YOL, encoding="utf8") as f: return json.load(f)
    except FileNotFoundError: return {"lig": {}, "takim": {}}

def kay(v, x, son):
    """v: [maç, ortalama...]; yeni değerleri kayan ortalamaya katar."""
    n = v[0] + 1; k = min(n, son); return [n] + [round(o + (y - o) / k, 3) for o, y in zip(v[1:], x)]

def isle(D, l, m, k):
    """Bitmiş bir maçın kornerini (ev, dep) takım ve lig ortalamalarına katar."""
    L = D["lig"].setdefault(str(l), {"ort": [0, 0, 0]}); L["imlec"] = [m["event_date"], m["id"]]
    if None in k: return
    L["ort"] = kay(L["ort"], k, 400)
    for t, s, x in (("home", "ev", k), ("away", "dep", k[::-1])):
        T = D["takim"].setdefault(str(m[f"{t}_team_id"]), {"g": [0, 0, 0], "s5": [0, 0, 0], "ev": [0, 0, 0], "dep": [0, 0, 0]})
        T["ad"], T["l"] = m[f"{t}_team"], l; T["g"] = kay(T["g"], x, SON); T["s5"] = kay(T["s5"], x, KISA); T[s] = kay(T[s], x, KISA)

def yeniler(l, imlec, bit, bas=BAS):
    L = []; o = 0; b = (imlec or [bas])[0][:10]
    while True:
        d = al(f"/events/?league_id={l}&status=finished&date_from={b}&date_to={bit}&limit=200&offset={o}"); L += d["results"]; o += 200
        if not d.get("next"): break
    L = [m for m in L if m["status"] == "finished"]; L.sort(key=lambda m: (m["event_date"], m["id"]))
    return [m for m in L if not imlec or [m["event_date"], m["id"]] > imlec], o // 200

def guncelle(simdi=None):
    """Yeni biten maçları işler. Hak biterse kaldığı yerden sonraki çalışmada sürer."""
    t = simdi or dt.datetime.now(dt.timezone.utc); g = str(t.date()); D = oku(); n = D["gunluk"][1] if D.get("gunluk", [""])[0] == g else 0; bas = n; kala = 0
    sinir = (t - dt.timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M")      # istatistik otursun
    try:
        for l, _ in LIG:
            L = D["lig"].get(str(l)) or {}
            if L.get("bakis") == g and not L.get("kalan"): continue
            if n >= BUTCE or n - bas >= TUR_BUTCE: break
            M, s = yeniler(l, L.get("imlec"), g); n += s; M = [m for m in M if m["event_date"][:16] < sinir]; P = M[:max(min(BUTCE - n, TUR_BUTCE - n + bas), 0)]
            with ThreadPoolExecutor(4) as H:
                for i in range(0, len(P), 40):      # sırayla işlenir; hak biterse işlenmeyen kısım sonraya kalır
                    R = list(H.map(lambda m: al(f"/events/{m['id']}/stats/"), P[i:i+40])); n += len(R)
                    for m, r in zip(P[i:i+40], R): isle(D, l, m, [((r.get("stats") or {}).get(x) or {}).get("corner_kicks") for x in ("home", "away")])
            L = D["lig"].setdefault(str(l), {"ort": [0, 0, 0]}); L["bakis"] = g; L["kalan"] = len(M) - len(P); kala += L["kalan"]
    except Doldu: n = BUTCE; print("korner: BSD günlük hakkı doldu, yarın sürer")
    except (OSError, KeyError, TypeError, AttributeError) as h: print("korner:", type(h).__name__, h)
    D["gunluk"] = [g, n]; D["zaman"] = t.isoformat(timespec="minutes")
    with open(YOL, "w", encoding="utf8") as f: json.dump(D, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print(f"korner: {n - bas} istek, {sum(v['ort'][0] for v in D['lig'].values())} maç, {len(D['takim'])} takım"); return D

TAKMA = {"Borussia Mönchengladbach": "Borussia M'gladbach", "B. Mönchengladbach": "Borussia M'gladbach", "N. Madeira": "CD Nacional", "St. Truidense": "Sint-Truidense VV", "Lyngby Boldklub": "Lyngby", "AL Khlood": "Al-Kholood"}      # Nesine adı -> BSD adı; ad benzerliği yetmeyen takımlar

def maca(D, ev, dep, lig):
    """İki takımın ve ligin ortalamaları; biri bulunamazsa ya da 5 maçtan azsa None."""
    l = next((l for l, r in LIG if re.match(r, lig.strip())), None); H = {t["ad"]: t for t in D.get("takim", {}).values() if l is None or t["l"] == l}
    if l is None and not lig.startswith("UEFA"): return None
    T = [H.get(TAKMA.get(a, a)) or H.get(esle(a, set(H))) for a in (ev, dep)]
    if None in T or T[0] is T[1] or min(t["g"][0] for t in T) < 5: return None
    o = (D["lig"].get(str(l)) or {}).get("ort", [0]); return T[0], T[1], o[1:] if o[0] >= 30 else None
