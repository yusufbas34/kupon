"""Haftalık kuponlar -> data/auto/haftalik.json (haftalik.html). Yapay zekâ kullanmaz.

Pazarı pazartesiye bağlayan gece bir kez kurulur, seçimler sonra değişmez; oranlar Nesine maçı açtıkça, sonuçlar maç bittikçe dolar.
Yusuf'un kuralı (29.12.2026): 10 ve üstü korner ortalaması, 1,5 Üst ve İY gol yüzdesi %85 (az çıkarsa %80) üstü takımların maçları; rakip de hesaba girer, kupon başına en çok 20 maç.
Yüzde: lig ortalamasına yarı yarıya çekilmiş son 20 maç gol beklentisi. 66 haftada (7.911 maç, 20 lig) her haftanın ilk 20 maçı: 1,5 Üst beklenen %83,4, gerçek %83,2; İY 0,5 Üst %77,4, %77,9."""
import calendar, datetime as dt, json, math, os, sys, urllib.error, urllib.request
import dis_gorus as dis, korner, kupon as K

YOL = os.path.join(K.AUTO, "haftalik.json")
EN_COK, YETER, EN_AZ, GUCLU = 20, 10, 5, 8      # kupon başına maç, bu sayının altında kalırsa eşik iner, takım başına maç, "en güçlü" bölümü
ESIK = {"korner": (10, 9.5), "ust": (85, 80), "iy": (85, 80)}
AD = {"korner": "Haftalık Korner", "ust": "Haftalık 1,5 Üst", "iy": "Haftalık İlk Yarı Gol"}
LIG = {11: "Türkiye Süper Lig", 107: "Türkiye 1. Lig", 1: "İngiltere Premier Lig", 12: "İngiltere Championship", 3: "İspanya La Liga", 4: "İtalya Serie A", 94: "Almanya 2. Bundesliga", 5: "Almanya Bundesliga", 6: "Fransa Ligue 1", 89: "Fransa Ligue 2",
       14: "Belçika Pro Lig", 2: "Portekiz Premier Lig", 10: "Hollanda Eredivisie", 13: "İskoçya Premiership", 84: "Danimarka Süper Lig", 17: "Suudi Arabistan Pro Lig", 85: "Arjantin", 9: "Brezilya Serie A", 18: "ABD MLS", 26: "İsveç Allsvenskan"}

def pazartesi(t): return t.date() - dt.timedelta(days=t.weekday())
def zaman(m): return dt.datetime.fromisoformat(m["event_date"].replace("Z", "+00:00")).astimezone(K.TSI)

def gol(m, tur):
    """Maçın toplam golü (ust) ya da ilk yarı golü (iy); kayıt yoksa None."""
    v = (m.get("home_score"), m.get("away_score")) if tur == "ust" else (m.get("home_score_ht"), m.get("away_score_ht"))
    return None if None in v else sum(v)

def aday(m, biten, tur, KR):
    """Bir maçın o türdeki hesabı: (iki takımın sayısı, beklenti, seçim, güven) ya da None."""
    h, a = m["home_team_id"], m["away_team_id"]
    if tur == "korner":
        T = [KR.get("takim", {}).get(str(t)) for t in (h, a)]; o = (KR.get("lig", {}).get(str(m["league_id"])) or {}).get("ort", [0])
        if None in T or min(t["g"][0] for t in T) < EN_AZ: return None
        lh, la = o[1:] if o[0] >= 30 else K.KORNER_LIG; b = lh + la + K.KOR_AGIRLIK * (sum(t["g"][1] + t["g"][2] for t in T) / 2 - lh - la)
        c = 8.5      # Nesine 7,5 çizgisini çok kornerli maçların çoğunda açmıyor (29.12.2026)
        return [round(t["g"][1] + t["g"][2], 1) for t in T], b, f"Korner {K.tr(c, 1)} Üst", K.korner_p(b, c, "Üst")
    c = 1.5 if tur == "ust" else .5; V = [[g for q in biten if t in (q["home_team_id"], q["away_team_id"]) and (g := gol(q, tur)) is not None] for t in (h, a)]; L = [g for q in biten[-300:] if (g := gol(q, tur)) is not None]
    if min(map(len, V)) < EN_AZ: return None
    o = sum(L) / len(L); b = o + .5 * (sum(sum(v[-20:]) / len(v[-20:]) for v in V) / 2 - o)
    return [round(100 * sum(g > c for g in v) / len(v)) for v in V], b, "1,5 Üst" if tur == "ust" else "İY 0,5 Üst", K.ust_p(b, c)

def sec(A, tur):
    """A: [(maç, aday)]. Eşiği geçen takımı olan maçlar, beklentisi yüksek olandan başlayarak en çok 20."""
    for e in ESIK[tur]:
        R = [x for x in A if max(x[1][0]) >= e]
        if len(R) >= YETER: break
    return e, sorted(R, key=lambda x: (-x[1][3] if tur != "korner" else 0, -x[1][1]))[:EN_COK]

def kur(simdi, al=korner.al, KR=None):
    """Bu haftanın (pazartesiden pazara) henüz başlamamış maçlarından üç kupon."""
    p = pazartesi(simdi); son = dt.datetime.combine(p + dt.timedelta(days=7), dt.time(), K.TSI); KR = KR or korner.oku(); A = {t: [] for t in AD}; n = 0
    for l in LIG:
        F = [m for m in al(f"/events/?league_id={l}&date_from={simdi.date()}&date_to={p + dt.timedelta(days=7)}&limit=200")["results"] if m["status"] == "notstarted" and simdi + dt.timedelta(minutes=30) <= zaman(m) < son]
        if not F: continue
        n += len(F); B, o = [], 0
        while True:
            d = al(f"/events/?league_id={l}&status=finished&date_from={korner.BAS}&date_to={simdi.date()}&limit=200&offset={o}"); B += [m for m in d["results"] if m["status"] == "finished"]; o += 200
            if not d.get("next"): break
        B.sort(key=lambda m: m["event_date"])
        for m in F:
            for t in AD:
                if (x := aday(m, B, t, KR)): A[t].append((m, x))
    C = []
    for t in AD:
        e, R = sec(A[t], t); G = {m["id"]: s for s, (m, _) in enumerate(R)}
        if len(R) < 2: continue
        C.append(dict(tur=t, ad=AD[t], esik=e, mac=[dict(id=m["id"], lig=m["league_id"], l=LIG[m["league_id"]], ev=m["home_team"], dep=m["away_team"], bas=zaman(m).isoformat(timespec="minutes"), p=x[2], pr=round(x[3]), s=x[0], sira=G[m["id"]] + 1, o=None, kod=None, res="pending", skor=None)
                                                     for m, x in sorted(R, key=lambda x: (x[0]["event_date"], x[0]["id"]))]))
    return dict(hafta=str(p), son=str(p + dt.timedelta(days=6)), hazir=simdi.isoformat(timespec="minutes"), bakilan=n, kupon=C)

def oran_bul(e, p):
    """Nesine maçında seçimin oranı; 1 ise Nesine o seçimi oynatmıyor, pazar açılmadıysa None."""
    mst, c = (48, K.sayi(p.split()[1])) if p.startswith("Korner") else (60, .5) if p.startswith("İY") else (101, 1.5)
    o = next((x["O"] for m in e.get("MA", []) if m.get("MST") == mst and m.get("SOV") == c for x in m["OCA"] if x["N"] == 2), None); return o or None

def oranla(H, ev, KR, simdi):
    """Nesine'nin açtığı maçların adı, kodu ve oranı; maç başlayınca donar."""
    for i in (i for c in H["kupon"] for i in c["mac"] if i["res"] == "pending"):
        bas = dt.datetime.fromisoformat(i["bas"])
        if bas <= simdi: continue
        r = dict(korner.LIG)[i["lig"]]; ad = {t["ad"] for t in KR.get("takim", {}).values() if t["l"] == i["lig"]} | {i["ev"], i["dep"]}; bul = lambda a: (b := korner.TAKMA.get(a, a)) in ad and b or korner.esle(b, ad)
        e = next((e for e in ev if (e["C"] == i["kod"] if i["kod"] else e["GT"] == 1 and abs(e["_t"] - bas) < dt.timedelta(hours=30) and korner.re.match(r, e["_l"].strip()) and (bul(e["HN"]), bul(e["AN"])) == (i["ev"], i["dep"]))), None)
        if e: i.update(kod=e["C"], m=f"{e['HN']} – {e['AN']}", bas=e["_t"].isoformat(timespec="minutes"), o=oran_bul(e, i["p"]) or i["o"])

def sonucla(H, simdi, al=korner.al):
    """Biten maçlar: 90 dakika skoru, ilk yarı skoru ya da toplam korner. Oynanmayan maç iptal sayılır."""
    B = [i for c in H["kupon"] for i in c["mac"] if i["res"] == "pending" and simdi - dt.datetime.fromisoformat(i["bas"]) > dt.timedelta(minutes=110)]
    if not B: return
    M = {}
    for l in {i["lig"] for i in B}:
        for m in al(f"/events/?league_id={l}&date_from={H['hafta']}&date_to={dt.date.fromisoformat(H['son']) + dt.timedelta(days=1)}&limit=200")["results"]: M[m["id"]] = m
    KN = {}
    for i in B:
        m = M.get(i["id"]); gec = simdi - dt.datetime.fromisoformat(i["bas"]) > dt.timedelta(hours=36)
        if not m or m["status"] in ("postponed", "cancelled", "canceled", "abandoned"):
            if m or gec: i["res"] = "void"
            continue
        if m["status"] != "finished": continue
        if i["p"].startswith("Korner"):
            if i["id"] not in KN:
                s = al(f"/events/{i['id']}/stats/").get("stats") or {}; KN[i["id"]] = [(s.get(x) or {}).get("corner_kicks") for x in ("home", "away")]
            v, c, y = KN[i["id"]], K.sayi(i["p"].split()[1]), "{} korner"
            if None in v:
                if gec: i["res"] = "void"
                continue
            n = sum(v); i["skor"] = f"{n} korner"
        else:
            iy = i["p"].startswith("İY"); n = gol(m, "iy" if iy else "ust"); c = .5 if iy else 1.5
            if n is None: continue
            i["skor"] = f"İY {m['home_score_ht']}-{m['away_score_ht']}" if iy else f"{m['home_score']}-{m['away_score']}"
        i["res"] = "won" if n > c else "lost"

SM = {8: 1, 82: 5, 501: 13, 271: 84}      # Sportmonks lig kimliği -> BSD lig kimliği
def sm_mac(H):
    """Haftanın Sportmonks maçları (korner ve ilk yarı oranları için). Anahtar yalnızca sunucudadır; yoksa ya da kaynak düşerse boş."""
    T = os.environ.get("SPORTMONKS_TOKEN", "").strip(); M = []
    for n in range(1, 6 if T else 1):
        b = K.cek("sportmonks_oran", dis.U_SM.format(H["hafta"], dt.date.fromisoformat(H["son"]) + dt.timedelta(days=1), n, T))
        if b is None: break
        d = json.loads(b); M += d.get("data") or []
        if not (d.get("pagination") or {}).get("has_more"): break
    return M

def dis_oranla(H, simdi, al=korner.al, SMM=()):
    """Seçimlerin dış bahis şirketlerindeki ortalama oranı (x): 1,5 Üst BSD'den, korner ve ilk yarı Sportmonks'tan."""
    for i in (i for c in H["kupon"] for i in c["mac"] if i["res"] == "pending"):
        bas = dt.datetime.fromisoformat(i["bas"]); v = None
        if bas <= simdi: continue
        if i["p"] == "1,5 Üst": v = (al(f"/events/{i['id']}/odds/").get("odds") or {}).get("over_15_goals")
        else:
            Y = [(next((p["name"] for p in m["participants"] if (p.get("meta") or {}).get("location") == "home"), ""), next((p["name"] for p in m["participants"] if (p.get("meta") or {}).get("location") == "away"), ""), m) for m in SMM if SM.get(m["league_id"]) == i["lig"] and abs(m["starting_at_timestamp"] - bas.timestamp()) <= 3600]
            z = dis.esle(i["ev"], {y[0] for y in Y}), dis.esle(i["dep"], {y[1] for y in Y}); m = next((y[2] for y in Y if y[:2] == z), None)
            if m: v = dis.sm_oran(m.get("odds") or [])[0].get("iy 0.5 Üst" if i["p"].startswith("İY") else "kor 8.5 Üst")
        if v and v > 1: i["x"] = round(v, 2)

U_OA = "https://api.the-odds-api.com/v4/sports/{}/events{}?apiKey={}"
def oa(sp, yol="", ek=""):
    """The Odds API -> (yanıt, kalan hak, bu ay kullanılan hak). Maç listesi ve boş yanıt haktan düşmez."""
    with urllib.request.urlopen(U_OA.format(sp, yol, os.environ.get("ODDS_API_KEY", "").strip()) + ek, timeout=20) as r:
        return json.load(r), *(int(float(r.headers.get("x-requests-" + k) or 0)) for k in ("remaining", "used"))

def bos_doldur(H, simdi, sor=oa):
    """Öteki kaynakların oran vermediği korner ve ilk yarı seçimlerini The Odds API'den tamamlar; başlamasına 3 gün kalanlar, bulunan oran bir daha sorulmaz.
    Ayın kalan günlerine günlük kuponların hakkı ayrılır. Şirketler başka çizgi yazıyorsa seçim başına en çok 2 kez sorulur (o yanıt haktan düşer)."""
    G = {}
    for i in (i for c in H["kupon"] for i in c["mac"] if i["res"] == "pending" and not i.get("x") and i.get("xs", 0) < 2 and i["p"] != "1,5 Üst"):
        if simdi < (b := dt.datetime.fromisoformat(i["bas"])) <= simdi + dt.timedelta(days=3) and (s := dis.lig(i["l"])[1]): G.setdefault(s, []).append((i, b))
    bul = n = 0; kalan = None
    for s, L in G.items():
        M, kalan, kul = sor(s); ay = calendar.monthrange(simdi.year, simdi.month)[1]; ayir = kul / simdi.day * (ay - simdi.day)
        for i, b in L:
            Y = [m for m in M if abs((dt.datetime.fromisoformat(m["commence_time"].replace("Z", "+00:00")) - b).total_seconds()) <= 3600]
            h, a = dis.esle(i["ev"], {m["home_team"] for m in Y}), dis.esle(i["dep"], {m["away_team"] for m in Y})
            m = next((m for m in Y if (m["home_team"], m["away_team"]) == (h, a)), None)
            if not m: continue
            pz, cz = ("alternate_totals_h1", .5) if i["p"].startswith("İY") else ("alternate_totals_corners", 8.5)
            for bolge in ("eu", "uk"):
                if kalan - ayir < 1: print(f"haftalık dış oran: hak günlük kuponlara ayrıldı ({kalan} kaldı)"); return bul
                d, kalan, _ = sor(s, f"/{m['id']}/odds", f"&regions={bolge}&markets={pz}&oddsFormat=decimal"); n += 1
                Q = [o for k in d.get("bookmakers") or [] for q in k["markets"] if q["key"] == pz for o in q["outcomes"] if o["price"] > 1]
                V = [o["price"] for o in Q if o["name"] == "Over" and o.get("point") == cz]
                if V: i["x"] = round(sum(V) / len(V), 2); bul += 1
                elif Q: i["xs"] = i.get("xs", 0) + 1
                if Q: break
    if n: print(f"haftalık dış oran (The Odds API): {n} soru, {bul} oran bulundu, {kalan} hak kaldı")
    return bul

def deger(L, k):
    """Yusuf'un kuralı (29.12.2026): iç değer (k="o") yalnızca Nesine, dış değer (k="x") yalnızca dış bahis oranlarının çarpımı; oranı olmayan maç 1 sayılır. -> [değer, oranı olan maç]"""
    V = [i[k] for i in L if (i.get(k) or 0) > 1]; return [round(math.prod(V), 2), len(V)]

def ozetle(H):
    """Her kuponun durumu, değeri, güven ortalaması ve birlikte tutma ihtimali; ayrıca en güçlü 8 maçın aynı hesabı."""
    for c in H["kupon"]:
        for ad, L in (("hepsi", c["mac"]), ("guclu", [i for i in c["mac"] if i["sira"] <= GUCLU])):
            V = [i for i in L if i["res"] != "void"]; r = [i["res"] for i in V]
            c[ad] = dict(n=len(L), pr=round(100 * math.prod(i["pr"] / 100 for i in V), 1), ort=round(sum(i["pr"] for i in V) / len(V), 1) if V else None, ic=deger(V, "o"), dis=deger(V, "x"),
                         tutan=r.count("won"), yatan=r.count("lost"), res="lost" if "lost" in r else "pending" if "pending" in r else "won" if r else "void")

def main():
    simdi = K.simdi(); D = K.oku(YOL, {"haftalar": []}); HL = D["haftalar"]; KR = korner.oku()
    if not any(h["hafta"] == str(pazartesi(simdi)) for h in HL):
        h = kur(simdi, KR=KR)
        if h["bakilan"]: HL.insert(0, h); print(f"haftalık kuponlar kuruldu: {h['bakilan']} maç, " + ", ".join(f"{c['ad']} {len(c['mac'])}" for c in h["kupon"]))
    A = [h for h in HL if any(i["res"] == "pending" for c in h["kupon"] for i in c["mac"])]
    if A and (ev := K.bulten()):
        for h in A: oranla(h, ev, KR, simdi)
    for h in A:
        try: sonucla(h, simdi)
        except (korner.Doldu, OSError, KeyError, TypeError) as x: print("haftalık sonuç:", type(x).__name__, x)
        try: dis_oranla(h, simdi, SMM=sm_mac(h))
        except (korner.Doldu, OSError, KeyError, TypeError, ValueError) as x: print("haftalık dış oran:", type(x).__name__, x)
        if os.environ.get("ODDS_API_KEY", "").strip():
            try: bos_doldur(h, simdi)
            except (OSError, KeyError, TypeError, ValueError) as x: print("haftalık dış oran (The Odds API):", type(x).__name__, getattr(x, "code", ""))
    for h in HL: ozetle(h)
    D["haftalar"] = HL[:12]; D["zaman"] = simdi.isoformat(timespec="minutes"); K.yaz(YOL, D)

if __name__ == "__main__": main()
