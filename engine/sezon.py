"""Bu sezonun maçları -> data/arsiv/sezon-2627.csv (kupon.py arsiv_oku okur, istatistik.html gösterir).

iddaa.com    iki takımın son 20 maçı zaten her sabah çekiliyor; seçili liglerdeki sonuçlar burada birikir.
Sportmonks   (SPORTMONKS_TOKEN) planımızdaki 4 ligin bütün sezonu: skor, korner, ilk yarı korneri ve sarı kart. Yalnızca yeni maçlar çekilir.
Kullanılmayanlar: istatistik.nesine.com (robots.txt otomatik okumayı kapatıyor), football-data.co.uk (Claude'u adıyla engelliyor, botla veri çekimini istemiyor)."""
import csv, datetime as dt, json, os

SEZON, BAS = "2627", dt.date(2026, 7, 15)
U_OL = "https://api.openligadb.de/getmatchdata/{}/2026"      # açık veri, anahtarsız; 1. Bundesliga Sportmonks'tan geliyor
OL = {"bl2": "D2"}
U_SM = "https://api.sportmonks.com/v3/football/fixtures/{}?include={}&per_page=50&page={}{}&api_token={}"
SM = {8: "E0", 82: "D1", 501: "SC0", 271: "DK"}; LIG = {"E0": "İngiltere Premier Lig", "D1": "Almanya Bundesliga", "SC0": "İskoçya Premiership", "DK": "Danimarka Süper Lig", "D2": "Almanya Bundesliga 2"}
SM_ALAN = ["tarih", "lig", "ev", "dep", "iy_ev", "iy_dep", "ms_ev", "ms_dep", "iyk_ev", "iyk_dep", "k_ev", "k_dep", "s_ev", "s_dep"]
gun_ = dt.date.fromisoformat

def sm_satir(x):
    """Sportmonks maçı -> SM_ALAN satırı; bitmemiş ya da eksikse None."""
    P = {(p.get("meta") or {}).get("location"): p for p in x.get("participants") or []}; h, a = P.get("home"), P.get("away")
    if not h or not a or x["league_id"] not in SM: return None
    S = {(s["description"], s["score"]["participant"]): s["score"]["goals"] for s in x.get("scores") or []}; K = {}
    for p in x.get("periods") or []:
        for s in p.get("statistics") or []:
            if s["type_id"] in (34, 84): K[p.get("description"), s["type_id"], s["participant_id"]] = s["data"]["value"]
    y = lambda per, tip, t: K.get((per, tip, t["id"]))
    v = [y("1st-half", 34, h), y("1st-half", 34, a), y("2nd-half", 34, h), y("2nd-half", 34, a)]
    g = [S.get((d, t)) for d in ("1ST_HALF", "2ND_HALF") for t in ("home", "away")]
    if None in v or None in g: return None
    s = [sum(y(per, 84, t) or 0 for per in ("1st-half", "2nd-half")) for t in (h, a)]
    return [x["starting_at"][:10], SM[x["league_id"]], h["name"], a["name"], *g, v[0], v[1], v[0] + v[2], v[1] + v[3], *s]

def sm_cek(cek, eski, gun):
    """Son kayıttan bu yana biten maçlar (en çok 100 günlük dilimler)."""
    T = os.environ.get("SPORTMONKS_TOKEN", "").strip()
    if not T: return eski
    R = {tuple(r[:4]): r for r in eski}; b = max((gun_(r[0]) for r in eski), default=BAS) - dt.timedelta(days=4)
    while b <= gun:
        s = min(b + dt.timedelta(days=90), gun)
        for n in range(1, 30):
            y = cek("sportmonks", U_SM.format(f"between/{b}/{s}", "participants;scores;periods.statistics", n, "", T))
            if y is None: return list(R.values())
            d = json.loads(y)
            for x in d.get("data") or []:
                if (z := sm_satir(x)): R[tuple(map(str, z[:4]))] = list(map(str, z))
            if not (d.get("pagination") or {}).get("has_more"): break
        b = s + dt.timedelta(days=1)
    return sorted(R.values())

def ol_satir(x, lig):
    """OpenLigaDB maçı -> arşiv satırı (sonuç türü 2 maç sonu, 1 ilk yarı); eksikse None."""
    R = {r["resultTypeID"]: (r["pointsTeam1"], r["pointsTeam2"]) for r in x.get("matchResults") or []}
    if not x.get("matchIsFinished") or 1 not in R or 2 not in R or R[1][0] > R[2][0] or R[1][1] > R[2][1]: return None
    t = x["matchDateTime"][:10]; h, a = x["team1"]["teamName"], x["team2"]["teamName"]
    return [t, f"{lig}|{t}|{h}|{a}", LIG[lig], h, a, *map(str, R[1] + R[2]), "", "", ""]

def ogren(F, ad, M):
    """Nesine adı <-> kaynak adı: isim değil maç sonuçları eşleştirir (tarih ±1, saha, skor). M: [(Nesine adı, tarih, evde mi, attı, yedi)].
    En az 4 ortak sonuç ve kaynak takımının o dönemdeki maçlarının %80'i tutmalı."""
    T = {}
    for f in F:
        d = f[1].split("|"); g = gun_(f[0]).toordinal(); h, a = int(f[7]), int(f[8])
        T.setdefault((d[0], d[2]), []).append((g, 1, h, a)); T.setdefault((d[0], d[3]), []).append((g, 0, a, h))
    N = {}
    for n, t, ic, x, y in M: N.setdefault(n, set()).add((gun_(t).toordinal(), int(ic), x, y))
    yeni = 0
    for n, R in N.items():
        ilk, son = min(r[0] for r in R), max(r[0] for r in R); P = []
        for k, L in T.items():
            L = [m for m in L if ilk <= m[0] <= son]; v = sum(any((m[0] + d, *m[1:]) in R for d in (-1, 0, 1)) for m in L)
            if v >= 4 and v >= .8 * len(L): P.append((v, k))
        if len(P) == 1 and ad.get("|".join(P[0][1])) != n: ad["|".join(P[0][1])] = n; yeni += 1
    return yeni

def ayni(f, r):
    """Aynı maç mı? Bir takım iki gün içinde iki maç oynamaz; tek adın tutması yeter."""
    return abs((gun_(f[0]) - gun_(r[0])).days) <= 1 and (f[3] == r[3] or f[4] == r[4]) and f[5:9] == r[5:9]

def oku_csv(y):
    if not os.path.exists(y): return []
    with open(y, encoding="utf8", newline="") as f: return list(csv.reader(f))[1:]

def yaz_csv(y, bas, R):
    with open(y, "w", encoding="utf8", newline="") as f: w = csv.writer(f, lineterminator="\n"); w.writerow(bas); w.writerows(R)

def dene(liste, gun, cek_ham, simdi):
    """Listedeki açık kaynakları her sabah bir kez yoklar. Reddeden ya da izin vermeyen site denenmez."""
    R = {}
    for k in liste:
        if k.get("deneme"): kod, n = cek_ham(k["deneme"].format(gun=gun)); R[k["ad"]] = dict(ok=kod == 200 and n > 100, kod=kod, bayt=n, zaman=simdi)
    return R

def guncelle(klasor, alan, gun, GM, takim, cek, kaynak, oku, yaz):
    """GM: iddaa.com geçmişi {kod: maçlar}; takim: bugün oynayan takımların Nesine adları. Sportmonks günde bir kez çekilir."""
    y, ys, ya = (os.path.join(klasor, a) for a in (f"sezon-{SEZON}.csv", f"sportmonks-{SEZON}.csv", "adlar.json"))
    D = oku(ya, {}); ad = D.get("ad", {}); S = oku_csv(ys); R = [r for L in GM.values() for r in L]
    if D.get("gun") != str(gun) and os.environ.get("SPORTMONKS_TOKEN", "").strip():
        n = len(S); S = sm_cek(cek, S, gun); D["gun"] = str(gun)
        if len(S) > n: yaz_csv(ys, SM_ALAN, S)
        kaynak("sportmonks", ok=True, durum="HTTP 200", adet=len(S))
    F = []
    for r in S:
        z = dict(zip(SM_ALAN, r)); k = lambda a: f"{z[a + '_ev']}/{z[a + '_dep']}"
        F.append([z["tarih"], f"{z['lig']}|{z['tarih']}|{z['ev']}|{z['dep']}", LIG[z["lig"]], z["ev"], z["dep"], z["iy_ev"], z["iy_dep"], z["ms_ev"], z["ms_dep"], "", "", f"1:{k('k')} 3:{k('s')} 201:{k('iyk')}"])
    for k, lig in OL.items():
        if (b := cek("openligadb", U_OL.format(k))): O = [z for x in json.loads(b) if (z := ol_satir(x, lig))]; F += O; kaynak("openligadb", ok=True, durum="HTTP 200", adet=len(O))
    M = [(t, r["tarih"], r["ev"] == t, *((r["ms_ev"], r["ms_dep"]) if r["ev"] == t else (r["ms_dep"], r["ms_ev"]))) for r in R for t in (r["ev"], r["dep"]) if t in takim]
    n = ogren(F, ad, M) if F else 0
    for f in F: d = f[1].split("|"); f[3], f[4] = ad.get(f"{d[0]}|{d[2]}", d[2]), ad.get(f"{d[0]}|{d[3]}", d[3])
    G = {}
    for f in F: G.setdefault(f[0], []).append(f)
    komsu = lambda r: [f for d in (-1, 0, 1) for f in G.get(str(gun_(r[0]) + dt.timedelta(days=d)), [])]
    I = [f for f in oku_csv(y) if f[1].startswith("i|")]
    I = [[r["tarih"], f"i|{r['tarih']}|{r['ev']}|{r['dep']}", r["lig"], r["ev"], r["dep"], *(str(r[k]) for k in alan[5:9]), "", "", ""] for r in R if r.get("lig") and gun_(r["tarih"]) >= BAS] + I
    for r in I:      # yeni kayıt önce: takımın Nesine adı öğrenildiyse eski adlı kopya düşer
        if not any(ayni(f, r) for f in komsu(r)): F.append(r); G.setdefault(r[0], []).append(r)
    if not F: return
    yaz_csv(y, alan, sorted(F)); D["ad"] = dict(sorted(ad.items())); yaz(ya, D)
    print(f"sezon arşivi: {len(F)} maç ({len(S)} tanesinde korner), {len(ad)} takım adı eşleşti ({n} yeni)")
