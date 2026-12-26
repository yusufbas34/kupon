"""Kupon motoru: veri toplar, kuralları uygular, taslak kupon ve kısa özet üretir. Yapay zekâ kullanmaz.

  python3 engine/kupon.py sabah               bülten + model -> data/auto/<gün>.json, ozet.md, kaynaklar.json
  python3 engine/kupon.py sonuc               biten maçlar   -> data/auto/sonuc.json
  python3 engine/kupon.py oran                kupondaki seçimlerin son oranı -> data/auto/oran.json
  python3 engine/kupon.py yayinla LADDER [YORUM] CIKTI_KLASORU
                                              yorumlanmış taslak -> site dosyası + ladder/current yazımı + SNAP satırı
  python3 engine/kupon.py karne | kasa LADDER  tutma karnesi | oynanan kuponların birim cinsinden durumu
Kurallar: sadece okuma, bahis yok, para yok. Reddeden siteye (403/429) aynı çalışmada tekrar gidilmez."""
import csv, datetime as dt, glob, gzip, json, math, os, re, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dis_gorus as dis

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERI = os.path.join(KOK, "data"); AUTO = os.path.join(VERI, "auto"); ARSIV = os.path.join(VERI, "arsiv")
TSI = dt.timezone(dt.timedelta(hours=3))
AY = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
KURAL = dict(kupon=5, mac=2, pr_min=60, pr_ust=70, oran_min=1.06, kupon_oran=(1.10, 1.80), basket_oran=1.25, fark=8)
NESINE = {"Origin": "https://www.nesine.com", "Referer": "https://www.nesine.com/"}
U_BULTEN = "https://bulten.nesine.com/api/bulten/getprebultenfull"
U_SKOR = "https://ls.nesine.com/api/v2/LiveScore/GetMatchDetailByCodeList"
U_GECMIS = "https://statisticsv2.iddaa.com/statistics/soccer/recent-matches/{}?matchHistoryType={}&isOnlyCurrentTournament=false"
U_LAB = "https://batuhanlgn.github.io/iddaa-lab/"

simdi = lambda: dt.datetime.now(TSI)
damga = lambda t: f"{t.day} {AY[t.month-1]} {t:%H.%M}"
tr = lambda x, n=2: f"{x:.{n}f}".replace(".", ",")
sayi = lambda s: float(str(s).replace(",", "."))

# Yusuf'un seçtiği ligler (25.12.2026). Nesine adı baştan eşleşir; ", Şampiyonluk Turu" gibi ekler sayılır.
LIG = {1: r"Türkiye (Süper Ligi?|1\. Lig)|İngiltere (Premier Lig|Championship)|İspanya La Liga|İtalya Serie A|Almanya (Bundesliga( 2)?|2\. Bundesliga)|"
          r"Fransa Ligue [12]|Portekiz (Premier Lig|Liga Portugal)|Belçika Pro Lig|Hollanda Eredivisie|İskoçya Premiership|Danimarka S[uü]per ?[Ll]ig[ai]?|İsveç Allsvenskan|"
          r"Suudi Arabistan Pro Lig|UEFA (Şampiyonlar|Şamp\.|Avrupa|Konferans) Ligi|"
          r"Brezilya S[eé]rie? A|Arjantin (Liga Profesional|Profesyonel Lig[ai]?|Premier Lig[ai]?|S[uü]per ?[Ll]ig[ai]?|Primera( Division)?|Ligi)|((ABD|Amerika) )?(MLS|Major League Soccer)( Ligi)?",
       2: r"NBA|((ABD|Amerika) )?WNBA|Euro[Ll]eague|Euro[Cc]up|(FIBA )?(Basketbol )?Şampiyonlar Ligi|FIBA (Avrupa|Europe)[^,]*|"
          r"Türkiye (Sigorta )?(Erkekler )?Basketbol Süper Ligi|İspanya (Basketbol Ligi|(Liga )?ACB|Liga Endesa)|İtalya (Basketbol Ligi|(Lega )?Serie A)|Fransa (Basketbol Ligi|Pro A|(Betclic )?[EÉ]lite)|"
          r"Yunanistan (Basketbol Ligi|A1)|ABA Lig[ai]|Almanya (Basketbol Ligi|BBL|Basketbol Bundesliga)|Litvanya (Basketbol Ligi|LKL)( LKL)?|İsrail (Basketbol (Süper )?Ligi|Süper Ligi|Winner Lig[ai]?)|"
          r"Avustralya (Basketbol Ligi|NBL)|Çin (CBA|Basketbol Ligi)( CBA)?|Japonya (B\. ?Ligi?|Basketbol Ligi)"}
YAKIN = r"Brezilya|Arjantin|ABD|Amerika|MLS|WNBA|Litvanya|İsrail|FIBA"      # bültende henüz adını görmediğimiz liglerin ülkeleri; eşleşmeyen ad kayda geçer
def lig_uygun(e): return bool(re.match(rf"({LIG[e['GT']]})\s*(\(Basketbol\)\s*)?(,|$)", e["_l"])) and not re.search("Kadın|Genç|U19|U21", e["_l"])

def oku(yol, yoksa=None):
    try:
        with open(yol, encoding="utf8") as f: return json.load(f)
    except FileNotFoundError: return yoksa

def yaz(yol, d):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf8") as f: json.dump(d, f, ensure_ascii=False, indent=1)

# ---------- kaynaklar ----------
def kaynak(ad, **k):
    """Kaynak durumunu kaydeder; kaynaklar.html bu dosyayı gösterir."""
    y = os.path.join(AUTO, "kaynaklar.json"); d = oku(y, {})
    e = d.setdefault(ad, {}); e.update(k, denendi=simdi().isoformat(timespec="minutes"))
    if k.get("ok"): e["basarili"] = e["denendi"]
    yaz(y, d)

def cek(ad, url, basliklar=None, govde=None):
    h = {"Accept-Encoding": "gzip", "User-Agent": "Mozilla/5.0", **(basliklar or {})}
    if govde is not None: govde = json.dumps(govde).encode(); h["Content-Type"] = "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, govde, h), timeout=60) as r:
            b = r.read()
            return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
    except Exception as e:
        kod = getattr(e, "code", 0)
        kaynak(ad, ok=False, durum=f"HTTP {kod}" if kod else type(e).__name__, adet=0)
        print(f"{ad}: alınamadı ({e})"); return None

def bulten():
    b = cek("nesine_bulten", U_BULTEN, NESINE)
    if b is None: return None
    sg = json.loads(b)["sg"]; lig = {l["LID"]: l["N"] for l in sg.get("LA", [])}
    out = []
    for e in sg["EA"]:
        if e.get("GT") in (1, 2):
            e["_t"] = dt.datetime.strptime(e["D"] + " " + e["T"], "%d.%m.%Y %H:%M").replace(tzinfo=TSI)
            e["_l"] = lig.get(e.get("LC"), ""); out.append(e)
    kaynak("nesine_bulten", ok=True, durum="HTTP 200", adet=len(out))
    return out

def lab():
    """iddaa·lab bülten sayfasındaki gömülü model verisi (tek istek, bütün maçlar)."""
    b = cek("iddaa_lab", U_LAB)
    if b is None: return []
    try:
        s = "".join(json.loads('"' + x + '"') for x in
                    re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', b.decode("utf8"), re.S))
        d, _ = json.JSONDecoder().raw_decode(s[s.index('{"items":[{"match"'):])
        kaynak("iddaa_lab", ok=True, durum="HTTP 200", adet=len(d["items"])); return d["items"]
    except (ValueError, KeyError) as e:
        kaynak("iddaa_lab", ok=False, durum="sayfa biçimi değişmiş", adet=0); print("iddaa_lab:", e); return []

def gecmis_al(fut, gun):
    """iddaa.com'dan takımların son 20 maçı (0 ev sahibi, 1 deplasman, 2 aralarındaki). Günde bir kez çekilir, önbellekte durur."""
    y = os.path.join(AUTO, "gecmis.json"); O = oku(y, {}); O = O if O.get("gun") == str(gun) else {"gun": str(gun), "mac": {}}
    for e in fut[:60]:
        k = str(e["C"])
        if k in O["mac"]: continue
        R = {}; bitti = False
        for tip in (0, 1, 2):
            b = cek("iddaa_gecmis", U_GECMIS.format(k, tip)); time.sleep(.4)
            if b is None: bitti = True; break
            d = json.loads(b).get("data") or {}
            if not d.get("m"): continue
            ad = {d["h"]["n"]: e["HN"], d["a"]["n"]: e["AN"]}
            for m in d["m"]:
                h, a = m["h"], m["a"]
                if None in (h.get("rs"), a.get("rs"), h.get("fhs"), a.get("fhs")): continue
                g = str(dt.datetime.fromtimestamp(m["t"], TSI).date())
                R[m["mid"]] = [g, ad.get(h["n"], h["n"]), ad.get(a["n"], a["n"]), h["fhs"], a["fhs"], h["rs"], a["rs"]]
        if bitti: break          # site reddettiyse ya da düştüyse ısrar yok
        O["mac"][k] = sorted(R.values())
    else: kaynak("iddaa_gecmis", ok=True, durum="HTTP 200", adet=sum(bool(v) for v in O["mac"].values()))
    yaz(y, O)
    return {k: [dict(zip(("tarih", "ev", "dep", "iy_ev", "iy_dep", "ms_ev", "ms_dep"), m), ist="", kod="") for m in v] for k, v in O["mac"].items()}

# ---------- model ----------
def sade(s):
    s = s.lower().translate(str.maketrans("çğıöşüâéíóúñãäø", "cgiosuaeiounaao")).replace("i̇", "i")
    return {w for w in re.findall(r"[a-z]+", s) if len(w) > 3}

def lab_bul(e, items):
    for x in items:
        if f'"event_id": {e["C"]},' in x.setdefault("_s", json.dumps(x)): return x
    for x in items:   # kod eşleşmesi yoksa: aynı saat + iki takım adı da tutmalı
        m = x["match"]; t = dt.datetime.fromisoformat(m["date_utc"].replace("Z", "+00:00"))
        if abs((t - e["_t"]).total_seconds()) <= 900 and sade(e["HN"]) & sade(m["home"]["name"]) \
           and sade(e["AN"]) & sade(m["away"]["name"]): return x
    return None

pois = lambda k, l: math.exp(-l) * l ** k / math.factorial(k)
IY = 0.45   # gollerin ilk yarıya düşen yaklaşık payı

def model_p(x, tur, cizgi, yon):
    """Model ihtimali (%). Hazır olasılık varsa onu, yoksa λ'lardan Poisson kullanır."""
    h, a = x["lambda_home"], x["lambda_away"]
    if tur == "cs": return 100 * sum(x["ms"][k] for k in {"1-X": "01", "1-2": "02", "X-2": "12"}[yon])
    if tur == "ms": return 100 * x["ms"][{"1": "0", "X": "1", "2": "2"}[yon]]
    if tur == "kg": return 100 * x["kg"][yon]
    if tur == "ust" and cizgi == 2.5: return 100 * x["au25"][yon]
    l = {"ust": h + a, "iy": (h + a) * IY, "ev": h, "dep": a}[tur]
    alt = 100 * sum(pois(k, l) for k in range(int(cizgi) + 1))
    return alt if yon == "Alt" else 100 - alt

def skorlar(x):
    p = {(i, j): pois(i, x["lambda_home"]) * pois(j, x["lambda_away"]) for i in range(6) for j in range(6)}
    return ", ".join(f"{i}-{j} (%{tr(100*v,0)})" for (i, j), v in sorted(p.items(), key=lambda q: -q[1])[:4])

# ---------- kendi istatistik arşivimiz ----------
# Bültendeki her futbol maçı kuyruğa girer, bitince Nesine skoruyla data/arsiv/<yıl-ay>.csv dosyasına yazılır.
ALAN = ["tarih", "kod", "lig", "ev", "dep", "iy_ev", "iy_dep", "ms_ev", "ms_dep", "hakem", "goller", "ist"]; ARSIV_MIN = 5

ORAN_ALAN = ["kod", "ms1", "msx", "ms2", "alt25", "ust25", "kg_var", "kg_yok"]

def oran_satiri(e):
    """Ana pazarların maç öncesi oranı (ORAN_ALAN sırasıyla, kod hariç); sunulmayan yer boş."""
    R = {}
    for m in e["MA"]:
        k = "ms" if m["MTID"] == 1 else "kg" if m["MTID"] == 38 else "ust" if m.get("MST") == 101 and m.get("SOV") == 2.5 and len(m["OCA"]) == 2 else None
        if k: R[k] = [c["O"] if c["O"] > 1 else "" for c in sorted(m["OCA"], key=lambda c: c["N"])]
    return R.get("ms", [""] * 3) + R.get("ust", [""] * 2) + R.get("kg", [""] * 2)

def arsiv_kuyruk(fut):
    y = os.path.join(ARSIV, "bekleyen.json"); q = oku(y, {})
    for e in fut: q[str(e["C"])] = [e["_t"].isoformat(timespec="minutes"), e["_l"], e["HN"], e["AN"], oran_satiri(e)]
    yaz(y, q)

def arsiv_isle():
    y = os.path.join(ARSIV, "bekleyen.json"); q = oku(y, {}); t = simdi()
    if not glob.glob(ARSIV + "/20*.csv"):      # ilk çalışma: eski kupon maçlarını da dene
        for f in glob.glob(VERI + "/20*.json"):
            d = oku(f)
            for i in [i for c in d["coupons"] if c.get("sport") != "basketbol" for i in c["items"] if " – " in i["m"] and i.get("code")]:
                z = re.search(r"\d\d[:.]\d\d", i["t"]); q.setdefault(str(i["code"]), [f"{d['date']}T{z[0].replace('.', ':') if z else '12:00'}+03:00", i["l"], *i["m"].split(" – ", 1)])
    yas = {k: (t - dt.datetime.fromisoformat(v[0])).total_seconds() / 3600 for k, v in q.items()}
    kod = sorted(int(k) for k, s in yas.items() if s > 2); yeni = 0
    for n in range(0, len(kod), 50):
        for c, (ft, iy, ek) in skor_al(kod[n:n+50]).items():
            if str(c) not in q or not iy: continue
            z, lig, ev, dep, *oranlar = q.pop(str(c)); f = os.path.join(ARSIV, z[:7] + ".csv"); var = os.path.exists(f)
            with open(f, "a", encoding="utf8", newline="") as h:
                w = csv.writer(h, lineterminator="\n")
                if not var: w.writerow(ALAN)
                w.writerow([z[:10], c, lig, ev, dep, *iy, *ft, *ek]); yeni += 1
            if oranlar and any(oranlar[0]):
                f = os.path.join(ARSIV, "oran-" + z[:7] + ".csv"); var = os.path.exists(f)
                with open(f, "a", encoding="utf8", newline="") as h:
                    w = csv.writer(h, lineterminator="\n")
                    if not var: w.writerow(ORAN_ALAN)
                    w.writerow([c, *oranlar[0]])
    kalan = {k: v for k, v in q.items() if yas.get(k, 0) < 96}
    if yeni or len(kalan) != len(yas): yaz(y, kalan)
    if yeni: kaynak("arsiv", ok=True, durum="", adet=len(arsiv_oku()))
    print(f"arşiv: {yeni} yeni maç, {len(kalan)} bekliyor")

def arsiv_oku():
    M = {}
    for f in sorted(glob.glob(ARSIV + "/20*.csv")):
        with open(f, encoding="utf8", newline="") as h:
            for r in csv.DictReader(h):
                for k in ALAN[5:9]: r[k] = int(r[k])
                M[r["kod"]] = r
    return sorted(M.values(), key=lambda r: r["tarih"])

def pay_oransal(q): s = sum(q); return [v / s for v in q]

def kok(f, a, b):
    """f(a) ile f(b) ters işaretliyken ikiye bölerek kök."""
    s = f(a) > 0
    for _ in range(60):
        m = (a + b) / 2
        if (f(m) > 0) == s: a = m
        else: b = m
    return (a + b) / 2

def pay_us(q): k = kok(lambda k: sum(v ** k for v in q) - 1, .5, 5); return [v ** k for v in q]

def pay_shin(q):
    s = sum(q); g = lambda z: [((z * z + 4 * (1 - z) * v * v / s) ** .5 - z) / (2 - 2 * z) for v in q]
    return g(kok(lambda z: sum(g(z)) - 1, 0, .9))

PAY = {"oransal": pay_oransal, "üs": pay_us, "shin": pay_shin}      # yöntemler: penaltyblog (MIT) ile aynı

def pay_olc(A):
    """Bültendeki her maçta üç pay ayıklama yönteminin log kaybı. Kuponu etkilemez; 'oransal' kullanımda.
    pay = şu ankine göre farkın %95 hata payı; aynı maçın pazarları bağımsız olmadığından fark maç başına toplanır."""
    S = {r["kod"]: r for r in A}; K = {y: [] for y in PAY}
    for f in sorted(glob.glob(ARSIV + "/oran-*.csv")):
        with open(f, encoding="utf8", newline="") as h:
            for o in csv.DictReader(h):
                r = S.get(o["kod"])
                if not r: continue
                h_, a_ = r["ms_ev"], r["ms_dep"]; t = {y: 0 for y in PAY}; n = 0
                for kol, i in ((("ms1", "msx", "ms2"), 0 if h_ > a_ else 1 if h_ == a_ else 2), (("alt25", "ust25"), int(h_ + a_ > 2)), (("kg_var", "kg_yok"), int(not (h_ and a_)))):
                    if not all(o[k] for k in kol): continue
                    q = [1 / float(o[k]) for k in kol]
                    if sum(q) <= 1: continue
                    n += 1
                    for y, g in PAY.items(): t[y] -= math.log(max(g(q)[i], 1e-6))
                if n:
                    for y in PAY: K[y].append(t[y] / n)
    n = len(K["oransal"])
    if n < 50: return dict(n=n)
    R = dict(n=n, kayip={y: round(sum(v) / n, 4) for y, v in K.items()}, fark={})
    for y in ("üs", "shin"):
        F = [a - b for a, b in zip(K[y], K["oransal"])]; m = sum(F) / n
        R["fark"][y] = [round(m, 4), round(1.96 * (sum((x - m) ** 2 for x in F) / (n - 1) / n) ** .5, 4)]
    return R

def takim(A, ad, lig=None):
    """Takımın arşivdeki maçları, kendi açısından: (tarih, rakip, saha, attı, yedi, iy attı, iy yedi)."""
    return [(r["tarih"], r["dep"], "İ", r["ms_ev"], r["ms_dep"], r["iy_ev"], r["iy_dep"]) if r["ev"] == ad else
            (r["tarih"], r["ev"], "D", r["ms_dep"], r["ms_ev"], r["iy_dep"], r["iy_ev"]) for r in A if ad in (r["ev"], r["dep"])]

def ust_p(l, c): return 100 - 100 * sum(pois(k, l) for k in range(int(c) + 1))

CIZGI = {"gol": (1.5, 2.5, 3.5), "korner": (7.5, 8.5, 9.5, 10.5), "sari": (3.5, 4.5)}

def seri(A, ad, alan, saha=None, son=5):
    """Son 5 (ya da `son`) maçta (takımın, rakibin) değerleri. saha: None genel, 'ev' iç saha, 'dep' dış saha."""
    V = []
    for r in reversed(A):
        if ad not in (r["ev"], r["dep"]) or (saha and r[saha] != ad): continue
        v = (r["ms_ev"], r["ms_dep"]) if alan == "gol" else ist(r, alan)
        if v: V.append(v if r["ev"] == ad else v[::-1])
        if len(V) == son: break
    return V

# Lig gol ortalamaları (ev, deplasman): openfootball, Temmuz 2024 sonrası 9.521 maç, kamu malı. Listede olmayan lig genel ortalamayı alır.
LIG_GOL = [("Türkiye Süper", 1.57, 1.27), ("İngiltere Premier", 1.52, 1.32), ("İngiltere Champ", 1.43, 1.12), ("İspanya", 1.53, 1.16), ("İtalya", 1.32, 1.19), ("Almanya 2.", 1.6, 1.38), ("Almanya Bundesliga 2", 1.6, 1.38),
           ("Almanya", 1.74, 1.48), ("Fransa Ligue 1", 1.59, 1.3), ("Fransa Ligue 2", 1.46, 1.11), ("Portekiz", 1.44, 1.2), ("Hollanda", 1.74, 1.41), ("Belçika", 1.56, 1.15), ("İskoçya", 1.67, 1.24),
           ("Brezilya", 1.52, 1.06), ("Arjantin", 1.18, .81), ("MLS", 1.57, 1.16), ("ABD MLS", 1.57, 1.16), ("UEFA Şamp", 1.84, 1.42), ("", 1.53, 1.23)]
GOL_SON, GOL_AGIRLIK = 20, .4      # ölçüldü: SISTEM.md "geçmiş görüşü"

def gol_beklenti(h, d, lig):
    """Toplam golü lig ortalamasına çeker (%40 takımlar, %60 lig), iki takımın farkına dokunmaz."""
    _, oe, od = next(x for x in LIG_GOL if lig.startswith(x[0]))
    t = GOL_AGIRLIK * (h + d) + (1 - GOL_AGIRLIK) * (oe + od); f = h - d
    return max((t + f) / 2, .2), max((t - f) / 2, .2)

def birlestir(A, e, G=None):
    """İki takımın son genel, ev sahibinin iç saha ve deplasmanın dış saha ortalamalarını birleştirir: korner ve kartta son 5, golde son 20 maç + lig ortalaması.
    Ekranda gösterilen maç başı ortalamalar (_o, n) her zaman son 5 maçtır.
    Beklenen değer = takımın kendi ortalaması ile rakibinin izin verdiği ortalamanın ortası."""
    B = {}
    for alan, C in CIZGI.items():
        X = G if alan == "gol" and G else A      # goller için iddaa.com geçmişi, korner ve kart için kendi arşivimiz
        H, D = [seri(X, e["HN"], alan), seri(X, e["HN"], alan, "ev")], [seri(X, e["AN"], alan), seri(X, e["AN"], alan, "dep")]
        if min(len(H[0]), len(D[0])) < 3: continue
        o = lambda T, i: [sum(v[i] for v in t) / len(t) for t in T if len(t) >= 3]   # 3 maçtan az saha verisi sayılmaz
        m = lambda L: sum(L) / len(L)
        h, d = (m(o(H, 0)) + m(o(D, 1))) / 2, (m(o(D, 0)) + m(o(H, 1))) / 2
        if alan == "gol":
            H2, D2 = [seri(X, e["HN"], alan, s, GOL_SON) for s in (None, "ev")], [seri(X, e["AN"], alan, s, GOL_SON) for s in (None, "dep")]
            h, d = gol_beklenti((m(o(H2, 0)) + m(o(D2, 1))) / 2, (m(o(D2, 0)) + m(o(H2, 1))) / 2, e["_l"])
        B[alan] = dict(ev=round(h, 2), dep=round(d, 2), toplam=round(h + d, 2), ust={tr(c, 1): round(ust_p(h + d, c)) for c in C},
                       n=[len(H[0]), len(H[1]), len(D[0]), len(D[1])], _o=[[(sum(v[0] for v in t)/len(t), sum(v[1] for v in t)/len(t)) if t else None for t in T] for T in (H, D)])
    return B

def skor_p(h, a):
    """Poisson skor tablosundan (ev kazanır, deplasman kazanır, 2,5 üst)."""
    p, q = [pois(i, h) for i in range(11)], [pois(i, a) for i in range(11)]
    return (sum(p[i] * q[j] for i in range(11) for j in range(i)), sum(p[i] * q[j] for j in range(11) for i in range(j)), 1 - sum(p[i] * q[j] for i in range(3) for j in range(3 - i)))

def piyasa_beklenti(e):
    """Nesine'nin MS ve 2,5 oranlarına en iyi uyan gol beklentisi (Gauss-Newton). Oranların diliyle aynı bilgi: yeni görüş değildir, yüzdeye girmez."""
    P = {m["MTID"]: m for m in e["MA"]}; ms = pay_ayikla(P[1]) if 1 in P else []
    if not ms: return None
    ust = next((x[1][2] / 100 for m in e["MA"] if m.get("MST") == 101 and m.get("SOV") == 2.5 and len(m["OCA"]) == 2 and (x := pay_ayikla(m))), None)
    H = [ms[0][2] / 100, ms[2][2] / 100] + ([ust] if ust else []); x = [math.log(1.5), math.log(1.2)]
    for _ in range(12):
        f = skor_p(*map(math.exp, x)); r = [b - a for a, b in zip(f, H)]
        J = [[(b - a) / 1e-4 for a, b in zip(f, skor_p(*(math.exp(v + 1e-4 * (i == k)) for i, v in enumerate(x))))][:len(H)] for k in (0, 1)]
        aa, bb, ab = (sum(u * v for u, v in zip(p, q)) for p, q in ((J[0], J[0]), (J[1], J[1]), (J[0], J[1]))); aa += 1e-6; bb += 1e-6
        ga, gb = (sum(u * v for u, v in zip(j, r)) for j in J); d = aa * bb - ab * ab
        x = [min(max(v + min(max(s, -.4), .4), -2), 1.6) for v, s in zip(x, ((bb * ga - ab * gb) / d, (aa * gb - ab * ga) / d))]
    return [round(math.exp(v), 2) for v in x]

def arsiv_gorus(B):
    """Birleşik gol beklentisinden Poisson görüşü; iki takımın da en az ARSIV_MIN maçı gerekir."""
    g = B.get("gol")
    if not g or min(g["n"][0], g["n"][2]) < ARSIV_MIN: return None
    h, a = g["ev"], g["dep"]
    p = [(i, j, pois(i, h) * pois(j, a)) for i in range(11) for j in range(11)]; T = lambda f: sum(v for i, j, v in p if f(i, j))
    alt = T(lambda i, j: i + j < 3); var = T(lambda i, j: i and j)
    return dict(lambda_home=h, lambda_away=a, ms={"0": T(lambda i, j: i > j), "1": T(lambda i, j: i == j), "2": T(lambda i, j: i < j)},
                au25={"Alt": alt, "Üst": 1 - alt}, kg={"Var": var, "Yok": 1 - var})

def birlesik_satirlar(B, e):
    S = []
    for alan, et, fiil in (("gol", "Gol", "attı"), ("korner", "Korner", "kullandı"), ("sari", "Sarı kart", "gördü")):
        b = B.get(alan)
        if not b: continue
        yaz_ = lambda ad, T, saha, n: f"{ad} maç başı " + ", ".join(f"{k} {tr(t[0],1)} {fiil} / {tr(t[1],1)} rakip (son {m})" for k, t, m in (("genelde", T[0], n[0]), (saha, T[1], n[1])) if t)
        S.append(f"{et} istatistiği: {yaz_(e['HN'], b['_o'][0], 'iç sahada', b['n'][:2])}; {yaz_(e['AN'], b['_o'][1], 'dış sahada', b['n'][2:])}.")
        S.append(f"{et} birleşik{' (son 20 maç ve lig ortalaması)' if alan == 'gol' else ''}: beklenen toplam {tr(b['toplam'],1)} ({tr(b['ev'],1)} + {tr(b['dep'],1)}) → " + ", ".join(f"{c} üst %{p}" for c, p in b["ust"].items()) + ".")
    return S

def form_satiri(T, ad):
    n = len(T); g = [m[3] + m[4] for m in T]
    return (f"{ad} son {n} maç: " + " · ".join(f"{m[1]} {m[3]}-{m[4]} ({m[2]})" for m in reversed(T)) +
            f" → maç başı {tr(sum(m[3] for m in T)/n,1)} attı, {tr(sum(m[4] for m in T)/n,1)} yedi; 2,5 üst {sum(x > 2 for x in g)}/{n}, KG var {sum(m[3] > 0 and m[4] > 0 for m in T)}/{n}.")

def form_kutu(T, ad):
    if not T: return None
    return dict(team=ad, side="maç", last=[dict(r="G" if m[3] > m[4] else "B" if m[3] == m[4] else "M", d=m[0], opp=f"{m[1]} ({m[2]})", ft=f"{m[3]}-{m[4]}", ht=f"{m[5]}-{m[6]}") for m in reversed(T)])

# ---------- futbol adayları ----------
GOL = {101: ("ust", ""), 60: ("iy", "İY "), 603: ("ev", "Ev "), 604: ("dep", "Dep ")}   # MST grubu -> tür

def pay_ayikla(m):
    """Bütün seçenekler sunuluyorsa [(N, oran, %)] döner; O=1 'sunulmuyor' demektir, o zaman boş."""
    o = [(c["N"], c["O"]) for c in sorted(m["OCA"], key=lambda c: c["N"])]
    if m.get("MS") != 1 or min(v for _, v in o) <= 1: return []
    s = sum(1 / v for _, v in o)
    return [(n, v, 100 / v / s) for n, v in o]

# Yusuf'un öncelik verdiği futbol pazarları (25.12.2026): 1,5 üst, çifte şans, 3,5 ve 4,5 maç/takım golü, maç sonucu, ilk yarı korner.
# Diğerleri (KG, 2,5, ilk yarı golü...) ancak bunlardan kurala uyan çıkmazsa kullanılır. Nesine'de "ilk yarı takım korneri" pazarı yok.
ONCELIK = re.compile(r"1,5 Üst|ÇŞ |MS |(Ev |Dep )?[34],5 |İY Korner ")
IY_KORNER = .473      # toplam kornerin ilk yarı payı: 42 maçın Nesine toplam ve ilk yarı korner oranlarından ölçüldü (sapma 0,005)
KORNER_YAY = 1.23     # korner sayısının varyans/ortalama oranı, kendi arşivimizdeki 130 maçtan; Poisson uçları olduğundan güvenli gösterir

KOR_ORAN = {"toplam": 10}      # yalnızca oran okurken: korner pazarı da listelensin, yüzdeye bakılmaz

def korner_p(l, c, yon):
    """Negatif binom ile korner alt/üst ihtimali (%)."""
    r = l / (KORNER_YAY - 1); q = 1 / KORNER_YAY
    alt = 100 * sum(math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1)) * q ** r * (1 - q) ** k for k in range(int(c) + 1))
    return alt if yon == "Alt" else 100 - alt

def gol_anlam(e, tur, c, y):
    kim = {"ust": "maçta", "iy": "ilk yarıda", "ev": f"{e['HN']}", "dep": f"{e['AN']}"}[tur]
    return f"{kim} {f'en fazla {int(c)}' if y == 'Alt' else f'en az {int(c)+1}'} gol {'atarsa' if tur in ('ev','dep') else 'olursa'}"

def secenekler(e, x, g=None, dg=None, kor=None):
    """kor: iki takımın birleşik korner beklentisi (birlestir). Korner geçmişi olmayan maçta korner seçimi üretilmez."""
    pazar = {(m["MTID"]): m for m in e["MA"]}; S = []; var = set()
    def ekle(p, anlam, tur, cizgi, yon, o, pm, mbs, dn=False):
        var.add(p)
        if o < KURAL["oran_min"]: return
        kr = tur == "iykor"
        pl = model_p(x, tur, cizgi, yon) if x and not kr else None
        pr = (pm + pl) / 2 if pl is not None else pm - 1
        pa = korner_p(kor["toplam"] * IY_KORNER, cizgi, yon) if kr else model_p(g, tur, cizgi, yon) if g else None
        dp = {ad: round(v, 1) for ad, q in (dg or {}).items() if (v := dis.ihtimal(q, tur, cizgi, yon, IY)) is not None}
        L = [v for v in (pa, *dp.values()) if v is not None]
        if L and sum(L) / len(L) < pr: pr = (pr + sum(L) / len(L)) / 2      # geçmiş ve dış görüşler güveni düşürebilir, yükseltemez
        xo = dis.dis_oran((dg or {}).get("Avrupa piyasası"), tur, cizgi, yon)
        xf = dis.yazilan_oran((dg or {}).get("Avrupa piyasası"), p)[1]
        S.append(dict(xo=tr(xo) if xo else None, xf=tr(xf) if xf else None, dis=dp, pa=round(pa, 1) if pa is not None else None, p=p, anlam=anlam, o=o, pm=round(pm, 1), pl=round(pl, 1) if pl is not None else None, pr=int(pr), mbs=mbs, dn=dn))
    ms = pay_ayikla(pazar[1]) if 1 in pazar else []
    if ms:
        q = {n: p for n, _, p in ms}
        for n, o, p in ms: ekle(f"MS {'1X2'[n-1]}", ["ev sahibi kazanırsa", "maç berabere biterse", "deplasman kazanırsa"][n-1], "ms", 0, "1X2"[n-1], o, p, pazar[1]["MBS"])
        if 3 in pazar and pazar[3].get("MS") == 1:
            for c in pazar[3]["OCA"]:
                y, k, a = {1: ("1-X", (1, 2), "deplasman kazanmazsa"), 2: ("1-2", (1, 3), "maç berabere bitmezse"), 3: ("X-2", (2, 3), "ev sahibi kazanmazsa")}[c["N"]]
                if c["O"] > 1: ekle(f"ÇŞ {y}", a, "cs", 0, y, c["O"], sum(q[i] for i in k), pazar[3]["MBS"])
    for m in e["MA"]:
        if m["MTID"] == 38:
            for n, o, p in pay_ayikla(m):
                y = ("Var", "Yok")[n-1]; ekle(f"KG {y}", "iki takım da gol atarsa" if n == 1 else "takımlardan en az biri gol atamazsa", "kg", 0, y, o, p, m["MBS"])
        elif m.get("MST") in GOL and len(m["OCA"]) == 2:
            tur, on = GOL[m["MST"]]
            for n, o, p in pay_ayikla(m):
                y = ("Alt", "Üst")[n-1]; c = m["SOV"]; ekle(f"{on}{tr(c,1)} {y}", gol_anlam(e, tur, c, y), tur, c, y, o, p, m["MBS"])
        elif m.get("MST") == 49 and kor and m["SOV"] % 1 == .5 and len(m["OCA"]) == 2:
            for n, o, p in pay_ayikla(m):
                y = ("Alt", "Üst")[n-1]; c = m["SOV"]
                ekle(f"İY Korner {tr(c,1)} {y}", f"ilk yarıda toplam {f'en fazla {int(c)}' if n == 1 else f'en az {int(c)+1}'} korner olursa", "iykor", c, y, o, p, m["MBS"])
    av = (dg or {}).get("Avrupa piyasası") or {}      # Nesine'nin oran vermediği, Avrupa şirketlerinin verdiği seçimler
    for p, anlam, tur, c, y in [(f"MS {k}", a, "ms", 0, k) for k, a in (("1", "ev sahibi kazanırsa"), ("X", "maç berabere biterse"), ("2", "deplasman kazanırsa"))] + \
                               [(f"ÇŞ {k}", a, "cs", 0, k) for k, a in (("1-X", "deplasman kazanmazsa"), ("1-2", "maç berabere bitmezse"), ("X-2", "ev sahibi kazanmazsa"))] + \
                               [(f"{tr(float(k),1)} {y}", gol_anlam(e, "ust", float(k), y), "ust", float(k), y) for k in av.get("au", {}) for y in ("Alt", "Üst")]:
        if p in var: continue
        o, pm = dis.dis_oran(av, tur, c, y), dis.ihtimal(av, tur, c, y)
        if o and pm is not None: ekle(p, anlam, tur, c, y, o, pm, 1, True)
    return sorted(S, key=lambda s: (-s["pr"], -s["o"]))

def tutma(e, G, p):
    """Seçim iki takımın son 20 maçında kaç kez tutardı: [(takım, tutan, maç)]. Takım, bugünkü gibi ev sahibi ya da deplasman yerine konur."""
    R = []; ad = f"{e['HN']} – {e['AN']}"
    for k, ev in (("HN", True), ("AN", False)):
        V = [sonucla(p, ad, *(((r["ms_ev"], r["ms_dep"]), (r["iy_ev"], r["iy_dep"])) if (r["ev"] == e[k]) == ev else ((r["ms_dep"], r["ms_ev"]), (r["iy_dep"], r["iy_ev"])))) for r in G or [] if e[k] in (r["ev"], r["dep"])][-20:]
        V = [v for v in V if v is not None]
        if len(V) >= 5: R.append((e[k], sum(V), len(V)))
    return R

def piyasa_satiri(s):
    return f"Piyasa: Nesine bu seçime oran vermiyor. Avrupa bahis şirketlerinin ortalama oranı {tr(s['o'])} → pay ayıklanınca %{tr(s['pm'],1)}." if s.get("dn") else f"Piyasa: Nesine oranı {tr(s['o'])} → pay ayıklanınca %{tr(s['pm'],1)}."

def futbol_item(e, x, S, t, A, B, G, eksik=None):
    F = [(takim(G or A, e[k])[-5:], e[k]) for k in ("HN", "AN")]
    s = S[0]; ad = f"{e['HN']} – {e['AN']}"; m_ = s["pl"] is not None; fark = abs(s["pm"] - s["pl"]) if m_ else 0; kr = "Korner" in s["p"]
    why = [f"Seçim: {s['anlam']} tutar, aksi halde yatar.",
           piyasa_satiri(s)]
    if (z := tutma(e, G, s["p"])): why.append("Son maçlarda bu seçim: " + ", ".join(f"{a} {k}/{n} tutardı" for a, k, n in z) + ".")
    if kr: why.append(f"Korner beklentisi: maç geneli {tr(B['korner']['toplam'],1)}, ilk yarı {tr(B['korner']['toplam']*IY_KORNER,1)} (kornerlerin %47'si ilk yarıda kullanılıyor).")
    elif x:
        why += [f"iddaa·lab modeli: beklenen gol {tr(x['lambda_home'])} – {tr(x['lambda_away'])}, bu seçim %{tr(s['pl'],1)}.",
                f"En olası skorlar (model): {skorlar(x)}."]
    else: why.append("Model: iddaa·lab bu maçı kapsamıyor" + ("." if s["dis"] else ", ikinci görüş yok."))
    why += [form_satiri(T, ad_) for T, ad_ in F if len(T) >= 3]
    why += birlesik_satirlar(B, e) + aralarinda(G, e) + xg_satiri(A, e)
    if s["pa"] is not None: why.append(f"Geçmiş maç istatistiği: iki takımın birleşik {'korner' if kr else 'gol'} beklentisine göre bu seçim %{tr(s['pa'],1)}.")
    if s["xo"] and not s["dn"]: why.append(f"Dış piyasa: Avrupa bahis şirketlerinin ortalama oranı {s['xo']}, Nesine {tr(s['o'])}.")
    if s["dis"]: why.append("Dış görüş: " + ", ".join(f"{ad} %{tr(v,1)}" for ad, v in s["dis"].items()) + ".")
    why += [f"Risk: Seçimin yatma ihtimali %{100-s['pr']}." + (f" Piyasa ile model arasında {tr(fark,0)} puan fark var." if fark > KURAL["fark"] else ""),
            "Kadro ve sakatlık (API-Football): " + "; ".join(f"{ad}: {', '.join(L[:8])}" for ad, L in eksik.items()) + "." if eksik else "Kadro ve sakatlık: otomatik sistem kontrol etmedi.",
            f"Güven: " + (f"(%{tr(s['pm'],1)} piyasa + %{tr(s['pl'],1)} model) / 2" if m_ else f"%{tr(s['pm'],1)} piyasa − 1 puan (model yok)") +
            (", geçmiş maçlar ve dış görüşler daha düşük olduğu için aşağı çekildi" if (L := [v for v in (s["pa"], *s["dis"].values()) if v is not None]) and sum(L) / len(L) < s["pr"] else "") + f" → %{s['pr']}."]
    return dict(id=str(e["C"]), code=e["C"], m=ad, l=e["_l"], t=e["T"], mbs=s["mbs"], p=s["p"], o=tr(s["o"]), pm=s["pm"], pl=s["pl"],
                pf=None, px=None, xf=s["xf"], xo=s["xo"], dn=s["dn"], pr=s["pr"], res="pending", score="",
                alt=[f"{q['p']} {tr(q['o'])}{' (Nesine yok)' if q['dn'] else ''} (%{q['pr']})" for q in S[1:4]], why=why,
                src=[f"Nesine bülteni ({damga(t)})", f"iddaa·lab modeli ({damga(t)})" if x else "iddaa·lab: bu maç yok",
                     "iddaa.com takım geçmişi (son 20 maç)" if G else "Takım geçmişi: iddaa.com'da yok", "Korner ve kart: kendi arşivimiz (Nesine skorları)" if "korner" in B else "Korner ve kart: arşivde yeterli maç yok", *[f"Dış görüş: {ad}" for ad in s["dis"]], "Kadro: otomatik kontrol edilmedi"],
                form=dict(h=form_kutu(*F[0]), a=form_kutu(*F[1])), _b={k: v["toplam"] for k, v in B.items()} | {"ust": {k: v["ust"] for k, v in B.items()}}, _eksik=eksik, _s=S[:4], _uyari=[w for w, v in (("öncelik dışı pazar", not ONCELIK.match(s["p"])), ("Nesine'de yok, dış oran", s["dn"]), ("model yok", not m_ and not s["dis"]), (f"piyasa-model farkı {tr(fark,0)}", fark > KURAL["fark"])) if v])

def kupon_kur(its, gun):
    """Hedef güven aralığındaki maçları ikişer eşler; toplam oran bandı dışında kalan çifti kurmaz."""
    its = sorted(its, key=lambda i: (not ONCELIK.match(i["p"]), bool(i.get("dn")), i["pr"] >= KURAL["pr_ust"], -i["pr"], bool(i["_uyari"]))); C = []; lo, hi = KURAL["kupon_oran"]
    while len(its) > 1 and len(C) < KURAL["kupon"]:
        a = its.pop(0)
        b = next((i for i in its if lo <= sayi(a["o"]) * sayi(i["o"]) <= hi), None)
        if b: its.remove(b); C.append([a, b])
    C.sort(key=lambda c: -c[0]["pr"] * c[1]["pr"])
    return [dict(id=f"d{gun.day}k{n}", name=f"Kupon {n}", odd=tr(sayi(c[0]["o"]) * sayi(c[1]["o"])), conf=round(c[0]["pr"] * c[1]["pr"] / 100, 1),
                 status="pending", note=dis_notu(c), items=c) for n, c in enumerate(C, 1)], its

def dis_notu(c):
    """Nesine'de olmayan seçim varsa kuponun oranı dış orandır; kupon olduğu gibi Nesine'de oynanamaz."""
    y = [f"{i['m']} ({i['p']})" for i in c if i.get("dn")]
    return f"Nesine'de olmayan seçim: {', '.join(y)}. Bu maçta yazan oran Avrupa ortalamasıdır, kupon bu haliyle Nesine'de oynanamaz." if y else ""

# ---------- basket ----------
def basket_adi(e, m, n):
    c = tr(m["SOV"], 1); ad = (e["HN"], e["AN"])[n-1]; yon = ("Alt", "Üst")[n-1]
    return {142: f"MS {n} ({ad} kazanır)", 144: f"Hnd ({c}) {n}: {ad} {'+' if (m['SOV'] > 0) == (n == 1) else '-'}{tr(abs(m['SOV']),1)}",
            149: f"Toplam {c} {yon}", 150: f"Ev {c} {yon}", 151: f"Dep {c} {yon}"}[m["MTID"]]

def basket_gecmis(ev, gun):
    """iddaa.com'dan iki takımın son maçları: {kod: {"h": [...], "a": [...]}}, satır [tarih, iç saha mı, attı, yedi]. Günde bir kez çekilir."""
    y = os.path.join(AUTO, "gecmis_basket.json"); O = oku(y, {}); O = O if O.get("gun") == str(gun) else {"gun": str(gun), "mac": {}}
    for e in ev[:40]:
        k = str(e["C"])
        if k in O["mac"]: continue
        R = {}
        for tip, ad in ((0, "h"), (1, "a")):
            b = cek("iddaa_gecmis", U_GECMIS.replace("soccer", "basketball").format(k, tip)); time.sleep(.3)
            if b is None: yaz(y, O); return O["mac"]      # site reddettiyse ya da düştüyse ısrar yok
            d = json.loads(b).get("data") or {}; t = (d.get(ad) or {}).get("n"); L = []
            for m in d.get("m") or []:
                h, a = m["h"], m["a"]
                if None in (h.get("rs"), a.get("rs")) or t not in (h["n"], a["n"]) or m["l"].get("a") == "NYL": continue      # NYL: NBA yaz ligi
                ic = h["n"] == t; L.append([str(dt.datetime.fromtimestamp(m["t"], TSI).date()), int(ic), *((h["rs"], a["rs"]) if ic else (a["rs"], h["rs"]))])
            R[ad] = sorted(L)[-20:]
        O["mac"][k] = R
    yaz(y, O); return O["mac"]

def basket_beklenti(z):
    """Son 20 maçtan beklenen sayılar ve dalgalanma: (ev, dep, toplam sapması, fark sapması, takım sapması). İki takımda da en az 8 maç gerekir."""
    H, A = (z or {}).get("h") or [], (z or {}).get("a") or []
    if min(len(H), len(A)) < 8: return None
    ort = lambda L, k: sum(m[k] for m in L) / len(L)
    def o(L, ic, k): S = [m for m in L if m[1] == ic]; return (ort(L, k) + ort(S, k)) / 2 if len(S) >= 4 else ort(L, k)      # genel + bugünkü sahası
    ss = lambda f: (sum(sum((f(m) - sum(map(f, L)) / len(L)) ** 2 for m in L) for L in (H, A)) / (len(H) + len(A) - 2)) ** .5
    return (o(H, 1, 2) + o(A, 0, 3)) / 2, (o(A, 0, 2) + o(H, 1, 3)) / 2, ss(lambda m: m[2] + m[3]), ss(lambda m: m[2] - m[3]), ss(lambda m: m[2])

B_TUR = {142: "ms", 144: "hnd", 149: "ust", 150: "ev", 151: "dep"}
def basket_p(b, tur, c, n):
    """Geçmiş maçlara göre seçimin ihtimali (%), normal dağılımla."""
    h, a, st, sf, sk = b; ust = lambda ort, s, x: 50 * math.erfc((x - ort) / s / 2 ** .5)      # ort + s·N > x
    p = {"ms": lambda: ust(h - a, sf, 0), "hnd": lambda: ust(h - a, sf, -c), "ust": lambda: ust(h + a, st, c), "ev": lambda: ust(h, sk, c), "dep": lambda: ust(a, sk, c)}[tur]()
    return p if (n == 1) == (tur in ("ms", "hnd")) else 100 - p

def basket_tutma(e, z, tur, c, n):
    """Seçim iki takımın son maçlarında kaç kez tutardı: [(takım, tutan, maç)]"""
    R = []
    for ad, L, ev in ((e["HN"], z.get("h") or [], 1), (e["AN"], z.get("a") or [], 0)):
        M = [(m[2], m[3]) if ev else (m[3], m[2]) for m in L]      # (ev yerindeki, deplasman yerindeki) sayı
        f = {"ms": lambda h, a: h > a, "hnd": lambda h, a: h + c > a, "ust": lambda h, a: h + a > c, "ev": lambda h, a: h > c, "dep": lambda h, a: a > c}[tur]
        if M: R.append((ad, sum(f(*m) == ((n == 1) == (tur in ("ms", "hnd"))) for m in M), len(M)))
    return R

def basket(ev, gun, t, DG={}, GB={}):
    """Maç sonucu, handikap ve sayı alt/üst (toplam, takım) içinden en güvenilir tek seçim. Geçmişi olan maç önce gelir; geçmiş ve dış piyasa güveni yalnızca düşürür."""
    B = []
    for e in ev:
        z = GB.get(str(e["C"])) or {}; bk = basket_beklenti(z); av = DG.get(str(e["C"]), {}).get("Avrupa piyasası", {})
        def ekle(tur, c, n, o, pm, et, mbs, dn=False):
            if o < KURAL["basket_oran"] or mbs > 1: return
            yon = str(n) if tur in ("ms", "hnd") else ("Alt", "Üst")[n-1]
            pa = basket_p(bk, tur, c, n) if bk else None; d = None if dn else dis.ihtimal(av, tur, c, yon); xo = dis.dis_oran(av, tur, c, yon)
            L = [v for v in (pa, d) if v is not None]; ga = sum(L) / len(L) if L else None
            pr = (pm + ga) / 2 if ga is not None and ga < pm else pm
            B.append(dict(e=e, tur=tur, c=c, n=n, o=o, pm=pm, pa=pa, d=d, pr=pr, p=et, mbs=mbs, xo=tr(xo) if xo else None, dn=dn, bk=bk, z=z))
        var = set()
        for m in e["MA"]:
            if m["MTID"] not in B_TUR or len(m["OCA"]) != 2: continue
            for n, o, p in pay_ayikla(m): et = basket_adi(e, m, n); var.add(et); ekle(B_TUR[m["MTID"]], m["SOV"], n, o, p, et, m["MBS"])
        for id_, tur, c in [(142, "ms", 0)] + [(144, "hnd", float(k)) for k in av.get("hnd", {})] + [(149, "ust", float(k)) for k in av.get("au", {})]:      # Nesine'de olmayan, dışarıda olan
            for n in (1, 2):
                et = basket_adi(e, {"MTID": id_, "SOV": c}, n); yon = str(n) if tur != "ust" else ("Alt", "Üst")[n-1]; o, pm = dis.dis_oran(av, tur, c, yon), dis.ihtimal(av, tur, c, yon)
                if et not in var and o and pm is not None: ekle(tur, c, n, o, pm, et, 1, True)
    B.sort(key=lambda b: (b["dn"], b["bk"] is None, -b["pr"], b["o"]))
    if not B: return []
    s = B[0]; e = s["e"]; pr = int(s["pr"]); i = [dict(m=f"{e['HN']} – {e['AN']}", p=s["p"], dn=s["dn"])]
    why = [f"Seçim: {s['p']}; uzatmalar dahil sonuca göre.", piyasa_satiri(s) + " 1,25 ve üstü maç sonucu, handikap ve sayı alt/üst seçenekleri birlikte tartıldı."]
    if s["bk"]:
        h, a, st, sf, _ = s["bk"]
        why += [f"Sayı beklentisi (son 20 maç): {e['HN']} {tr(h,0)}, {e['AN']} {tr(a,0)}; toplam {tr(h+a,0)} (maçtan maça ±{tr(st,0)}), fark {tr(abs(h-a),0)} {e['HN'] if h > a else e['AN']} lehine (±{tr(sf,0)}).",
                "Son maçlarda bu seçim: " + ", ".join(f"{a} {k}/{n} tutardı" for a, k, n in basket_tutma(e, s["z"], s["tur"], s["c"], s["n"])) + ".",
                f"Geçmiş maç istatistiği: son maçlardaki sayılara göre bu seçim %{tr(s['pa'],1)}."]
    if s["xo"] and not s["dn"]: why.append(f"Dış piyasa: Avrupa bahis şirketlerinin ortalama oranı {s['xo']}, Nesine {tr(s['o'])}.")
    why += [f"Risk: Yatma ihtimali %{100-pr}; sakatlık bilgisini otomatik sistem kontrol etmedi.",
            f"Güven: %{tr(s['pm'],1)} piyasa" + (", geçmiş maçlar ve dış piyasa daha düşük olduğu için aşağı çekildi" if s["pr"] < s["pm"] else "") + f" → %{pr}."]
    return [dict(id=f"d{gun.day}k6", name="Basket Kuponu", sport="basketbol", odd=tr(s["o"]), conf=pr, status="pending", note=" ".join(filter(None, ["Tek maç. Uzatmalar dahil.", dis_notu(i)])),
        items=[dict(id=str(e["C"]), code=e["C"], m=i[0]["m"], l=e["_l"], t=e["T"], p=s["p"], o=tr(s["o"]), xo=s["xo"], dn=s["dn"], pm=round(s["pm"], 1), pr=pr, mbs=s["mbs"], res="pending", score="",
            alt=[f"{b['e']['HN']} – {b['e']['AN']}: {b['p']} {tr(b['o'])} (%{int(b['pr'])})" for b in B[1:4]],
            src=[f"Nesine basket bülteni ({damga(t)})", "iddaa.com takım geçmişi (son 20 maç)" if s["bk"] else "Takım geçmişi: yeterli maç yok", "Sakatlık listesi: kontrol edilmedi"], why=why)])]

# ---------- sabah ----------
def sabah():
    t = simdi(); gun = t.date(); son = dt.datetime.combine(gun + dt.timedelta(days=1), dt.time(7), TSI)
    ev = bulten()
    if ev is None: sys.exit("Nesine bülteni alınamadı; taslak değiştirilmedi.")
    ev = [e for e in ev if t < e["_t"] < son]; L = lab(); its = []; elenen = {"pr düşük": 0, "MBS": 0}
    fut = [e for e in ev if e["GT"] == 1]; arsiv_kuyruk(fut); A = arsiv_oku()
    yakin = sorted({e["_l"] for e in ev if e["GT"] in LIG and re.search(YAKIN, e["_l"]) and not lig_uygun(e)})
    if yakin: print("listeye uymayan lig adları:", "; ".join(yakin))
    ev = [e for e in ev if lig_uygun(e)]; tum = len(fut); fut = [e for e in ev if e["GT"] == 1]
    M = []; X = {e["C"]: lab_bul(e, L) for e in fut}
    sira = sorted(((min(s["mbs"] for s in S) > KURAL["mac"], -S[0]["pr"], e["C"], e) for e in fut if (S := secenekler(e, X[e["C"]])) and S[0]["pr"] >= 60), key=lambda q: q[:3])
    GM = gecmis_al([q[3] for q in sira], gun)
    DG = dis.topla(ev, gun, cek, kaynak, oku, yaz, os.path.join(AUTO, "dis.json"))
    for e in fut:
        x = X[e["C"]]; G = GM.get(str(e["C"])); B = birlestir(A, e, G)
        z = x or arsiv_gorus(B); pb = None if x else piyasa_beklenti(e)      # canlı maç ajanı maç öncesi gol beklentisini buradan alır: model, yoksa piyasa, o da yoksa geçmiş
        M.append(dict(c=e["C"], dis=sorted(DG.get(str(e["C"]), {})), bek=pb or ([round(z["lambda_home"], 2), round(z["lambda_away"], 2)] if z else None), t=e["T"], m=f"{e['HN']} – {e['AN']}", l=e["_l"], **{k: {q: v[q] for q in ("ev", "dep", "toplam", "ust", "n")} for k, v in B.items()}))
        S = [s for s in secenekler(e, x, arsiv_gorus(B), DG.get(str(e["C"])), B.get("korner")) if s["pr"] >= KURAL["pr_min"]]
        if not S: elenen["pr düşük"] += 1; continue
        S = [s for s in S if s["mbs"] <= KURAL["mac"]]
        if not S: elenen["MBS"] += 1; continue
        for s in S: z = tutma(e, G, s["p"]); s["tut"] = sum(k for _, k, _ in z) / sum(n for *_, n in z) if z else 0
        # önce öncelikli pazar, sonra Nesine'de olan, sonra hedef %60-69 (o aralıkta yoksa daha güvenlisi); kalanlarda en yüksek güven, eşitse son maçlarda daha çok tutan
        S.sort(key=lambda s: (not ONCELIK.match(s["p"]), s["dn"], s["pr"] >= KURAL["pr_ust"], -s["pr"], -s["tut"], -s["o"]))
        its.append(futbol_item(e, x, S, t, A, B, G, DG.get(str(e["C"]), {}).get("API-Football", {}).get("eksik")))
    C, yedek = kupon_kur(its, gun); bv = [e for e in ev if e["GT"] == 2]; bk = basket(bv, gun, t, DG, basket_gecmis(bv, gun))
    en = C[0]["conf"] if C else 0
    note = (f"En güvenilir kupon %{tr(en,1)}; art arda 5 basamak ≈ %{tr(100*(en/100)**5,1)}." if C else "Seçili liglerde kurallara uyan futbol kuponu yok; bugün pas." if fut else "Seçili liglerde bugün futbol maçı yok; bugün pas.") + \
           (f" Bugün {KURAL['kupon']} yerine {len(C)} kupon var: kalan maçlar güven ya da MBS kuralına takıldı." if C and len(C) < KURAL["kupon"] else "")
    yay = {f"{i['code']}|{i['p']}": dis.yazilan_oran(DG.get(str(i["code"]), {}).get("Avrupa piyasası"), i["p"]) for c in oku(os.path.join(VERI, f"{gun}.json"), {}).get("coupons", []) for i in c["items"] if i.get("code")}
    d = dict(date=str(gun), disOran={k: [tr(v) if v else None for v in z] for k, z in yay.items() if any(z)}, oddsAt=damga(t) + " (Nesine)", note=note, coupons=C, basket=bk, yedek=yedek[:6], maclar=sorted(M, key=lambda m: m["t"]),
             tarama=dict(futbol=len(fut), bulten=tum, basket=sum(e["GT"] == 2 for e in ev), gecmis=sum(bool(GM.get(str(e["C"]))) for e in fut), model=sum(bool(v) for v in X.values()), dis={ad: sum(ad in v for v in DG.values()) for ad, _ in dis.KAYNAK.values()}, aday=len(its), elenen=elenen))
    yaz(os.path.join(AUTO, f"{gun}.json"), d); oran_izle(ev, gun); karne()
    with open(os.path.join(AUTO, "ozet.md"), "w", encoding="utf8") as f: f.write(ozet(d))
    print(ozet(d))

# ---------- risk ve karne ----------
def basabas(o): return tr(100 / sayi(o), 1)

def risk(o, conf):
    """Çeyrek Kelly, kasanın en çok %1'i. Tutar yok, yalnızca yüzde. Ajan bu tavanı düşürebilir, yükseltemez."""
    o, q = sayi(o), float(conf) / 100; f = (q * o - 1) / (o - 1) / 4
    return f"risk: en çok kasanın %{tr(min(100 * f, 1), 1)}'i" if f >= .001 else f"risk: pas (başa baş için güven %{tr(100 / o, 1)} gerekir)"

def oran_izle(ev, gun):
    """Kupondaki futbol seçimlerinin oranını izler: ilk görülen ve maçtan önce son görülen. Kapanışta oran düştüyse piyasa seçimi haklı bulmuş demektir."""
    y = os.path.join(AUTO, "oran.json"); O = oku(y, {}); t = simdi(); E = {str(e["C"]): e for e in ev if e["GT"] == 1 and e["_t"] > t}
    for g in {str(gun), str(t.date() - dt.timedelta(days=1))}:
        for d in (oku(os.path.join(VERI, g + ".json"), {}), oku(os.path.join(AUTO, g + ".json"), {})):
            for i in [i for c in d.get("coupons", []) for i in c["items"] if str(i.get("code")) in E]:
                o = next((s["o"] for s in secenekler(E[str(i["code"])], None, kor=KOR_ORAN) if s["p"] == i["p"]), None)
                if o: O.setdefault(g, {}).setdefault(f"{i['code']}|{i['p']}", {"ilk": o}).update(son=o, zaman=t.isoformat(timespec="minutes"))
    yaz(y, {g: O[g] for g in sorted(O)[-90:]})

def karne():
    """Yayınlanan bütün kuponların karnesi: tür, lig ve oran aralığına göre tutan / beklenen / 1 birimlik düz oyunda dönüş."""
    K = {}; S = oku(os.path.join(AUTO, "sonuc.json"), {}); OR = oku(os.path.join(AUTO, "oran.json"), {}); BR = []; KP = []; MP = []
    def ekle(grup, ad, tuttu, pr, o):
        k = K.setdefault(grup, {}).setdefault(ad, dict(n=0, tutan=0, beklenen=0, donus=0)); k["n"] += 1; k["tutan"] += tuttu; k["beklenen"] += pr / 100; k["donus"] += sayi(o) * tuttu
    for f in sorted(glob.glob(VERI + "/20*.json")):
        d = oku(f, {}); uygula(d.get("coupons", []), S.get(d.get("date"), {}))
        for c in d.get("coupons", []):
            b = "Basket" in c["name"]
            if c["status"] in ("won", "lost"):
                ekle("kupon", "Basket" if b else "Futbol", c["status"] == "won", float(c["conf"]), c["odd"])
                if d["date"] >= str(simdi().date() - dt.timedelta(days=7)): ekle("kupon_7gun", "Basket" if b else "Futbol", c["status"] == "won", float(c["conf"]), c["odd"])
            for i in c["items"]:
                if i["res"] not in ("won", "lost") or not i.get("pr"): continue
                w = i["res"] == "won"; p = i["p"]; o = sayi(i["o"])
                if b: ekle("secim", "Basket", w, i["pr"], i["o"]); continue
                BR.append((i["pr"] / 100, w))
                if i.get("pm") and i.get("pl"): MP.append((sayi(i["pm"]) / 100, sayi(i["pl"]) / 100, w))
                z = OR.get(d["date"], {}).get(f"{i.get('code')}|{p}")
                if z: KP.append(o / z["son"] - 1)
                ekle("secim", "Futbol", w, i["pr"], i["o"]); ekle("lig", i["l"].strip(), w, i["pr"], i["o"])
                ekle("tur", "Korner" if "Korner" in p else "Maç sonucu" if p.startswith("MS ") else "Çifte şans" if "ÇŞ" in p else "Üst" if "Üst" in p else "Alt" if "Alt" in p else "Diğer", w, i["pr"], i["o"])
                ekle("oran", "1,10 altı" if o < 1.1 else "1,10–1,19" if o < 1.2 else "1,20–1,29" if o < 1.3 else "1,30 ve üstü", w, i["pr"], i["o"])
                ekle("model", "Model görüşü var" if i.get("pl") else "Model yok", w, i["pr"], i["o"])
    for g in K.values():
        for k in g.values(): k["beklenen"] = round(k["beklenen"], 1); k["donus"] = round(k["donus"], 2)
    if BR:      # Brier: tahminin karesel hatası, düşük iyi. temel = her seçime ortalama tutma oranını yazsaydık
        m = sum(w for _, w in BR) / len(BR)
        K["olcum"] = dict(n=len(BR), brier=round(sum((p - w) ** 2 for p, w in BR) / len(BR), 4), temel=round(m * (1 - m), 4),
                          kapanis_n=len(KP), dusen=sum(x > .001 for x in KP), kapanis_ort=round(100 * sum(KP) / len(KP), 2) if KP else None)
        K["olcum"]["aralik"] = wilson(sum(w for _, w in BR), len(BR)); K["olcum"]["beklenen"] = round(100 * sum(p for p, _ in BR) / len(BR), 1)
    if len(MP) >= 5:      # aynı seçimlerde piyasa ile modelin log kaybı; ortalama fark ve %95 payı. Pay farktan büyükse karar verilemez
        lk = lambda p, w: -math.log(max(min(p if w else 1 - p, 1), 1e-6)); F = [lk(l, w) - lk(m, w) for m, l, w in MP]; n = len(F); f = sum(F) / n
        K["yaris"] = dict(n=n, piyasa=round(sum(lk(m, w) for m, _, w in MP) / n, 4), model=round(sum(lk(l, w) for _, l, w in MP) / n, 4), fark=round(f, 4), pay=round(1.96 * (sum((x - f) ** 2 for x in F) / (n - 1) / n) ** .5, 4))
    K["pay"] = pay_olc(arsiv_oku())
    yaz(os.path.join(AUTO, "karne.json"), K)

def wilson(k, n, z=1.96):
    """Tutma oranının %95 aralığı (yüzde)."""
    p = k / n; o = (p + z * z / 2 / n) / (1 + z * z / n); y = z * (p * (1 - p) / n + z * z / 4 / n / n) ** .5 / (1 + z * z / n)
    return [round(100 * (o - y), 1), round(100 * (o + y), 1)]

def yaris_yorum(y): return "fark henüz şanstan ayırt edilemiyor" if abs(y["fark"]) <= y["pay"] else "piyasa daha isabetli" if y["fark"] > 0 else "model daha isabetli"

def karne_satiri():
    K = oku(os.path.join(AUTO, "karne.json"), {})
    y = lambda g, a: (lambda k: f"{a} {k['tutan']}/{k['n']} (beklenen {tr(k['beklenen'],1)}, 1 birimlik oyunda {tr(k['n'],0)} → {tr(k['donus'],1)})")(K[g][a])
    m = K.get("olcum"); ol = [f"Ölçüm: Brier {tr(m['brier'],3)} (hep ortalama yazsak {tr(m['temel'],3)}; düşük iyi)" + (f" · kapanışta oranı düşen {m['dusen']}/{m['kapanis_n']}, ortalama fark %{tr(m['kapanis_ort'],1)}" if m["kapanis_n"] else "")] if m else []
    if m and m.get("aralik"): ol.append(f"Seçimler: beklenen %{tr(m['beklenen'],1)}, gerçekte %95 aralık %{tr(m['aralik'][0],0)}–%{tr(m['aralik'][1],0)}")
    if (r := K.get("yaris")): ol.append(f"Piyasa mı model mi ({r['n']} seçim, log kaybı düşük iyi): piyasa {tr(r['piyasa'],3)}, model {tr(r['model'],3)} → {yaris_yorum(r)}")
    if (r := K.get("pay") or {}).get("fark"): ol.append(f"Pay ayıklama ({r['n']} maç): " + ", ".join(f"{y} {tr(v,4)}" for y, v in r["kayip"].items()) + "".join(f" · {y} {'daha iyi, geçiş düşünülmeli' if v[0] < -v[1] and r['n'] >= 1000 else 'için karar erken' if v[0] < 0 else 'daha iyi değil'}" for y, v in r["fark"].items()))
    return "\n".join(["## Karne"] + ol + [f"{b}: " + " · ".join(y(g, a) for a in K[g]) for g, b in (("kupon", "Kuponlar"), ("kupon_7gun", "Son 7 gün"), ("tur", "Seçim türü"), ("oran", "Oran"), ("model", "Model")) if g in K])

def kasa(ladder):
    """Yalnızca Yusuf'un oynadım dediği kuponların birim cinsinden durumu (tutar yok)."""
    with open(ladder, encoding="utf8") as f: ham = f.read()
    try: L = json.loads(ham)
    except ValueError: L = next(json.loads(s) for s in ham.splitlines() if s.startswith("{"))
    L = L.get("data", L); T = [(r["date"], c) for r in L["rungs"] for c in r["coupons"]] + [(g, c) for g, cs in L.get("extra", {}).items() for c in cs]
    O = sorted(((g, c["status"], sayi(c["odd"])) for g, c in T if c.get("played") and c["status"] in ("won", "lost")), key=lambda x: x[0])
    if not O: print("Oynandı işaretli, sonuçlanmış kupon yok."); return
    son = [x for x in O if x[0] >= str(simdi().date() - dt.timedelta(days=7))]; kayip = 0
    for x in reversed(O):
        if x[1] == "won": break
        kayip += 1
    print(f"Oynanan {len(O)} kupon; son 7 günde {len(son)} kupon, net {tr(sum(o - 1 if s == 'won' else -1 for _, s, o in son),2)} birim; üst üste kayıp {kayip}.")

def ozet(d):
    """Yorum için kısa özet: uzun analizler yok, yalnızca karar için gerekenler."""
    s = lambda i: f"{i['code']} | {i['t']} {i['m']} | {i['l']} | {i['p']} {i['o']} | piyasa {i['pm']} model {i.get('pl') or '-'} geçmiş {(i.get('_s') or [{}])[0].get('pa') or '-'}{''.join(f" · {ad} {v}" for ad, v in ((i.get('_s') or [{}])[0].get('dis') or {}).items())} → %{i['pr']} (başa baş %{basabas(i['o'])}) | alt: {'; '.join(i['alt']) or '-'}" + (f" | ⚠ {', '.join(i['_uyari'])}" if i.get("_uyari") else "")
    def bs(i):
        b = i.get("_b") or {}
        return [f"  birleşik: " + " | ".join(f"{k} {tr(b[k],1)} (" + ", ".join(f"{c}Ü %{p}" for c, p in b["ust"][k].items()) + ")" for k in CIZGI if k in b)] if b.get("ust") else []
    ek = lambda i: ["  eksik (API-Football): " + "; ".join(f"{ad}: {', '.join(L[:8])}" for ad, L in i["_eksik"].items())] if i.get("_eksik") else []
    st = lambda L: [z for i in L for z in [s(i)] + bs(i) + ek(i)]
    T = d["tarama"]
    o = [f"# {d['date']} taslak · oranlar {d['oddsAt']}", f"Seçili liglerde {T['futbol']} futbol maçı var (bültende {T['bulten']}); {T['aday']} aday; güven yüzünden {T['elenen']['pr düşük']}, MBS yüzünden {T['elenen']['MBS']} maç elendi.", d["note"]]
    for c in d["coupons"] + d["basket"]: o += [f"\n## {c['name']} · oran {c['odd']} · güven %{c['conf']} · {risk(c['odd'], c['conf'])}"] + st(c["items"])
    if d["yedek"]: o += ["\n## Yedek"] + st(d["yedek"])
    o += ["", karne_satiri()]
    o.append(f"\nBirleşik istatistiği olan maç: {sum('gol' in m for m in d['maclar'])}/{len(d['maclar'])}")
    return "\n".join(o) + "\n"

# ---------- sonuç ----------
def sonucla(p, m, ft, iy, ik=None):
    """Seçim metnini skora göre sonuçlar. ik: ilk yarı kornerleri (ev, dep). Tanımadığı ya da verisi olmayan seçimde None döner (elle bakılır)."""
    if (k := re.match(r"İY Korner (\d+,5) (Alt|Üst)\b", p)): return (sum(ik) > sayi(k[1])) == (k[2] == "Üst") if ik else None
    h, a = ft; ts = lambda s: s.lower().replace("i̇", "i")
    if (k := re.match(r"Hnd \(([+-]?\d+(?:,\d)?)\) ([12])\b", p)):
        f = h + sayi(k[1]) - a; return None if f == 0 else (f > 0) == (k[2] == "1")
    if p.startswith("2. Yarı") or p.startswith("2Y"):
        if not iy: return None
        h, a = h - iy[0], a - iy[1]; p = re.sub(r"^(2\. Yarı|2Y) ", "", p)
    elif p.startswith("İY "):
        if not iy: return None
        h, a = iy; p = p[3:]
    if (k := re.match(r"(?:MS|ÇŞ) ([12X](?:-[12X])?)(?= |$)", p)): return ("1" if h > a else "2" if a > h else "X") in k[1].split("-")
    if (k := re.match(r"KG (Var|Yok)\b", p)): return (h > 0 and a > 0) == (k[1] == "Var")
    ust = lambda n, c, y: (n > sayi(c)) == (y == "Üst")
    if (k := re.search(r"\b(Ev|Dep)\.? (\d+,5) (Alt|Üst)", p)): return ust(h if k[1] == "Ev" else a, k[2], k[3])
    if (k := re.match(r"(?:Toplam )?(\d+,5) (Alt|Üst)\b", p)): return ust(h + a, k[1], k[2])
    if (k := re.match(r"(.+?)( İY)? (\d+,5) (Alt|Üst)\b", p)):
        if k[2]:
            if not iy: return None
            h, a = iy
        ev, dep = (ts(s) for s in m.split(" – ")); tk = ts(k[1])
        if ev.startswith(tk) != dep.startswith(tk): return ust(h if ev.startswith(tk) else a, k[3], k[4])
    return None

# Kodlar bilinen maçların yayımlanmış istatistikleriyle eşleştirildi (Chelsea–Villa, Bilbao–Betis, 21 Ara 2026).
# Emin olunmayan kodlar arşivde ham durur, burada kullanılmaz.
IST = {"korner": "1", "sari": "3", "isabet": "6", "faul": "13", "top": "11", "sut": "119", "xg": "121"}

def ist(r, ad):
    m = re.search(rf"(?:^| ){IST[ad]}:([\d.]+)/([\d.]+)", r["ist"] or ""); return (float(m[1]), float(m[2])) if m else None

def aralarinda(G, e):
    M = [r for r in G or [] if {r["ev"], r["dep"]} == {e["HN"], e["AN"]}][-5:]
    return [f"Aralarındaki son {len(M)} maç istatistiği: " + " · ".join(f"{r['ev']} {r['ms_ev']}-{r['ms_dep']} {r['dep']}" for r in reversed(M)) + f"; 2,5 üst {sum(r['ms_ev']+r['ms_dep'] > 2 for r in M)}/{len(M)}."] if len(M) >= 2 else []

def xg_satiri(A, e):
    P = []
    for ad in (e["HN"], e["AN"]):
        V = seri(A, ad, "xg")
        if len(V) >= 3: P.append(f"{ad} {tr(sum(v[0] for v in V)/len(V))} üretti / {tr(sum(v[1] for v in V)/len(V))} verdi")
    return [f"xG istatistiği (son 5): {'; '.join(P)}."] if P else []

def ekstra(d):
    """Hakem, gol dakikaları ve ham istatistikler ('kod:ev/dep' biçiminde; kodların anlamı IST sözlüğünde)."""
    gol = [str(m.get("M") or "").strip("'") for m in d.get("ME") or [] if m.get("T") == 1 and not m.get("isDeleted")]
    st = {s["ET"]: f"{s['H']}/{s['A']}" for s in d.get("SE") or []}
    if 1 in st and 3 not in st and not any(m.get("T") == 5 for m in d.get("ME") or []): st[3] = "0/0"   # kartsız maçta kod hiç gelmiyor
    return [(d.get("RI") or {}).get("RN") or "", " ".join(gol), " ".join(f"{k}:{v}" for k, v in sorted(st.items()))]

def skor_al(kodlar):
    b = cek("nesine_skor", U_SKOR, NESINE, kodlar)
    if b is None: return {}
    R = {}
    for d in json.loads(b).get("d") or []:
        E = {s["T"]: (s["H"], s["A"]) for s in d.get("ES") or []}; bask = d.get("BTIP") == 2
        ft = E.get(1) if bask else E.get(3)      # futbolda yalnızca 90 dk skoru; basketbolda uzatma dahil
        if ft and str(d.get("ST", "")).upper() in ("MS", "UZ", "UZS", "PEN", "AET"): R[int(d["C"])] = (ft, E.get(2), ekstra(d))
    kaynak("nesine_skor", ok=True, durum="HTTP 200", adet=len(R)); return R

def sonuc():
    y = os.path.join(AUTO, "sonuc.json"); S = oku(y, {}); bugun = simdi().date(); bek = []
    for g in (str(bugun - dt.timedelta(days=i)) for i in range(4)):
        site = oku(os.path.join(VERI, g + ".json"), {}); tas = oku(os.path.join(AUTO, g + ".json"), {})
        for i in [i for c in site.get("coupons", []) + tas.get("coupons", []) + tas.get("basket", []) for i in c["items"]]:
            anahtar = f"{i.get('code')}|{i['p']}"
            if i.get("code") and anahtar not in S.get(g, {}): bek.append((g, anahtar, i))
    if not bek: print("bekleyen maç yok"); return
    R = skor_al(sorted({int(i["code"]) for _, _, i in bek})); n = 0; DV = oku(os.path.join(AUTO, "devre.json"), {})
    for g, k, i in bek:
        z = DV.get(str(i["code"])) or {}; ik = z.get("korner"); kn = f", İY korner {ik[0]}-{ik[1]}" if ik and "Korner" in i["p"] else ""
        if int(i["code"]) in R: ft, iy, _ = R[int(i["code"])]; sk = (f"İY {iy[0]}-{iy[1]}, " if iy else "") + f"MS {ft[0]}-{ft[1]}{kn}"; v = sonucla(i["p"], i["m"], ft, iy, ik)
        elif z and i["p"].startswith("İY "):      # ilk yarı seçimi devre arasında belli olur
            iy = z["iy"]; sk = f"İY {iy[0]}-{iy[1]}{kn}"; v = sonucla(i["p"], i["m"], iy, iy, ik)
            if v is None: continue
        else: continue
        S.setdefault(g, {})[k] = dict(m=i["m"], p=i["p"], pr=i["pr"], res="elle" if v is None else "won" if v else "lost", score=sk); n += 1
    if n: yaz(y, {g: S[g] for g in sorted(S)[-30:]})
    print(f"{len(bek)} bekleyen, {n} yeni sonuç")
    for g in sorted(S)[-2:]:
        for r in S[g].values(): print(g, r["res"], r["m"], "|", r["p"], "|", r["score"])

# ---------- yayınla ----------
def uygula(coupons, son):
    for c in coupons:
        for i in c["items"]:
            r = son.get(f"{i.get('code')}|{i['p']}")
            if i["res"] == "pending" and r and r["res"] != "elle": i["res"], i["score"] = r["res"], r["score"]
        v = [i["res"] for i in c["items"]]
        c["status"] = "lost" if "lost" in v else "won" if all(x in ("won", "void") for x in v) else "pending"

def yayinla(ladder, yorum, cikti):
    with open(ladder, encoding="utf8") as f: ham = f.read()
    try: L = json.loads(ham)
    except ValueError: L = next(json.loads(s) for s in ham.splitlines() if s.startswith("{"))
    ver = L.get("version"); L = L.get("data", L); Y = oku(yorum, {}) if yorum else {}
    S = oku(os.path.join(AUTO, "sonuc.json"), {}); gun = str(simdi().date()); D = oku(os.path.join(AUTO, gun + ".json"))
    for r in L["rungs"]:
        uygula(r["coupons"], S.get(r["date"], {}))
        o = [c["status"] for c in r["coupons"] if c.get("played")]; hepsi = all(c["status"] != "pending" for c in r["coupons"])
        if r["status"] == "pending":
            if o: r["status"] = "lost" if "lost" in o else "won" if all(x == "won" for x in o) else "pending"
            elif hepsi: r["status"] = "skipped"
    for g, cs in L.get("extra", {}).items(): uygula(cs, S.get(g, {}))
    eski = [json.loads(json.dumps(r)) | {"attempt": L["attempt"]} for r in L["rungs"]]
    son = L["rungs"][-1] if L["rungs"] else None; yeni = None
    if D and not any(r["date"] == gun for r in L["rungs"]) and D["coupons"]:
        if son and son["status"] == "pending": print("Önceki basamak bitmedi; yeni basamak eklenmedi.")
        else:
            if son and (son["status"] == "lost" or son["status"] == "won" and son["n"] >= L["steps"]):
                L["history"].append(dict(attempt=L["attempt"], end=son["date"], note=f"{son['n']}. basamakta yattı" if son["status"] == "lost" else "Merdiven tamamlandı"))
                L["attempt"] += 1; L["start"] = gun; L["rungs"] = []; n = 1
            else: n = 1 + max([r["n"] for r in L["rungs"] if r["status"] == "won"], default=0)
            C = D["coupons"]; hav = {str(i["code"]): i for i in D["yedek"]}
            for c in C:
                for k, i in enumerate(c["items"]):
                    yy = Y.get("mac", {}).get(str(i["code"]), {})
                    if yy.get("yedek"): i = c["items"][k] = hav.pop(str(yy["yedek"])); c["note"] = yy.get("neden", "")
                    if yy.get("alt"): alt_uygula(i, yy["alt"]); c["note"] = yy.get("neden", "")
                for i in c["items"]: i["why"] += Y.get("mac", {}).get(str(i["code"]), {}).get("why", [])
                a, b = c["items"]; c["note"] = " ".join(filter(None, [c["note"] if c["note"] != dis_notu([a, b]) else "", dis_notu([a, b])])); c.update(odd=tr(sayi(a["o"]) * sayi(b["o"])), conf=round(a["pr"] * b["pr"] / 100, 1), played=False)
                for i in c["items"]: i.pop("_s", None); i.pop("_uyari", None); i.pop("_b", None); i.pop("_eksik", None)
            cikar = {str(k) for k in Y.get("cikar", [])}; C = [c for c in C if not cikar & {str(i["code"]) for i in c["items"]}]
            C.sort(key=lambda c: -c["conf"])
            for c in C: c["note"] = risk_notu(c, Y)
            for k, c in enumerate(C, 1): c.update(name=f"Kupon {k}", id=f"d{int(gun[8:])}k{k}")
            yeni = dict(n=n, date=gun, oddsAt=D["oddsAt"], note=" ".join(filter(None, [f"Merdivenin {n}. basamağı ({L['attempt']}. deneme).", Y.get("not", ""), D["note"], "Kaybetmeyi göze alabileceğin kadarıyla oyna kral."])), status="pending", coupons=C)
            if C: L["rungs"].append(yeni)
            else: yeni = None; print("Bütün futbol kuponları çıkarıldı; bugün pas.")
    if D and D["basket"] and gun not in L.setdefault("extra", {}):
        for i in (i for c in D["basket"] for i in c["items"]): i["why"] += Y.get("mac", {}).get(str(i["code"]), {}).get("why", [])
        if not {str(k) for k in Y.get("cikar", [])} & {str(i["code"]) for c in D["basket"] for i in c["items"]}: L["extra"][gun] = [c | {"played": False, "note": risk_notu(c, Y)} for c in D["basket"]]
    if D and (Y.get("mac") or Y.get("risk")): ajan_kaydi(yorum, Y, gun)
    if yorum and D:      # Kupon Takibi'ndeki "son değerlendirme" bu ham listeyi Claude'a verir
        H = oku(os.path.join(AUTO, "dosya.json"), {}).get("mac", {}); sat = lambda M: [f"{x[0][5:]} {'iç' if x[1] else 'dep'} {x[2]} {x[3]}-{x[4]} {x[7]}" for x in M[:10]]
        for i in (i for r in ([yeni] if yeni else []) + [{"coupons": L["extra"].get(gun, [])}] for c in r["coupons"] for i in c["items"]):
            if (h := H.get(str(i["code"]))) and h.get("gec"): i["ham"] = dict(ev=sat(h["gec"]["h"]), dep=sat(h["gec"]["a"]), aralarinda=sat(h["gec"]["ara"]), tablo=h.get("tablo"))
        eksik = analizsiz(([yeni] if yeni else []) + [{"coupons": L["extra"].get(gun, [])}])
        T = Y.get("tartisma", {}); yok = [f"{i['code']} {i['m']}" for r in ([yeni] if yeni else []) + [{"coupons": L["extra"].get(gun, [])}] for c in r["coupons"] for i in c["items"] if not T.get(str(i["code"]), {}).get("s")]
        if yok: print("TARTIŞMA EKSİK:", "; ".join(yok))
        if eksik: print("ANALİZ EKSİK, analizci tamamlamadan yayınlama:", "; ".join(eksik))
    os.makedirs(cikti, exist_ok=True)
    yaz(os.path.join(cikti, "ladder.json"), {k: L[k] for k in ("attempt", "start", "history", "rungs", "extra")})
    for r in eski + ([yeni | {"attempt": L["attempt"]}] if yeni else []):
        cs = [{k: v for k, v in c.items() if k != "played"} for c in r["coupons"] + L["extra"].get(r["date"], [])]
        yaz(os.path.join(VERI, r["date"] + ".json"), dict(date=r["date"], n=r["n"], attempt=r["attempt"], oddsAt=r["oddsAt"], note=r["note"], status=r["status"], coupons=cs))
    yaz(os.path.join(VERI, "index.json"), {"dates": sorted(re.findall(r"\d{4}-\d\d-\d\d", " ".join(os.path.basename(f) for f in glob.glob(VERI + "/20*.json"))))})
    sn = dict(extra={gun: L["extra"][gun]} if gun in L["extra"] else {}, format=2, steps=L["steps"], attempt=L["attempt"], rungs=L["rungs"][-1:])
    with open(os.path.join(cikti, "snap.txt"), "w", encoding="utf8") as f: f.write("const SNAP=" + json.dumps(sn, ensure_ascii=False).replace("<", "\\u003c") + ";")
    print(f"Hazır. ladder/current okunan sürüm: {ver}. Yeni basamak: {yeni['n'] if yeni else 'yok'}")
    for r in L["rungs"][-2:]: print(r["date"], r["status"], [(c["name"], c["status"], c["odd"], c["conf"]) for c in r["coupons"]])

def analizsiz(R):
    """Yayındaki maçlardan analizcinin hiç yorum yazmadıkları."""
    return [f"{i['code']} {i['m']}" for r in R for c in r["coupons"] for i in c["items"] if not any(w.startswith("Yorum: ") for w in i["why"])]

def bloklar(s):
    """arastirma.md -> {maç kodu: metin}"""
    B = {}; k = ""
    for l in s.split("\n"):
        m = re.match(r"^[#*\-\s`]*(\d{6,8})\b", l); k = m[1] if m else k; B[k] = B.get(k, "") + l + "\n"
    return B

def ajan_kaydi(yorum, Y, gun, prova=False):
    """Üç ajanın son işi: ofis.html bunu gösterir. arastirma.md, yorum.json ile aynı klasörde beklenir."""
    D = oku(os.path.join(AUTO, gun + ".json"), {}); y = os.path.join(os.path.dirname(os.path.abspath(yorum)), "arastirma.md"); ar = ""
    if os.path.exists(y):
        with open(y, encoding="utf8") as f: ar = f.read()[:20000]
    M = {str(i["code"]): {k: i.get(k) for k in ("m", "l", "t", "p", "o", "pr")} for c in D.get("coupons", []) + D.get("basket", []) + [{"items": D.get("yedek", [])}] for i in c["items"]}
    Y = {k: Y[k] for k in ("not", "cikar", "risk", "mac", "tartisma") if k in Y}
    for x in Y.get("tartisma", {}).values(): x.setdefault("z", simdi().isoformat(timespec="minutes"))
    E = oku(os.path.join(AUTO, "ajan.json"), {})
    if E.get("gun") == gun and not E.get("prova") and not prova:      # aynı gün ikinci tur öncekini silmesin, üstüne eklensin
        e = E.get("yorum", {}); M = E.get("maclar", {}) | M
        for k in ("risk", "mac", "tartisma"): Y[k] = e.get(k, {}) | Y.get(k, {})
        Y["cikar"] = sorted({str(x) for x in e.get("cikar", []) + Y.get("cikar", [])})
        ar = "".join((bloklar(E.get("arastirma", "")) | bloklar(ar)).values())[:20000]
    yaz(os.path.join(AUTO, "ajan.json"), dict(gun=gun, zaman=simdi().isoformat(timespec="minutes"), prova=prova, arastirma=ar, yorum=Y, maclar=M))

def risk_notu(c, Y):
    ek = next((Y["risk"][str(i["code"])] for i in c["items"] if str(i["code"]) in Y.get("risk", {})), "")
    x = risk(c["odd"], c["conf"]); return " ".join(filter(None, [c.get("note", ""), x[0].upper() + x[1:] + ".", ek]))

def alt_uygula(i, p):
    s = next(s for s in i["_s"] if s["p"] == p)
    i.update(p=s["p"], o=tr(s["o"]), pm=s["pm"], pl=s["pl"], pr=s["pr"], mbs=s["mbs"], xo=s.get("xo"), xf=s.get("xf"), dn=s.get("dn", False))
    i["why"] = [f"Seçim: {s['anlam']} tutar, aksi halde yatar.", piyasa_satiri(s)] + \
               [w for w in i["why"] if "En olası" in w or w.startswith(("Kadro", "Model:"))] + ([f"Dış piyasa: Avrupa bahis şirketlerinin ortalama oranı {s['xo']}, Nesine {tr(s['o'])}."] if s.get("xo") and not s.get("dn") else []) + [f"Güven: %{s['pr']}."]

if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["sabah"]: sabah()
    elif a == ["oran"]:
        g = simdi().date()       # yalnızca bugün oynanacak kupon varsa bültene bakar
        if oku(os.path.join(VERI, f"{g}.json"), {}).get("coupons") or oku(os.path.join(AUTO, f"{g}.json"), {}).get("coupons"):
            ev = bulten()
            if ev: oran_izle(ev, g)
    elif a == ["sonuc"]: sonuc(); arsiv_isle(); karne()
    elif a == ["karne"]: karne(); print(karne_satiri())
    elif a[:1] == ["kasa"] and len(a) == 2: kasa(a[1])
    elif a[:1] == ["yayinla"] and len(a) in (3, 4): yayinla(a[1], a[2] if len(a) == 4 else None, a[-1])
    else: sys.exit(__doc__)
