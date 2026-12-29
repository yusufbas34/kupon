"""Dış oranı boş kalan seçimleri tamamlar (Yusuf, 29.12.2026: "ulaşamadığımız her dış bahis için yapalım"). Günlük kupon ve haftalık kupon birlikte kullanır.

Önce BSD (ücretsiz: gol çizgisi, KG, maç sonucu, çifte şans), sonra The Odds API'nin maç başı pazarları (korner, ilk yarı, takım golü, handikap ve kalanlar).
The Odds API'de maç listesi ve boş yanıt haktan düşmez. Güven yüzdesine girmez, yalnızca dış oran olarak yazılır. Sonuç data/auto/bosluk.json'da durur, bulunan bir daha sorulmaz."""
import calendar, datetime as dt, json, os, time, urllib.error, urllib.request
import dis_gorus as dis

U = "https://api.the-odds-api.com/v4/sports/{}/events{}?apiKey={}"
PAZAR = {"kor": "alternate_totals_corners", "evkor": "alternate_team_totals_corners", "depkor": "alternate_team_totals_corners", "iy": "alternate_totals_h1", "ust": "alternate_totals",
         "ev": "alternate_team_totals", "dep": "alternate_team_totals", "kg": "btts", "ms": "h2h", "cs": "h2h", "hnd": "alternate_spreads"}
DENE = 3      # şirketler yalnızca başka çizgi yazıyorsa yanıt haktan düşer: günde bir, toplam en çok bu kadar

KOR_GUN = 2     # şirketler uzak maçta tek korner çizgisi yazıyor, ötekileri maça yakın açıyor (29.12.2026)

def oa(sp, yol="", ek=""):
    """The Odds API -> (yanıt, kalan hak, bu ay kullanılan hak)."""
    for d in (1, 0):
        try:
            time.sleep(.3)
            with urllib.request.urlopen(U.format(sp, yol, os.environ.get("ODDS_API_KEY", "").strip()) + ek, timeout=20) as r:
                return json.load(r), *(int(float(r.headers.get("x-requests-" + k) or 0)) for k in ("remaining", "used"))
        except urllib.error.HTTPError as h:
            if h.code != 429 or not d: raise
            time.sleep(3)      # hız sınırı: bekleyip bir kez daha

def cs(F, y):
    a, b = (F.get(k) for k in y.split("-")); return round(1 / (1 / a + 1 / b), 3) if a and b else None

def oku(Q, z, h, a):
    """Pazar satırlarından (şirket başına liste) seçimin ortalama oranı."""
    tur, c, y = z; ort = lambda f: (lambda V: sum(V) / len(V) if V else None)([o["price"] for o in Q if o["price"] > 1 and f(o)])
    if tur in ("ms", "cs"):
        F = {"1": ort(lambda o: o["name"] == h), "X": ort(lambda o: o["name"] == "Draw"), "2": ort(lambda o: o["name"] == a)}; return F[y] if tur == "ms" else cs(F, y)
    if tur == "kg": return ort(lambda o: o["name"] == {"Var": "Yes", "Yok": "No"}[y])
    if tur == "hnd": return ort(lambda o: o["name"] == (h if y == "1" else a) and o.get("point") == (c if y == "1" else -c))      # çizgi ev sahibinin handikabıdır
    t = {"ev": h, "evkor": h, "dep": a, "depkor": a}.get(tur); return ort(lambda o: o["name"] == {"Üst": "Over", "Alt": "Under"}[y] and o.get("point") == c and (not t or o.get("description") == t))

def sor(L, simdi, ayir=True, al=oa):
    """L: [{l, ev, dep, bas, p, r}]; r seçimin deneme kaydıdır (xs, xg). Bulunanlar {sıra: oran}. ayir: ayın kalan günlerine günlük kuponların hakkını bırak."""
    G, B = {}, {}; n = 0; kalan = None
    for q, i in enumerate(L):
        z = dis.secim_coz(i["p"]); s = dis.lig(i["l"])[1]
        if s and z and z[0] in PAZAR and simdi < i["bas"] <= simdi + dt.timedelta(days=KOR_GUN if z[0].endswith("kor") else 8) and i["r"].get("xs", 0) < DENE and i["r"].get("xg") != str(simdi.date()): G.setdefault(s, []).append((q, i, z))
    for s, X in G.items():
        try: M, kalan, kul = al(s)
        except OSError as h: print("boş dış oran:", s, type(h).__name__, getattr(h, "code", "")); continue
        pay = kul / simdi.day * (calendar.monthrange(simdi.year, simdi.month)[1] - simdi.day) if ayir else 0; yanit = {}
        for q, i, z in X:
            Y = [m for m in M if abs((dt.datetime.fromisoformat(m["commence_time"].replace("Z", "+00:00")) - i["bas"]).total_seconds()) <= 3600]
            h, a = dis.esle(i["ev"], {m["home_team"] for m in Y}), dis.esle(i["dep"], {m["away_team"] for m in Y})
            m = next((m for m in Y if (m["home_team"], m["away_team"]) == (h, a)), None); pz = PAZAR[z[0]]
            if not m: continue
            for bolge in ("eu", "uk"):
                k = (m["id"], pz, bolge)
                if k not in yanit:
                    if kalan - pay < 1: print(f"boş dış oran: hak yetmiyor ({kalan} kaldı, {round(pay)} günlük kuponlara ayrıldı)"); return B
                    try: d, kalan, _ = al(s, f"/{m['id']}/odds", f"&regions={bolge}&markets={pz}&oddsFormat=decimal"); n += 1
                    except OSError as e: print("boş dış oran:", pz, type(e).__name__, getattr(e, "code", "")); break
                    yanit[k] = [o for b in d.get("bookmakers") or [] for r in b["markets"] if r["key"] == pz for o in r["outcomes"]]
                if v := oku(yanit[k], z, h, a): B[q] = v; break
                if yanit[k]: i["r"].update(xs=i["r"].get("xs", 0) + 1, xg=str(simdi.date())); break
    if n: print(f"boş dış oran (The Odds API): {n} soru, {len(B)} oran bulundu, {kalan} hak kaldı")
    return B

def bsd_oran(O, p):
    z = dis.secim_coz(p)
    if not z: return None
    tur, c, y = z; F = {"1": O.get("home_win"), "X": O.get("draw"), "2": O.get("away_win")}
    v = F[y] if tur == "ms" else cs(F, y) if tur == "cs" else O.get(f"btts_{'yes' if y == 'Var' else 'no'}") if tur == "kg" else O.get(f"{'over' if y == 'Üst' else 'under'}_{str(c).replace('.', '')}_goals") if tur == "ust" else None
    return v if v and v > 1 else None

def bsd_sor(L, cek):
    """BSD'nin ortalama oranları: {sıra: oran}. Basketbolda yoktur."""
    import bsd
    A = {q: i for q, i in enumerate(L) if (dis.secim_coz(i["p"]) or [""])[0] in ("ms", "cs", "kg", "ust") and not (dis.lig(i["l"])[1] or "").startswith("basketball")}; B = {}; O = {}
    Y = bsd.bul(cek, {q: (i["ev"], i["dep"], i["bas"]) for q, i in A.items()}) or {}
    for q, m in Y.items():
        if m["id"] not in O: O[m["id"]] = (bsd.al(cek, f"/events/{m['id']}/odds/") or {}).get("odds") or {}
        if v := bsd_oran(O[m["id"]], A[int(q)]["p"]): B[int(q)] = v
    return B

def doldur(kupon, D, ev, simdi, cek, al=oa):
    """Günlük kuponlar. kupon: seçim listesi; D: bosluk.json (yalnızca bugün), {"kod|seçim": {x, xs, xg}}. Dolan kayıtları D'ye yazar."""
    E = {str(e["C"]): e for e in ev}; L = []
    for i in kupon:
        if not (e := E.get(str(i.get("code")))) or e["_t"] <= simdi: continue
        r = D.setdefault(f"{i['code']}|{i['p']}", {})
        if not r.get("x") and all(q["r"] is not r for q in L): L.append(dict(l=e["_l"], ev=e["HN"], dep=e["AN"], bas=e["_t"], p=i["p"], r=r))
    if not L: return
    try: B = bsd_sor(L, cek)
    except (OSError, KeyError, TypeError, ValueError) as h: print("boş dış oran (BSD):", type(h).__name__); B = {}
    for q, v in B.items(): L[q]["r"]["x"] = round(v, 2)
    K = [i for i in L if not i["r"].get("x")]
    if K and (al is not oa or os.environ.get("ODDS_API_KEY", "").strip()):
        for q, v in sor(K, simdi, False, al).items(): K[q]["r"]["x"] = round(v, 2)
    print(f"boş dış oran: {len(L)} seçimin {sum(bool(i['r'].get('x')) for i in L)} tanesi doldu; boş: " + (", ".join(f"{i['ev']}–{i['dep']} {i['p']}" for i in L if not i["r"].get("x")) or "yok"))
