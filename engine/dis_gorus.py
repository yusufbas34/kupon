"""Dış görüşler: başka model ve piyasaların aynı maç için ihtimalleri. Her kaynak günde bir kez okunur, sonuç data/auto/dis.json'da durur.

Bir görüş güveni düşürebilir, yükseltemez (kupon.py secenekler). Yeni kaynak eklemek için {maç kodu: görüş} döndüren bir işlev yazıp KAYNAK'a ekle.
Görüş biçimi: {"ms": {"0","1","2"}} ve/veya {"lam": [ev, dep]} ve/veya {"au": {"2.5": üst ihtimali}}, hepsi 0-1 arası."""
import csv, datetime as dt, io, json, math, os, re, unicodedata
from collections import defaultdict

U_FA = "https://footballanalytics.pro/data/all.csv"          # CC BY 4.0, "may be fetched by scripts"
U_ODDS = "https://api.the-odds-api.com/v4/sports/{}/odds?regions=eu&markets={}&oddsFormat=decimal&apiKey={}"
ODDS_KREDI = 16     # günlük tavan; futbol ligi 2 kredi (MS, toplam gol), basket ligi 3 (artı handikap); ücretsiz plan ayda 500

# Nesine lig adının başı -> (Football Analytics dosyası, The Odds API anahtarı)
LIG = [("Türkiye Süper", "super-lig", "soccer_turkey_super_league"), ("İngiltere Premier", "premier-league", "soccer_epl"),
       ("İngiltere Championship", "championship", "soccer_efl_champ"), ("İspanya La Liga", "la-liga", "soccer_spain_la_liga"),
       ("İtalya Serie A", "serie-a", "soccer_italy_serie_a"), ("Almanya 2. Bundesliga", None, "soccer_germany_bundesliga2"),
       ("Almanya Bundesliga 2", None, "soccer_germany_bundesliga2"), ("Almanya Bundesliga", "bundesliga", "soccer_germany_bundesliga"),
       ("Fransa Ligue 1", "ligue-1", "soccer_france_ligue_one"), ("Fransa Ligue 2", None, "soccer_france_ligue_two"),
       ("Portekiz", "liga-portugal", "soccer_portugal_primeira_liga"), ("Belçika", None, "soccer_belgium_first_div"),
       ("Hollanda", "eredivisie", "soccer_netherlands_eredivisie"), ("İskoçya", None, "soccer_spl"),
       ("Danimarka", "superligaen", "soccer_denmark_superliga"), ("İsveç", None, "soccer_sweden_allsvenskan"),
       ("Suudi", None, "soccer_saudi_arabia_pro_league"), ("UEFA Şamp", "champions-league", "soccer_uefa_champs_league"),
       ("UEFA Avrupa Konferans", "conference-league", "soccer_uefa_europa_conference_league"), ("UEFA Konferans", "conference-league", "soccer_uefa_europa_conference_league"),
       ("UEFA Avrupa", "europa-league", "soccer_uefa_europa_league"), ("NBA", None, "basketball_nba"), ("EuroLeague", None, "basketball_euroleague"), ("Euroleague", None, "basketball_euroleague"),
       ("Brezilya", "brasileirao", "soccer_brazil_campeonato"), ("Arjantin", None, "soccer_argentina_primera_division"), ("MLS", None, "soccer_usa_mls"), ("ABD MLS", None, "soccer_usa_mls"), ("Amerika MLS", None, "soccer_usa_mls"),
       ("WNBA", None, "basketball_wnba"), ("ABD WNBA", None, "basketball_wnba"), ("Avustralya Basketbol", None, "basketball_nbl"), ("Avustralya NBL", None, "basketball_nbl")]
def lig(ad): return next((x[1:] for x in LIG if ad.startswith(x[0])), (None, None))

# ---------- takım adı eşleme ----------
KISA = {"utd": "united", "man": "manchester", "nottm": "nottingham", "st": "saint"}
EK = {"fc", "sc", "afc", "cf", "ac", "fk", "as", "sk", "bk", "cp", "if", "de", "da", "do", "the", "and"}
GENEL = {"united", "city", "town", "rovers", "wanderers", "athletic", "county", "albion", "real", "sporting", "hotspur", "deportivo"}
def parca(ad):
    s = unicodedata.normalize("NFKD", ad.replace("ı", "i").replace("ø", "o").replace("Ø", "O").replace("ß", "ss")).encode("ascii", "ignore").decode().lower()
    T = [KISA.get(w, w) for w in re.findall(r"[a-z0-9]+", s)]
    return tuple(w for w in T if w not in EK) or tuple(T)
def puan(a, b):
    if a == b: return 9
    bas = "".join(w[0] for w in b)
    if len(a) == 1 and len(a[0]) == 3 and a[0] == bas: return 5
    t = 0
    for w in a:
        k = max((1 if w == v else .8 if min(len(w), len(v)) >= 3 and (w.startswith(v) or v.startswith(w)) else 0 for v in b), default=0)
        t += k * (.3 if w in GENEL else 1)
    return t
def esle(ad, adaylar):
    """En iyi ve tek belirgin aday; kararsızsa None."""
    P = sorted(((puan(parca(ad), parca(b)), b) for b in adaylar), reverse=True)
    return P[0][1] if P and P[0][0] >= .8 and (len(P) == 1 or P[0][0] - P[1][0] >= .2) else None

# ---------- Football Analytics: sonuçlanan maçların model beklentilerinden takım gücü ----------
def takim_gucu(T):
    """log(beklenen gol) = ortalama + hücum + rakibin savunması; yeni maç daha ağır. T: (ev, dep, λev, λdep, gün)."""
    A, D = defaultdict(float), defaultdict(float); son = max(t[4] for t in T); mh = ma = 0
    Q = [(h, a, math.log(x), math.log(y), .97 ** (son - g)) for h, a, x, y, g in T]; W = sum(q[4] for q in Q)
    for _ in range(25):
        mh = sum(w * (x - A[h] - D[a]) for h, a, x, y, w in Q) / W; ma = sum(w * (y - A[a] - D[h]) for h, a, x, y, w in Q) / W
        for V, U, ev in ((A, D, True), (D, A, False)):
            s, n = defaultdict(float), defaultdict(float)
            for h, a, x, y, w in Q:
                for k, v in ((h, x - mh - U[a]), (a, y - ma - U[h])) if ev else ((a, x - mh - U[h]), (h, y - ma - U[a])): s[k] += w * v; n[k] += w
            for k in s: V[k] = s[k] / (n[k] + .3)
    return mh, ma, A, D

UC = .8
def torpu(t, ort):
    """Model çok gollü maça fazla, az gollü maça eksik gol yazıyor: toplamı lig ortalamasına %20 yaklaştıran çarpan.
    27.12.2026: 1.278 maçta yalnızca önceki maçlarla kurulup denendi; 1,5 / 2,5 / 3,5 hatası iki yarıda da düştü (toplam log kayıp -0,0125, %95: 0,006-0,018)."""
    return (ort + UC * (t - ort)) / t

def fa(cek, fut, gun):
    b = cek("football_analytics", U_FA)
    if b is None: return None
    L = defaultdict(list); G = defaultdict(lambda: [0, 0])
    for r in csv.DictReader(io.StringIO(b.decode("utf8"))):
        if not r["lambda_home"] or r["home_score"] == "": continue
        x, y = float(r["lambda_home"]), float(r["lambda_away"]); g = G[r["league_slug"]]; g[0] += int(r["home_score"]) + int(r["away_score"]); g[1] += x + y
        L[r["league_slug"]].append((" ".join(parca(r["home_team"])), " ".join(parca(r["away_team"])), x, y, dt.date.fromisoformat(r["kickoff_utc"][:10]).toordinal()))
    ort = sum(g[0] for g in G.values()) / sum(g[1] for g in G.values()); gol = sum(g[0] for g in G.values()) / sum(map(len, L.values())); O = {}
    for e in fut:
        T = L.get(lig(e["_l"])[0])
        if not T: continue
        n = defaultdict(int)
        for t in T: n[t[0]] += 1; n[t[1]] += 1
        h, a = esle(e["HN"], n), esle(e["AN"], n)
        if not h or not a or h == a or min(n[h], n[a]) < 5: continue
        mh, ma, A, D = takim_gucu(T); g = G[lig(e["_l"])[0]]; k = (g[0] + 400 * ort) / (g[1] + 400)     # model golü biraz az tahmin ediyor: ölçülen sapmayla düzelt
        x, y = k * math.exp(mh + A[h] + D[a]), k * math.exp(ma + A[a] + D[h]); c = torpu(x + y, (g[0] + 30 * gol) / (len(T) + 30))
        O[str(e["C"])] = {"lam": [round(x * c, 3), round(y * c, 3)]}
    return O

# ---------- The Odds API: Avrupa bahis şirketlerinin ortalaması, payı ayıklanmış ----------
def odds(cek, fut, gun):
    K = os.environ.get("ODDS_API_KEY", "").strip()
    if not K: raise ValueError("anahtar bekliyor")
    N = defaultdict(list)
    for e in fut:
        if lig(e["_l"])[1]: N[lig(e["_l"])[1]].append(e)
    O = {}; oldu = not N; kredi = ODDS_KREDI
    for s, E in sorted(N.items(), key=lambda q: -len(q[1])):
        pz = "h2h,totals,spreads" if s.startswith("basketball") else "h2h,totals"; kredi -= pz.count(",") + 1
        if kredi < 0: break
        b = cek("odds_api", U_ODDS.format(s, pz, K))
        if b is None: break
        oldu = True; M = json.loads(b)
        for e in E:
            Y = [m for m in M if abs((dt.datetime.fromisoformat(m["commence_time"].replace("Z", "+00:00")) - e["_t"]).total_seconds()) <= 3600]
            h, a = esle(e["HN"], {m["home_team"] for m in Y}), esle(e["AN"], {m["away_team"] for m in Y})
            m = next((m for m in Y if m["home_team"] == h and m["away_team"] == a), None)
            if not m: continue
            P = defaultdict(list); F = defaultdict(list)      # P: payı ayıklanmış olasılık, F: şirketin yazdığı oran
            for k in m["bookmakers"]:
                for q in k["markets"]:
                    c = q["outcomes"]
                    if any(o["price"] <= 1 for o in c): continue
                    t = sum(1 / o["price"] for o in c)
                    for o in c:
                        if q["key"] == "h2h": F[{h: "1", a: "2"}.get(o["name"], "X")].append(o["price"])
                        elif q["key"] == "totals" and o["point"] % 1 == .5: F[f"{o['point']} {o['name']}"].append(o["price"])
                        elif q["key"] == "spreads" and o["point"] % 1 == .5:      # çizgi hep ev sahibinin handikabı olarak yazılır
                            z = o["point"] if o["name"] == h else -o["point"]; F[f"hnd {float(z)} {1 if o['name'] == h else 2}"].append(o["price"])
                            if o["name"] == h: P["hnd", str(float(z))].append(1 / o["price"] / t)
                        if q["key"] == "h2h": P["ms", {h: "0", a: "2"}.get(o["name"], "1")].append(1 / o["price"] / t)
                        elif q["key"] == "totals" and o["name"] == "Over" and o["point"] % 1 == .5: P["au", str(o["point"])].append(1 / o["price"] / t)
            x = {}
            for (t, k), v in P.items():
                if len(v) >= 3: x.setdefault(t, {})[k] = round(sum(v) / len(v), 4)
            if x: x["oran"] = {k: round(sum(v) / len(v), 3) for k, v in F.items() if len(v) >= 3}; x["n"] = len(m["bookmakers"]); O[str(e["C"])] = x
    return O if oldu else None

# ---------- Sportmonks: planımızdaki liglerin (İngiltere Premier, Bundesliga, İskoçya, Danimarka) şirket oranları; korner, ilk yarı ve takım golü de var ----------
U_SM = "https://api.sportmonks.com/v3/football/fixtures/between/{}/{}?include=participants;odds&filters=markets:1,2,14,20,21,28,60,63,67,69,74,80,81&per_page=50&page={}&api_token={}"
SM_LIG = {8: "İngiltere Premier", 82: "Almanya Bundesliga", 501: "İskoçya", 271: "Danimarka"}
SM_TUR = {80: "ust", 81: "ust", 28: "iy", 20: "ev", 21: "dep", 60: "kor", 67: "kor", 69: "kor", 63: "iykor", 74: "takimkor"}

def sm_oran(L):
    """Bir maçın oran satırları -> (ortalama oran, payı ayıklanmış ihtimal, şirket sayısı); anahtar 'tür çizgi yön'."""
    P = defaultdict(dict)      # (şirket, tür, çizgi) -> {yön: oran}
    for o in L:
        try: v = float(o["value"])
        except (TypeError, ValueError): continue
        if v <= 1 or o.get("stopped"): continue
        t, l = o["market_id"], str(o.get("label") or "")
        if t == 1 and l in ("Home", "Draw", "Away", "1", "X", "2"): P[o["bookmaker_id"], "ms", "0"][{"Home": "1", "Draw": "X", "Away": "2"}.get(l, l)] = v
        elif t == 14 and l in ("Yes", "No"): P[o["bookmaker_id"], "kg", "0"][{"Yes": "Var", "No": "Yok"}[l]] = v
        elif t in SM_TUR:
            tur = SM_TUR[t]; c = o.get("total") or o.get("name")
            if tur == "takimkor":
                if not (k := re.match(r"(Over|Under) ([\d.]+)$", str(o.get("total")))) or l not in "12": continue
                tur = ("evkor", "depkor")[l == "2"]; l, c = k[1], k[2]
            if l not in ("Over", "Under") or not re.fullmatch(r"\d+\.5", str(c)): continue
            P[o["bookmaker_id"], tur, str(c)][{"Over": "Üst", "Under": "Alt"}[l]] = v
    F, Q, S = defaultdict(list), defaultdict(list), set()
    for (b, tur, c), y in P.items():
        if len(y) != (3 if tur == "ms" else 2): continue
        t = sum(1 / v for v in y.values())
        if not 1 < t < 1.25: continue      # eşleşmeyen ya da bayat satır
        S.add(b)
        for k, v in y.items(): F[f"{tur} {c} {k}"].append(v); Q[f"{tur} {c} {k}"].append(1 / v / t)
    o = lambda D: {k: round(sum(v) / len(v), 4) for k, v in D.items()}
    return o(F), o(Q), len(S)

def sportmonks(cek, fut, gun):
    T = os.environ.get("SPORTMONKS_TOKEN", "").strip()
    if not T: raise ValueError("anahtar bekliyor")
    M = []
    for n in range(1, 6):
        b = cek("sportmonks_oran", U_SM.format(gun, gun + dt.timedelta(days=1), n, T))
        if b is None: return None
        d = json.loads(b); M += d.get("data") or []
        if not (d.get("pagination") or {}).get("has_more"): break
    O = {}
    for e in fut:
        Y = []
        for m in M:
            if not e["_l"].startswith(SM_LIG.get(m["league_id"], "?")) or abs(m["starting_at_timestamp"] - e["_t"].timestamp()) > 3600: continue
            ad = {(p.get("meta") or {}).get("location"): p["name"] for p in m["participants"]}; Y.append((ad.get("home", ""), ad.get("away", ""), m))
        h, a = esle(e["HN"], {y[0] for y in Y}), esle(e["AN"], {y[1] for y in Y}); m = next((y[2] for y in Y if y[:2] == (h, a)), None)
        if m:
            F, Q, n = sm_oran(m.get("odds") or [])
            if F: O[str(e["C"])] = {"o": F, "pd": Q, "n": n}
    return O

def kat(x, s):
    """Sportmonks oranlarını Avrupa piyasası görüşüne katar: The Odds API'de olan değer kalır, olmayanlar (korner, takım golü, ilk yarı, eksik maçlar) eklenir."""
    x = {k: (dict(v) if isinstance(v, dict) else v) for k, v in (x or {}).items()}; F, Q = s["o"], s["pd"]
    x["so"], x["pd"] = F, Q; x.setdefault("oran", {}); x.setdefault("n", s["n"])
    if not x.get("ms") and all(f"ms 0 {k}" in Q for k in "1X2"): x["ms"] = {n: Q[f"ms 0 {k}"] for n, k in (("0", "1"), ("1", "X"), ("2", "2"))}; x["oran"].update({k: F[f"ms 0 {k}"] for k in "1X2"})
    for k, v in Q.items():
        t, c, y = k.split(" ")
        if t == "ust" and y == "Üst": x.setdefault("au", {}).setdefault(c, v)
    return x

def dis_oran(x, tur, cizgi, yon):
    """Şirketlerin ortalama oranı. Çifte şans, iki sonucun oranından hesaplanır; kaynakta olmayan tür için None."""
    F = (x or {}).get("oran") or {}; k = f"{tur} {float(cizgi) if cizgi else 0} {yon}"; z = ((x or {}).get("so") or {}).get(k)
    if tur not in ("ms", "ust", "cs", "hnd"): return z
    if tur == "ust" and z and f"{float(cizgi)} {'Over' if yon == 'Üst' else 'Under'}" not in F: return z
    if tur == "ms": return F.get(yon)
    if tur == "hnd": return F.get(f"hnd {float(cizgi)} {yon}")
    if tur == "ust": return F.get(f"{float(cizgi)} {'Over' if yon == 'Üst' else 'Under'}")
    if tur == "cs":
        a, b = (F.get(k) for k in yon.split("-")); return round(1 / (1 / a + 1 / b), 3) if a and b else None

def gol_coz(x):
    """Avrupa'nın maç sonucu ve toplam gol oranlarına en iyi uyan gol beklentisi (ev, dep). Şirketlerin yazmadığı çizgiler bundan hesaplanır."""
    m, au = x.get("ms") or {}, x.get("au") or {}
    if len(m) != 3 or not au: return None
    c = min(au, key=lambda k: abs(au[k] - .5)); N = range(11); f = [math.factorial(k) for k in N]
    def hata(h, a):
        p, q = [math.exp(-h) * h ** k / f[k] for k in N], [math.exp(-a) * a ** k / f[k] for k in N]
        e = d = u = 0
        for i in N:
            for j in N:
                v = p[i] * q[j]; e += v * (i > j); d += v * (i < j); u += v * (i + j > float(c))
        return (e - m["0"]) ** 2 + (d - m["2"]) ** 2 + (u - au[c]) ** 2
    b, s = (1.4, 1.2), .8
    while s > .01:      # örüntü araması: iyileştikçe ilerler, iyileşmeyince adımı yarılar
        y = min(((max(b[0] + i * s, .05), max(b[1] + j * s, .05)) for i in (-1, 0, 1) for j in (-1, 0, 1)), key=lambda z: hata(*z))
        if hata(*y) < hata(*b) - 1e-12: b = y
        else: s /= 2
    return [round(v, 3) for v in b]

def secim_coz(p):
    """'3,5 Alt' -> ('ust', 3.5, 'Alt'); tanımadığı seçimde None"""
    s = lambda v: float(v.replace(",", "."))
    if k := re.match(r"MS ([1X2])", p): return "ms", 0, k[1]
    if k := re.match(r"ÇŞ (\S-\S)", p): return "cs", 0, k[1]
    if k := re.match(r"KG (Var|Yok)", p): return "kg", 0, k[1]
    if k := re.match(r"Hnd \((-?[\d,]+)\) ([12])", p): return "hnd", s(k[1]), k[2]
    if k := re.match(r"(Ev |Dep |İY )?Korner ([\d,]+) (Alt|Üst)", p): return {"Ev ": "evkor", "Dep ": "depkor", "İY ": "iykor"}.get(k[1], "kor"), s(k[2]), k[3]
    if k := re.match(r"(Ev |Dep |İY |Toplam )?([\d,]+) (Alt|Üst)", p): return {"Ev ": "ev", "Dep ": "dep", "İY ": "iy"}.get(k[1], "ust"), s(k[2]), k[3]

def yazilan_oran(x, p):
    """Seçimin dış oranı: (şirket ortalaması, None), yoksa (None, hesaplanan adil oran), o da yoksa (None, None)."""
    z = secim_coz(p)
    if not x or not z: return None, None
    if o := dis_oran(x, *z): return o, None
    q = ihtimal(x, *z); return None, round(100 / q, 2) if q and x.get("plam") else None

# ---------- API-Football: eksik oyuncular (görüş değil bilgi; yüzdeye girmez, Araştırmacı ajan okur) ----------
def eksik(cek, fut, gun):
    K = os.environ.get("API_FOOTBALL_KEY", "").strip()
    if not K: raise ValueError("anahtar bekliyor")
    b = cek("api_football", f"https://v3.football.api-sports.io/injuries?date={gun}", {"x-apisports-key": K})
    if b is None: return None
    d = json.loads(b)
    if d.get("errors"):
        print("api_football yanıtı:", str(d["errors"]).replace(K, "***")[:300])
        raise ValueError("anahtar geçersiz" if "token" in d["errors"] else "ücretsiz plan izin vermiyor" if "plan" in d["errors"] else "plan ya da anahtar hatası")
    F = defaultdict(lambda: defaultdict(dict))
    for x in d["response"]:
        F[x["fixture"]["id"], x["fixture"]["date"]][x["team"]["name"]][x["player"]["name"]] = (x["player"].get("type") or "", x["player"].get("reason") or "")
    O = {}
    for e in fut:
        Y = [t for (_, z), t in F.items() if abs((dt.datetime.fromisoformat(z.replace("Z", "+00:00")) - e["_t"]).total_seconds()) <= 900]
        ad = {n for t in Y for n in t}; R = {}
        for k in ("HN", "AN"):
            n = esle(e[k], ad)
            if n: R[e[k]] = [f"{o} ({'şüpheli' if 'Question' in t else 'yok'}{', ' + s if s else ''})" for q in Y if n in q for o, (t, s) in q[n].items()]
        if R: O[str(e["C"])] = {"eksik": R}
    return O

def bsd_eksik(cek, fut, gun):
    import bsd; return bsd.eksikler(cek, fut, gun)

def kickoff_eksik(cek, fut, gun):
    import kickoff; return kickoff.eksik(cek, fut, gun)

KAYNAK = {"bsd": ("BSD", bsd_eksik), "api_football": ("API-Football", eksik), "kickoff": ("KickoffAPI", kickoff_eksik), "football_analytics": ("Football Analytics", fa), "odds_api": ("Avrupa piyasası", odds), "sportmonks_oran": ("Sportmonks", sportmonks)}

def topla(ev, gun, cek, kaynak, oku, yaz, yol):
    """{maç kodu: {kaynak adı: görüş}}. Başarılı kaynak aynı gün yeniden okunmaz."""
    D = oku(yol, {}); D = D if D.get("gun") == str(gun) else {"gun": str(gun), "kaynak": {}}
    for k, (ad, f) in KAYNAK.items():
        if k in D["kaynak"]: continue
        E = ev if k == "odds_api" else [e for e in ev if e["GT"] == 1]
        yedek = k == "kickoff" and any(z in D["kaynak"] for z in ("bsd", "api_football"))
        if yedek and D.get("kickoff"): continue
        try:
            if yedek:      # asıl kaynak geldi: günde bir kez yalnızca hazır mı diye bakılır
                import kickoff
                if (n := kickoff.yokla(cek, E)) is not None: D["kickoff"] = True; kaynak(k, ok=True, durum="yedek", adet=n)
                continue
            O = f(cek, E, gun)
        except (ValueError, KeyError, TypeError) as h:
            print(f"{k}: {h}"); kaynak(k, ok=False, durum=str(h) if str(h) in ("anahtar bekliyor", "anahtar geçersiz", "ücretsiz plan izin vermiyor", "plan ya da anahtar hatası") else "veri biçimi değişmiş", adet=0); continue
        if O is None: continue      # cek hatayı zaten kaydetti
        D["kaynak"][k] = O; kaynak(k, ok=True, durum="HTTP 200", adet=len(O))
    yaz(yol, D); R = defaultdict(dict)
    for k, O in D["kaynak"].items():
        for c, x in O.items(): R[c][KAYNAK[k][0]] = x
    for G in R.values():
        if (s := G.pop("Sportmonks", None)): G["Avrupa piyasası"] = kat(G.get("Avrupa piyasası"), s)
        if (x := G.get("Avrupa piyasası")) and (g := gol_coz(x)): G["Avrupa piyasası"] = x | {"plam": g}
    return R

def ihtimal(x, tur, cizgi, yon, iy=.45):
    """Görüşün bu seçime verdiği yüzde; kaynak o türü bilmiyorsa None."""
    if tur not in ("ms", "cs", "hnd") and (k := f"{tur} {float(cizgi) if cizgi else 0} {yon}") in x.get("pd", {}) and str(cizgi) not in (x.get("au", {}) if tur == "ust" else {}): return 100 * x["pd"][k]
    if tur.endswith("kor"): return None
    if "lam" in x and "ms" not in x:
        P = lambda k, l: math.exp(-l) * l ** k / math.factorial(k); h, a = x["lam"]
        p = [(i, j, P(i, h) * P(j, a)) for i in range(11) for j in range(11)]; T = lambda f: 100 * sum(v for i, j, v in p if f(i, j))
        if tur == "kg": q = T(lambda i, j: i and j); return q if yon == "Var" else 100 - q
        if tur in ("ust", "iy", "ev", "dep"):
            l = {"ust": h + a, "iy": (h + a) * iy, "ev": h, "dep": a}[tur]; q = 100 * sum(P(k, l) for k in range(int(cizgi) + 1)); return q if yon == "Alt" else 100 - q
        x = {"ms": {"0": T(lambda i, j: i > j) / 100, "1": T(lambda i, j: i == j) / 100, "2": T(lambda i, j: i < j) / 100}}
    if tur == "ust" and str(cizgi) in x.get("au", {}): q = 100 * x["au"][str(cizgi)]; return q if yon == "Üst" else 100 - q
    if tur == "hnd" and str(float(cizgi)) in x.get("hnd", {}): q = 100 * x["hnd"][str(float(cizgi))]; return q if yon == "1" else 100 - q
    m = x.get("ms") or {}
    if tur == "ms" and {"1": "0", "X": "1", "2": "2"}[yon] in m: return 100 * m[{"1": "0", "X": "1", "2": "2"}[yon]]
    if x.get("plam") and tur in ("ust", "iy", "ev", "dep", "kg"): return ihtimal({"lam": x["plam"]}, tur, cizgi, yon, iy)      # şirketlerin yazmadığı çizgi
    if tur == "cs" and len(m) == 3: return 100 * sum(m[k] for k in {"1-X": "01", "1-2": "02", "X-2": "12"}[yon])
