"""Kupon motoru: veri toplar, kuralları uygular, taslak kupon ve kısa özet üretir. Yapay zekâ kullanmaz.

  python3 engine/kupon.py sabah               bülten + model -> data/auto/<gün>.json, ozet.md, kaynaklar.json
  python3 engine/kupon.py sonuc               biten maçlar   -> data/auto/sonuc.json
  python3 engine/kupon.py oran                kupondaki seçimlerin son oranı -> data/auto/oran.json
  python3 engine/kupon.py yayinla LADDER [YORUM] CIKTI_KLASORU
                                              yorumlanmış taslak -> site dosyası + ladder/current yazımı + SNAP satırı
  python3 engine/kupon.py ekle LADDER ISTEK CIKTI_KLASORU
                                              Yusuf isteyince yayındaki güne tek maç ya da basket kuponu ekler
  python3 engine/kupon.py karne | kasa LADDER  tutma karnesi | oynanan kuponların birim cinsinden durumu
Kurallar: sadece okuma, bahis yok, para yok. Reddeden siteye (403/429) aynı çalışmada tekrar gidilmez."""
import itertools, collections, csv, datetime as dt, glob, gzip, json, math, os, re, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dis_gorus as dis, korner, sezon

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERI = os.path.join(KOK, "data"); AUTO = os.path.join(VERI, "auto"); ARSIV = os.path.join(VERI, "arsiv")
TSI = dt.timezone(dt.timedelta(hours=3))
AY = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
# Yusuf, 26.12.2026: seçim güveni %75'in altına inmesin, zorlanınca en az %70
KURAL = dict(tur_kupon=2, mac=2, pr_hedef=75, pr_min=70, oran_min=1.06, kupon_oran=(1.10, 1.80), basket_oran=1.05, fark=8)
# Günün kuponları (Yusuf, 26.12.2026): her türden en çok 2 kupon, kupon başına 2 maç; ayrıca 1 basket kuponu
TUR = {"gol": ("1,5 Üst", re.compile(r"1,5 Üst$")), "korner": ("Korner", re.compile(r"((İY|Ev|Dep) )?Korner ")), "sonuc": ("Maç Sonucu", re.compile(r"MS |ÇŞ "))}
TEK_ORAN = 1.06      # tek maçta alt sınır (Yusuf, 28.12.2026: "Porto'yu da ekleyebilirsin, bu tarz hamleler yapabil")
TEK = "Günün Tek Maçı"      # her gün 1 tane, diğer kuponlarda kullanılmayan en güçlü seçim (Yusuf, 28.12.2026)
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
        kaynak(ad, ok=False, durum="günlük hak doldu, 03.00'te yenilenir" if ad == "bsd" and kod == 429 else f"HTTP {kod}" if kod else type(e).__name__, adet=0)
        print(f"{ad}: alınamadı ({e})"); return None

def cek_ham(url):
    """Yalnızca yoklama: (HTTP kodu, gelen bayt)"""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r: return r.status, len(r.read())
    except Exception as e: return getattr(e, "code", 0), 0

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
    s = simdi() + dt.timedelta(hours=36); kod_ekle({(str(e["_t"].date()), e["C"]): e.get("BRID") for e in out if e["_t"] < s})
    return out

def kod_ekle(Y):
    """iddaa.com canlı maça ayrı kod verir; Nesine koduyla ortak anahtar Betradar numarasıdır. kod.json: {gün: {Nesine kodu: Betradar}}, son 5 gün."""
    y = os.path.join(AUTO, "kod.json"); K = oku(y, {})
    for (g, c), br in Y.items():
        if br: K.setdefault(g, {})[str(c)] = int(br)
    yaz(y, {g: K[g] for g in sorted(K) if g >= str(simdi().date() - dt.timedelta(days=5))})

def lab_duzelt(x):
    """iddaa·lab "ms" anahtarları iddaa sırasında: "1" ev, "0" beraberlik, "2" deplasman. Bizde "0" ev, "1" beraberlik, "2" deplasman."""
    m = x.get("ms") or {}; return x | {"ms": {"0": m["1"], "1": m["0"], "2": m["2"]}} if {"0", "1", "2"} <= set(m) else x

def lab():
    """iddaa·lab bülten sayfasındaki gömülü model verisi (tek istek, bütün maçlar)."""
    b = cek("iddaa_lab", U_LAB)
    if b is None: return []
    try:
        s = "".join(json.loads('"' + x + '"') for x in
                    re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', b.decode("utf8"), re.S))
        d, _ = json.JSONDecoder().raw_decode(s[s.index('{"items":[{"match"'):])
        kaynak("iddaa_lab", ok=True, durum="HTTP 200", adet=len(d["items"])); return [lab_duzelt(x) for x in d["items"]]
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
                R[m["mid"]] = [g, ad.get(h["n"], h["n"]), ad.get(a["n"], a["n"]), h["fhs"], a["fhs"], h["rs"], a["rs"], e["_l"].strip() if e["_l"].strip().endswith(((m.get("l") or {}).get("n") or "?").strip()) else ""]
        if bitti: break          # site reddettiyse ya da düştüyse ısrar yok
        O["mac"][k] = sorted(R.values())
    else: kaynak("iddaa_gecmis", ok=True, durum="HTTP 200", adet=sum(bool(v) for v in O["mac"].values()))
    yaz(y, O)
    return {k: [dict(zip(("tarih", "ev", "dep", "iy_ev", "iy_dep", "ms_ev", "ms_dep", "lig"), m), ist="", kod="") for m in v] for k, v in O["mac"].items()}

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
    # sezon dosyası (sezon.py): kendi arşivimizde olan maç iki kez sayılmaz, ondan yalnızca eksik ilk yarı korneri alınır
    V = {(r["ev"], r["dep"]): r for r in M.values()}
    for f in glob.glob(ARSIV + "/sezon-*.csv"):
        with open(f, encoding="utf8", newline="") as h:
            for r in csv.DictReader(h):
                b = V.get((r["ev"], r["dep"]))
                if b and abs((dt.date.fromisoformat(b["tarih"]) - dt.date.fromisoformat(r["tarih"])).days) <= 1:
                    if (k := re.search(r"201:\S+", r["ist"])) and "201:" not in b["ist"]: b["ist"] += " " + k[0]
                    continue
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

KORNER_LIG = (5.52, 4.55)      # ev, deplasman: 2026-27, 13 lig, 1.962 maç
KOR_SON, KOR_AGIRLIK = 20, .7      # ölçüldü: SISTEM.md "korner hesabı"
KRN = None      # data/auto/korner.json; ilk kullanımda okunur, sabah() yeniler
def korner_bsd(A, e):
    """BSD'nin takım ortalamaları; kendi arşivimizde iki takımın da daha çok kornerli maçı varsa None (arşiv kullanılır)."""
    global KRN
    if KRN is None: KRN = korner.oku()
    z = korner.maca(KRN, e["HN"], e["AN"], e["_l"])
    return z if z and min(z[0]["g"][0], z[1]["g"][0], KOR_SON) > min(len(seri(A, e[k], "korner", None, KOR_SON)) for k in ("HN", "AN")) else None

def korner_beklenti(A, e):
    """Lig ortalaması + iki takımın (kendi kullandığı, rakibinin kullandığı) sapmasının %70'i. İki takımda da en az 5 kornerli maç gerekir."""
    if (z := korner_bsd(A, e)):
        (_, hk, hr), (_, dk, dr) = z[0]["g"], z[1]["g"]; lh, la = z[2] or KORNER_LIG; g = (lh + la) / 2
        return max(lh + KOR_AGIRLIK * ((hk + dr) / 2 - g), 1), max(la + KOR_AGIRLIK * ((dk + hr) / 2 - g), 1)
    H, D = seri(A, e["HN"], "korner", None, KOR_SON), seri(A, e["AN"], "korner", None, KOR_SON)
    if min(len(H), len(D)) < 5: return None
    L = [v for r in A if r["lig"].strip() == e["_l"].strip() and (v := ist(r, "korner"))]; o = lambda T, i: sum(v[i] for v in T) / len(T)
    lh, la = (o(L, 0), o(L, 1)) if len(L) >= 30 else KORNER_LIG; g = (lh + la) / 2
    return max(lh + KOR_AGIRLIK * ((o(H, 0) + o(D, 1)) / 2 - g), 1), max(la + KOR_AGIRLIK * ((o(D, 0) + o(H, 1)) / 2 - g), 1)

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
XG_AGIRLIK = .8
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
        if alan == "korner" and (z := korner_bsd(A, e)):
            h, d = korner_beklenti(A, e); T = [z[0]["s5"], z[0]["ev"], z[1]["s5"], z[1]["dep"]]; v = [tuple(t[1:]) if t[0] else None for t in T]
            B[alan] = dict(ev=round(h, 2), dep=round(d, 2), toplam=round(h + d, 2), ust={tr(c, 1): round(korner_p(h + d, c, "Üst")) for c in C}, n=[min(t[0], 5) for t in T], _o=[v[:2], v[2:]], bsd=1)
            continue
        X = G if alan == "gol" and G else A      # goller için iddaa.com geçmişi, korner ve kart için kendi arşivimiz
        H, D = [seri(X, e["HN"], alan), seri(X, e["HN"], alan, "ev")], [seri(X, e["AN"], alan), seri(X, e["AN"], alan, "dep")]
        if min(len(H[0]), len(D[0])) < 3: continue
        kb = korner_beklenti(A, e) if alan == "korner" else None
        if alan == "korner" and not kb: continue
        o = lambda T, i: [sum(v[i] for v in t) / len(t) for t in T if len(t) >= 3]   # 3 maçtan az saha verisi sayılmaz
        m = lambda L: sum(L) / len(L)
        h, d = (m(o(H, 0)) + m(o(D, 1))) / 2, (m(o(D, 0)) + m(o(H, 1))) / 2
        if alan == "gol":
            H2, D2 = [seri(X, e["HN"], alan, s, GOL_SON) for s in (None, "ev")], [seri(X, e["AN"], alan, s, GOL_SON) for s in (None, "dep")]
            h, d = gol_beklenti((m(o(H2, 0)) + m(o(D2, 1))) / 2, (m(o(D2, 0)) + m(o(H2, 1))) / 2, e["_l"])
            XH, XD = seri(A, e["HN"], "xg", None, GOL_SON), seri(A, e["AN"], "xg", None, GOL_SON)
            if min(len(XH), len(XD)) >= 5:      # xG varsa toplam gol ondan: golden daha isabetli çıktı (SISTEM.md)
                _, oe, od = next(x for x in LIG_GOL if e["_l"].startswith(x[0])); xt = (sum(map(sum, XH)) / len(XH) + sum(map(sum, XD)) / len(XD)) / 2
                k = (oe + od + XG_AGIRLIK * (xt - oe - od) - h - d) / 2; h, d = max(h + k, .2), max(d + k, .2)
        if kb: h, d = kb
        B[alan] = dict(ev=round(h, 2), dep=round(d, 2), toplam=round(h + d, 2), ust={tr(c, 1): round(korner_p(h + d, c, "Üst") if kb else ust_p(h + d, c)) for c in C},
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

BERABERE = 1.1      # Poisson beraberliği eksik sayar: 45.857 maçta beklenen %24,3, olan %26,1; ayrı tutulan 2.268 maçta da log kaybını düşürdü (27.12.2026)
def sonuc_p(h, a):
    """Beklenen gollerden maç sonucu olasılıkları {0: ev, 1: beraberlik, 2: deplasman}, beraberlik düzeltilmiş."""
    p = [(i, j, pois(i, h) * pois(j, a) * (BERABERE if i == j else 1)) for i in range(11) for j in range(11)]; t = sum(v for *_, v in p)
    return {k: sum(v for i, j, v in p if f(i, j)) / t for k, f in (("0", lambda i, j: i > j), ("1", lambda i, j: i == j), ("2", lambda i, j: i < j))}

def ust_guclu(S):
    """Aynı maçta 1,5 Üst en az o kadar güvenliyse ÇŞ 1-2 aday olmaz. 12.166 maçta ÇŞ 1-2 %76,2, yerine 1,5 Üst %79,6 tuttu (SISTEM.md)."""
    u = max((s["pr"] for s in S if s["p"] == "1,5 Üst"), default=0)
    return [s for s in S if s["p"] != "ÇŞ 1-2" or s["pr"] > u]

def arsiv_gorus(B):
    """Birleşik gol beklentisinden Poisson görüşü; iki takımın da en az ARSIV_MIN maçı gerekir. Maç sonucu, varsa takım gücü puanından (guc.py) hesaplanır."""
    g = B.get("gol")
    if not g or min(g["n"][0], g["n"][2]) < ARSIV_MIN: return None
    h, a = g["ev"], g["dep"]
    p = [(i, j, pois(i, h) * pois(j, a)) for i in range(11) for j in range(11)]; T = lambda f: sum(v for i, j, v in p if f(i, j))
    alt = T(lambda i, j: i + j < 3); var = T(lambda i, j: i and j)
    return dict(lambda_home=h, lambda_away=a, ms=sonuc_p(*(g.get("guc") or (h, a))),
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
KORNER_YAY, KORNER_YAY_TAKIM = 1.2, 1.4     # korner sayısının varyans/ortalama oranı (maç toplamı, tek takım), 1.962 maçtan; Poisson uçları olduğundan güvenli gösterir
KORNER_MST = {48: ("kor", ""), 49: ("iykor", "İY "), 822: ("evkor", "Ev "), 823: ("depkor", "Dep ")}

KOR_ORAN = {"toplam": 10, "ev": 5.5, "dep": 4.5}      # yalnızca oran okurken: korner pazarı da listelensin, yüzdeye bakılmaz

def korner_gorus(b, tur, c, yon):
    """Birleşik korner beklentisinden (birlestir) seçimin yüzdesi."""
    l = {"kor": b["toplam"], "iykor": b["toplam"] * IY_KORNER, "evkor": b["ev"], "depkor": b["dep"]}[tur]
    return korner_p(l, c, yon, KORNER_YAY_TAKIM if tur in ("evkor", "depkor") else KORNER_YAY)

def korner_p(l, c, yon, yay=KORNER_YAY):
    """Negatif binom ile korner alt/üst ihtimali (%)."""
    r = l / (yay - 1); q = 1 / yay
    alt = 100 * sum(math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1)) * q ** r * (1 - q) ** k for k in range(int(c) + 1))
    return alt if yon == "Alt" else 100 - alt

def korner_anlam(e, tur, c, y):
    kim = {"kor": "maçta toplam", "iykor": "ilk yarıda iki takım toplam", "evkor": e["HN"], "depkor": e["AN"]}[tur]
    return f"{kim} {f'en fazla {int(c)}' if y == 'Alt' else f'en az {int(c)+1}'} korner {'kullanırsa' if tur in ('evkor', 'depkor') else 'olursa'}"

def gol_anlam(e, tur, c, y):
    kim = {"ust": "maçta", "iy": "ilk yarıda", "ev": f"{e['HN']}", "dep": f"{e['AN']}"}[tur]
    return f"{kim} {f'en fazla {int(c)}' if y == 'Alt' else f'en az {int(c)+1}'} gol {'atarsa' if tur in ('ev','dep') else 'olursa'}"

VT_ON = 20      # takımların tutturma oranı az maçtan gelir: piyasa yüzdesi 20 maç sayılıp karıştırılır
def verimiz(e, V, p, pm):
    """Kendi verimiz: iki takımın son 20'şer maçında bu seçimin tutma oranı (gol iddaa.com geçmişi, korner arşiv)."""
    z = tutma(e, V[0], p, V[1]) if V else []
    if len(z) < 2: return None
    k, n = sum(q[1] for q in z), sum(q[2] for q in z); return round(100 * (k + VT_ON * pm / 100) / (n + VT_ON), 1)

def vt_say(p):
    """Takımların tutturma oranı seçime karışsın mı? Yalnızca kornerde. Gol ve maç sonucunda ölçüldü (27.12.2026, 14 lig, 2.678 seçim):
    bu oran piyasadan 4+ puan yüksekken seçimler %76,1 yerine %71,0, düşükken %76,2 yerine %80,6 tuttu; öne almak yanlış maçı seçtiriyordu."""
    return "Korner" in p

def siralama(i):
    """Seçim sırasında kullanılan yüzde: güven, kornerde güven ile kendi verimizin ortalaması. Ekrandaki güveni değiştirmez."""
    return i["pr"] if i.get("vt") is None or not vt_say(i["p"]) else (i["pr"] + i["vt"]) / 2

def secenekler(e, x, g=None, dg=None, kor=None, V=None):
    """kor: iki takımın birleşik korner beklentisi (birlestir). Korner geçmişi olmayan maçta korner seçimi üretilmez."""
    pazar = {(m["MTID"]): m for m in e["MA"]}; S = []; var = set()
    def ekle(p, anlam, tur, cizgi, yon, o, pm, mbs, dn=False):
        var.add(p)
        if o < KURAL["oran_min"]: return
        kr = tur.endswith("kor")
        pl = model_p(x, tur, cizgi, yon) if x and not kr else None
        pr = (pm + pl) / 2 if pl is not None else pm - 1
        pa = (korner_gorus(kor, tur, cizgi, yon) if kor else None) if kr else model_p(g, tur, cizgi, yon) if g else None
        dp = {ad: round(v, 1) for ad, q in (dg or {}).items() if (v := dis.ihtimal(q, tur, cizgi, yon, IY)) is not None}
        vt = verimiz(e, V, p, pm); L = [v for v in (pa, vt if vt_say(p) else None, *dp.values()) if v is not None]
        if L and sum(L) / len(L) < pr: pr = (pr + sum(L) / len(L)) / 2      # geçmiş, (kornerde) kendi verimiz ve dış görüşler güveni düşürebilir, yükseltemez
        xo = dis.dis_oran((dg or {}).get("Avrupa piyasası"), tur, cizgi, yon)
        xf = dis.yazilan_oran((dg or {}).get("Avrupa piyasası"), p)[1]
        S.append(dict(vt=vt, xo=tr(xo) if xo else None, xf=tr(xf) if xf else None, dis=dp, pa=round(pa, 1) if pa is not None else None, p=p, anlam=anlam, o=o, pm=round(pm, 1), pl=round(pl, 1) if pl is not None else None, pr=int(pr), mbs=mbs, dn=dn))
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
        elif m.get("MST") in KORNER_MST and m["SOV"] % 1 == .5 and len(m["OCA"]) == 2:
            for n, o, p in pay_ayikla(m):
                y = ("Alt", "Üst")[n-1]; c = m["SOV"]; tur, on = KORNER_MST[m["MST"]]
                ekle(f"{on}Korner {tr(c,1)} {y}", korner_anlam(e, tur, c, y), tur, c, y, o, p, m["MBS"])
    av = (dg or {}).get("Avrupa piyasası") or {}      # Nesine'nin oran vermediği, Avrupa şirketlerinin verdiği seçimler
    for p, anlam, tur, c, y in [(f"MS {k}", a, "ms", 0, k) for k, a in (("1", "ev sahibi kazanırsa"), ("X", "maç berabere biterse"), ("2", "deplasman kazanırsa"))] + \
                               [(f"ÇŞ {k}", a, "cs", 0, k) for k, a in (("1-X", "deplasman kazanmazsa"), ("1-2", "maç berabere bitmezse"), ("X-2", "ev sahibi kazanmazsa"))] + \
                               [(f"{tr(float(k),1)} {y}", gol_anlam(e, "ust", float(k), y), "ust", float(k), y) for k in av.get("au", {}) for y in ("Alt", "Üst")] + \
                               [(f"{on}Korner {tr(float(c),1)} {y}", korner_anlam(e, tur, float(c), y), tur, float(c), y) for tur, on in KORNER_MST.values() for k in av.get("pd", {}) if k.startswith(tur + " ") for _, c, y in (k.split(" "),)]:
        if p in var: continue
        o, pm = dis.dis_oran(av, tur, c, y), dis.ihtimal(av, tur, c, y)
        if o and pm is not None: ekle(p, anlam, tur, c, y, o, pm, 1, True)
    return sorted(S, key=lambda s: (-s["pr"], -s["o"]))

def tutma(e, G, p, A=()):
    """Seçim iki takımın son 20 maçında kaç kez tutardı: [(takım, tutan, maç)]. Takım, bugünkü gibi ev sahibi ya da deplasman yerine konur."""
    R = []; ad = f"{e['HN']} – {e['AN']}"
    if "Korner" in p:      # iddaa.com geçmişinde korner yok: kendi arşivimiz ve sezon dosyası
        alan = "iykorner" if p.startswith("İY") else "korner"
        for k, ev in (("HN", True), ("AN", False)):
            V = [v if ev else v[::-1] for v in seri(A, e[k], alan, None, 20)]
            if len(V) >= 5: R.append((e[k], sum(bool(sonucla(p, ad, (0, 0), (0, 0), v, v)) for v in V), len(V)))
        return R
    for k, ev in (("HN", True), ("AN", False)):
        V = [sonucla(p, ad, *(((r["ms_ev"], r["ms_dep"]), (r["iy_ev"], r["iy_dep"])) if (r["ev"] == e[k]) == ev else ((r["ms_dep"], r["ms_ev"]), (r["iy_dep"], r["iy_ev"])))) for r in G or [] if e[k] in (r["ev"], r["dep"])][-20:]
        V = [v for v in V if v is not None]
        if len(V) >= 5: R.append((e[k], sum(V), len(V)))
    return R

def piyasa_satiri(s):
    return f"Piyasa: Nesine bu seçime oran vermiyor. Avrupa bahis şirketlerinin ortalama oranı {tr(s['o'])} → pay ayıklanınca %{tr(s['pm'],1)}." if s.get("dn") else f"Piyasa: Nesine oranı {tr(s['o'])} → pay ayıklanınca %{tr(s['pm'],1)}."

def eksik_bul(D):
    """(kaynak adı, {takım: [oyuncu]}) ya da None"""
    return next(((ad, D[ad]["eksik"]) for ad in ("BSD",) if D.get(ad, {}).get("eksik")), None)
def eksik_yazi(E): return f"({E[0]}): " + "; ".join(f"{ad}: {', '.join(L[:8]) or 'bildirilen eksik yok'}" for ad, L in E[1].items())
def futbol_item(e, x, S, t, A, B, G, eksik=None):
    F = [(takim(G or A, e[k])[-5:], e[k]) for k in ("HN", "AN")]
    s = S[0]; ad = f"{e['HN']} – {e['AN']}"; m_ = s["pl"] is not None; fark = abs(s["pm"] - s["pl"]) if m_ else 0; kr = "Korner" in s["p"]
    why = [f"Seçim: {s['anlam']} tutar, aksi halde yatar.",
           piyasa_satiri(s)]
    if (z := tutma(e, G, s["p"], A)): why.append("Son maçlarda bu seçim: " + ", ".join(f"{a} {k}/{n} tutardı" for a, k, n in z) + ".")
    if kr and "korner" not in B: why.append("Korner geçmişi: iki takımın yeterli kornerli maçı yok, yalnızca piyasaya bakıldı.")
    elif kr: why.append(f"Korner beklentisi: {e['HN']} {tr(B['korner']['ev'],1)}, {e['AN']} {tr(B['korner']['dep'],1)}, maç geneli {tr(B['korner']['toplam'],1)}, ilk yarı {tr(B['korner']['toplam']*IY_KORNER,1)}.")
    elif x and m_:
        why += [f"iddaa·lab modeli: beklenen gol {tr(x['lambda_home'])} – {tr(x['lambda_away'])}, bu seçim %{tr(s['pl'],1)}.",
                f"En olası skorlar (model): {skorlar(x)}."]
    else: why.append("Model: iddaa·lab bu maçı kapsamıyor" + ("." if s["dis"] else ", ikinci görüş yok."))
    why += [form_satiri(T, ad_) for T, ad_ in F if len(T) >= 3]
    why += birlesik_satirlar(B, e) + aralarinda(G, e) + xg_satiri(A, e)
    if (q := B.get("gol", {}).get("guc")) and re.match("MS |ÇŞ ", s["p"]): why.append(f"Takım gücü (rakibe göre düzeltilmiş): beklenen gol {tr(q[0],1)} – {tr(q[1],1)}.")
    if s["pa"] is not None: why.append(f"Geçmiş maç istatistiği: iki takımın birleşik {'korner' if kr else 'gol'} beklentisine göre bu seçim %{tr(s['pa'],1)}.")
    if s["xo"] and not s["dn"]: why.append(f"Dış piyasa: Avrupa bahis şirketlerinin ortalama oranı {s['xo']}, Nesine {tr(s['o'])}.")
    if s["dis"]: why.append("Dış görüş: " + ", ".join(f"{ad} %{tr(v,1)}" for ad, v in s["dis"].items()) + ".")
    why += [f"Risk: Seçimin yatma ihtimali %{100-s['pr']}." + (f" Piyasa ile model arasında {tr(fark,0)} puan fark var." if fark > KURAL["fark"] else ""),
            "Kadro ve sakatlık " + eksik_yazi(eksik) + "." if eksik else "Kadro ve sakatlık: otomatik sistem kontrol etmedi.",
            f"Güven: " + (f"(%{tr(s['pm'],1)} piyasa + %{tr(s['pl'],1)} model) / 2" if m_ else f"%{tr(s['pm'],1)} piyasa − 1 puan (model yok)") +
            (", geçmiş maçlar ve dış görüşler daha düşük olduğu için aşağı çekildi" if (L := [v for v in (s["pa"], s.get("vt") if vt_say(s["p"]) else None, *s["dis"].values()) if v is not None]) and sum(L) / len(L) < s["pr"] else "") + f" → %{s['pr']}."]
    return dict(id=str(e["C"]), code=e["C"], m=ad, l=e["_l"], t=e["T"], mbs=s["mbs"], p=s["p"], o=tr(s["o"]), pm=s["pm"], pl=s["pl"],
                pf=None, px=None, xf=s["xf"], xo=s["xo"], dn=s["dn"], pr=s["pr"], vt=s.get("vt"), res="pending", score="",
                alt=[f"{q['p']} {tr(q['o'])}{' (Nesine yok)' if q['dn'] else ''} (%{q['pr']})" for q in S[1:4]], why=why,
                src=[f"Nesine bülteni ({damga(t)})", f"iddaa·lab modeli ({damga(t)})" if x else "iddaa·lab: bu maç yok",
                     "iddaa.com takım geçmişi (son 20 maç)" if G else "Takım geçmişi: iddaa.com'da yok", ("Korner: BSD, bu sezonun maçları" if B["korner"].get("bsd") else "Korner, kart ve xG: bu sezonun maçları (Sportmonks) ve kendi arşivimiz") if "korner" in B else "Korner ve kart: arşivde yeterli maç yok", *[f"Dış görüş: {ad}" for ad in s["dis"]], "Kadro: otomatik kontrol edilmedi"],
                form=dict(h=form_kutu(*F[0]), a=form_kutu(*F[1])), _b={k: v["toplam"] for k, v in B.items()} | {"ust": {k: v["ust"] for k, v in B.items()}}, _eksik=eksik, _s=S[:4], _uyari=[w for w, v in (("korner geçmişi yok, yalnızca piyasa", "Korner" in s["p"] and not B.get("korner")), (f"güven %{KURAL['pr_hedef']} altında", s["pr"] < KURAL["pr_hedef"]), ("Nesine'de yok, dış oran", s["dn"]), ("model yok", not m_ and not s["dis"]), (f"piyasa-model farkı {tr(fark,0)}", fark > KURAL["fark"])) if v])

def sira(i):
    """Önce hata analistinin ek kontrolüne takılmayan, sonra hedef güveni tutan, sonra güveni en yüksek olan (eşitse oranı yüksek olan). Nesine'de oranı olmayan seçim geriye atılmaz, dış oran yeter (Yusuf, 27.12.2026). Güven x oran kullanılmaz: Nesine'de her güven düzeyinde aynı çıkıyor (0,83), sırayı rastgele yapıyordu."""
    return "ders" in (i.get("_hata") or []), i["pr"] < KURAL["pr_hedef"], bool(i.get("_hata")), -siralama(i), -sayi(i["o"])

ON_EK = {"gol": "u", "korner": "r", "sonuc": "s", "tek": "t"}      # Genel Kupon'unki "g"
def anahtarla(R, yedek):
    """Aynı maç farklı bahisle başka kuponda da varsa sonrakiler türünün harfiyle ayrı anahtar alır (k: "s123"); yorum, puan ve tartışma karışmaz."""
    G = set()
    for t, L, n in [(c["tur"], c["items"], k) for c in R for k in range(len(c["items"]))] + [(i["tur"], yedek, k) for k, i in enumerate(yedek)]:
        i = L[n]
        if str(i["code"]) in G: L[n] = i | {"k": ON_EK[t] + str(i["code"])}
        G.add(str(i["code"]))

def kupon_kur(T, gun):
    """T: {tür: maçlar}. Bir maç farklı bahisle birden çok kupona girebilir (Yusuf, 30.12.2026); aynı bahis tekrarlanmaz. Her tür kendi en güçlü maçlarını alır."""
    lo, hi = KURAL["kupon_oran"]; C = {t: [] for t in TUR}; T = {t: sorted(T.get(t, []), key=sira) for t in TUR}; BOS = []
    for t in TUR:
        L = T[t]
        for _ in range(KURAL["tur_kupon"]):
            c = next(((a, b) for k, a in enumerate(L) for b in L[k+1:] if a["code"] != b["code"] and lo <= sayi(a["o"]) * sayi(b["o"]) <= hi), None)
            if not c: break
            C[t].append(list(c)); L = [i for i in L if i["code"] not in {z["code"] for z in c}]
        BOS += [i | {"tur": t} for i in L]
    R = [dict(tur=t, name=f"{TUR[t][0]} Kuponu {k}", odd=tr(sayi(c[0]["o"]) * sayi(c[1]["o"])), conf=round(c[0]["pr"] * c[1]["pr"] / 100, 1), status="pending", note=dis_notu(c), items=c)
         for t in TUR for k, c in enumerate(sorted(C[t], key=lambda c: -c[0]["pr"] * c[1]["pr"]), 1)]
    for n, c in enumerate(R, 1): c["id"] = f"d{gun.day}k{n}"
    if (i := min((i for i in BOS if tek_olur(i)), key=sira, default=None)):
        BOS = [z for z in BOS if (z["code"], z["p"]) != (i["code"], i["p"])]
        R.append(dict(tur="tek", name=TEK, odd=i["o"], conf=i["pr"], status="pending", note=dis_notu([i]), items=[i], id=f"d{gun.day}t1"))
    Y = [i for t in TUR for i in [i for i in BOS if i["tur"] == t][:4]]; anahtarla(R, Y)
    return R, Y

def tek_olur(i):
    """Tek başına oynanabilir mi: MBS 1, güven en az %70, oran 1,06 ile kupon oranının üst sınırı arasında."""
    return (i.get("mbs") or 1) == 1 and i["pr"] >= KURAL["pr_min"] and TEK_ORAN <= sayi(i["o"]) <= KURAL["kupon_oran"][1]

def secim_tur(p): return next((t for t, (_, r) in TUR.items() if r.match(p)), None)

GENEL = "Genel Kupon"

G_ORAN, G_TOPLAM = (1.55, 3.2), (8, 15)      # tek seçimin ve kuponun oran aralığı
# Taraf bahsi (MS, çifte şans, takım golü) ve oyuncu seçimi yok (Yusuf, 29.12.2026). Sayılar kendi beklentimizin (ortalaması, en güçlü çeyreğinin sınırı):
# gol 495, korner 325 maçta ölçüldü; en güçlü çeyrek yedi seçenekte de en zayıf çeyrekten 6-15 puan fazla tuttu (SISTEM.md).
G_GUC = {"2,5 Üst": (56, 60), "3,5 Üst": (34, 38), "KG Var": (57, 60), "İY 1,5 Üst": (38, 41), "Korner 9,5 Üst": (57, 62), "Korner 10,5 Üst": (46, 52), "İY Korner 4,5 Üst": (53, 57)}
G_GRUP = ("gol", "kg", "iygol", "korner", "iykorner")

def ank(i): return str(i.get("k") or i.get("code"))
def g_grup(p): return ("iy" if p.startswith("İY") else "") + ("korner" if "Korner" in p else "kg" if p.startswith("KG") else "gol")

def genel_adaylari(e, x, g, dg, kor, V=None):
    """Bir futbol maçının sürpriz kupona uyan seçimleri; model ile piyasa çok ayrılıyorsa girmez."""
    S = [s for s in secenekler(e, x, g, dg, kor, V) if s["p"] in G_GUC and not s["dn"] and s["mbs"] <= 3 and G_ORAN[0] <= s["o"] <= G_ORAN[1] and (s["pl"] is None or abs(s["pm"] - s["pl"]) <= KURAL["fark"])]
    return [dict(code=e["C"], _s0=s, p=s["p"], o=tr(s["o"]), pr=s["pr"], pa=s["pa"], pm=s["pm"], vt=s.get("vt"), xo=s["xo"], xf=s["xf"], dn=False) for s in S]

g_deger = lambda i: min(siralama(i), 1.1 * i["pr"]) * sayi(i["o"]) / 100
def g_guclu(i): return (i.get("pa") or 0) >= G_GUC.get(i["p"], (0, 101))[1]
def g_perf(i):
    """Performans puanı: piyasa ile kendi gol/korner beklentimizin ortası, o seçeneğin olağan yüzdesinin ne kadar üstünde (0 olağan, 1 en iyi çeyrek).
    Yalnızca seçim sırası içindir, güveni değiştirmez. Takım verisi yoksa sona düşer."""
    o, g = G_GUC[i["p"]]; return max(-3, min(2, ((i["pm"] + i["pa"]) / 2 - o) / (g - o))) if i.get("pa") is not None else -3

def genel_kur(ADAY, gun):
    """Sürpriz kupon: ayrı 3 maç, 3 farklı pazar grubu, toplam oran G_TOPLAM içinde. Performans puanı toplamı en yüksek üçlü; en zayıf seçim iki kez sayılır."""
    MAC = {}; sr = lambda i: (-g_perf(i), -g_deger(i))
    for i in ADAY: MAC.setdefault(i["code"], []).append(i)
    MAC = {k: sorted(v, key=sr) for k, v in MAC.items()}; L = []
    for v in MAC.values():      # her maçtan her gruptan en iyi iki seçim
        for g in G_GRUP: L += [i for i in v if g_grup(i["p"]) == g][:2]
    L.sort(key=sr); en = None; L = [i for g in G_GRUP for i in [z for z in L if g_grup(z["p"]) == g][:20]]; L.sort(key=sr)
    for x, y, z in itertools.combinations(L, 3):
        if len({x["code"], y["code"], z["code"]}) < 3 or len({g_grup(q["p"]) for q in (x, y, z)}) < 3: continue
        o = sayi(x["o"]) * sayi(y["o"]) * sayi(z["o"]); P = [g_perf(q) for q in (x, y, z)]; p = (round(sum(P) + min(P), 2), g_deger(x) * g_deger(y) * g_deger(z))
        if G_TOPLAM[0] <= o <= G_TOPLAM[1] and (en is None or p > en[0]): en = (p, [x, y, z])
    if not en: return None, [], MAC
    I = en[1]; var = {i["code"] for i in I}; yed = {}
    for i in L:
        if i["code"] not in var: yed.setdefault(i["code"], i)
    return dict(id=f"d{gun.day}g1", tur="genel", name=GENEL, odd=tr(math.prod(sayi(i["o"]) for i in I)), conf=round(100 * math.prod(i["pr"] / 100 for i in I), 1), status="pending", note="Sürpriz kupon: 3 maç, gol ve korner performansına göre; taraf seçimi yok, güven sınırı yok.", items=I), list(yed.values())[:5], MAC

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

def basket(ev, gun, t, DG={}, GB={}, sec=None):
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
    B = [b for b in B if (b["p"] == sec if sec else int(b["pr"]) >= KURAL["pr_min"])]; B.sort(key=lambda b: (int(b["pr"]) < KURAL["pr_hedef"], b["bk"] is None, -int(b["pr"]), -b["o"]))
    if not B: return []
    s = B[0]; e = s["e"]; pr = int(s["pr"]); i = [dict(m=f"{e['HN']} – {e['AN']}", p=s["p"], dn=s["dn"])]
    why = [f"Seçim: {s['p']}; uzatmalar dahil sonuca göre.", piyasa_satiri(s) + " Maç sonucu, handikap ve sayı alt/üst seçenekleri birlikte tartıldı."]
    if s["bk"]:
        h, a, st, sf, _ = s["bk"]
        why += [f"Sayı beklentisi (son 20 maç): {e['HN']} {tr(h,0)}, {e['AN']} {tr(a,0)}; toplam {tr(h+a,0)} (maçtan maça ±{tr(st,0)}), fark {tr(abs(h-a),0)} {e['HN'] if h > a else e['AN']} lehine (±{tr(sf,0)}).",
                "Son maçlarda bu seçim: " + ", ".join(f"{a} {k}/{n} tutardı" for a, k, n in basket_tutma(e, s["z"], s["tur"], s["c"], s["n"])) + ".",
                f"Geçmiş maç istatistiği: son maçlardaki sayılara göre bu seçim %{tr(s['pa'],1)}."]
    if s["xo"] and not s["dn"]: why.append(f"Dış piyasa: Avrupa bahis şirketlerinin ortalama oranı {s['xo']}, Nesine {tr(s['o'])}.")
    why += [f"Risk: Yatma ihtimali %{100-pr}; sakatlık bilgisini otomatik sistem kontrol etmedi.",
            f"Güven: %{tr(s['pm'],1)} piyasa" + (", geçmiş maçlar ve dış piyasa daha düşük olduğu için aşağı çekildi" if s["pr"] < s["pm"] else "") + f" → %{pr}."]
    return [dict(id=f"d{gun.day}k7", tur="basket", name="Basket Kuponu", sport="basketbol", odd=tr(s["o"]), conf=pr, status="pending", note=" ".join(filter(None, ["Tek maç. Uzatmalar dahil.", dis_notu(i)])),
        items=[dict(id=str(e["C"]), code=e["C"], m=i[0]["m"], l=e["_l"], t=e["T"], p=s["p"], o=tr(s["o"]), xo=s["xo"], dn=s["dn"], pm=round(s["pm"], 1), pa=round(s["pa"], 1) if s["pa"] is not None else None, pr=pr, mbs=s["mbs"], res="pending", score="",
            alt=[f"{b['e']['HN']} – {b['e']['AN']}: {b['p']} {tr(b['o'])} (%{int(b['pr'])})" for b in B[1:4]],
            src=[f"Nesine basket bülteni ({damga(t)})", "iddaa.com takım geçmişi (son 20 maç)" if s["bk"] else "Takım geçmişi: yeterli maç yok", "Sakatlık listesi: kontrol edilmedi"], why=why)])]

# ---------- sabah ----------
LIG_AD = {14: "Belçika", 2: "Portekiz", 10: "Hollanda", 13: "İskoçya", 84: "Danimarka", 17: "Suudi Arabistan", 85: "Arjantin", 9: "Brezilya", 18: "MLS", 26: "İsveç", 11: "Türkiye Süper Lig", 107: "Türkiye 1. Lig", 1: "İngiltere Premier Lig",
          12: "Championship", 3: "İspanya", 4: "İtalya", 5: "Bundesliga", 94: "2. Bundesliga", 6: "Fransa Ligue 1", 89: "Fransa Ligue 2"}
def kapanis_say():
    S = set()
    for f in glob.glob(ARSIV + "/kapanis-*.csv"):
        with open(f, encoding="utf8", newline="") as h: S |= {r["kod"] for r in csv.DictReader(h) if int(r["dk"]) <= 45}
    return len(S)

def eksik_olc(t):
    """Kaynaklar sayfasındaki 'Eksik kalan veriler' için güncel sayılar -> data/auto/eksik.json"""
    L = korner.oku().get("lig", {}); yok = [LIG_AD[l] for l, _ in korner.LIG if (L.get(str(l)) or {"ort": [0]})["ort"][0] < 30]; g = oku(os.path.join(AUTO, "guc.json"), {}); n = len(korner.LIG); GO = oku(os.path.join(AUTO, "gecmis_oran.json"), {}); gs = sum(GO.get("mac", {}).values())
    F = [m for m in oku(os.path.join(AUTO, "dosya.json"), {}).get("mac", {}).values() if m.get("sp") != 2 and m.get("bas", "") >= t.isoformat()[:10]]; S = {r["kod"] for r in arsiv_oku()}; o = 0
    for f in glob.glob(ARSIV + "/oran-*.csv"):
        with open(f, encoding="utf8", newline="") as h: o += sum(r["kod"] in S for r in csv.DictReader(h))
    NB = oku(os.path.join(AUTO, "nba.json"), {})
    if "ok" in NB: kaynak("nba", ok=NB["ok"], durum="" if NB["ok"] else "liste alınamadı", adet=len(NB.get("takim", {})))
    yaz(os.path.join(AUTO, "eksik.json"), dict(kapanis=f"Son oranı maça en çok 45 dakika kala görülen maç: {tr(kapanis_say(), 0)}.", zaman=t.isoformat(timespec="minutes"), korner=f"{n} ligin {n - len(yok)} tanesi hazır." + (f" Beklenen: {', '.join(yok)}." if yok else ""),
        guc=f"{n} ligin {len(g['lig'])} tanesi hazır, son hesap {g['gun']}." if g else "Henüz ilk veri gelmedi.", oran=f"Dış oranı ve sonucu karşılaştırılan geçmiş maç: {tr(gs, 0)}." if gs else "Geçmiş maçların toplanması henüz başlamadı.", nesine=f"Sonucu belli {o} maçın Nesine oranı birikti, hedef 1.000.",
        kadro=f"Bugünün {len(F)} futbol maçının {sum(bool(m.get('bsd')) for m in F)} tanesinde kadro bilgisi var." if F else "Bugün için kadro bekleyen maç yok.", tamam=[k for k, v in (("korner", not yok), ("guc", bool(g) and len(g["lig"]) >= n - 2), ("oran", bool(GO.get("bitti")) and gs >= 1000), ("nesine", o >= 1000)) if v]))

def taslak_sabit(eski, t, verildi):
    """Taslak günde bir kez Analizci'ye verilir; sonra gün içinde yeni kupon üretilmez. 06.00'da ajanlar başlar: hazır taslak o saatten sonra, bugün pas olsa da, değişmez."""
    return eski.get("coupons") is not None and (verildi or t.hour >= 6)

def sabah():
    t = simdi(); gun = t.date(); son = dt.datetime.combine(gun + dt.timedelta(days=1), dt.time(7), TSI)
    ev = bulten()
    if ev is None: sys.exit("Nesine bülteni alınamadı; taslak değiştirilmedi.")
    ev = [e for e in ev if t < e["_t"] < son]; L = lab(); its = {t: [] for t in TUR}; elenen = {"pr düşük": 0, "MBS": 0}
    fut = [e for e in ev if e["GT"] == 1]; arsiv_kuyruk(fut)
    yakin = sorted({e["_l"] for e in ev if e["GT"] in LIG and re.search(YAKIN, e["_l"]) and not lig_uygun(e)})
    if yakin: print("listeye uymayan lig adları:", "; ".join(yakin))
    ev = [e for e in ev if lig_uygun(e)]; tum = len(fut); fut = [e for e in ev if e["GT"] == 1]
    GA = []; GE = {}; YY = {(i.get("code"), i["p"]) for c in oku(os.path.join(VERI, f"{gun}.json"), {}).get("coupons", []) if c["name"] != GENEL for i in c["items"]}      # bugün yayındaki maçlar
    M = []; X = {e["C"]: lab_bul(e, L) for e in fut}
    import hata; KUR, SUP = hata.durum(gun); dersli = 0; DERS = hata.dersler(); ek_ders = 0
    ilk = sorted(((min(s["mbs"] for s in S) > KURAL["mac"], -S[0]["pr"], e["C"], e) for e in fut if (S := secenekler(e, X[e["C"]])) and S[0]["pr"] >= 60), key=lambda q: q[:3])
    GM = gecmis_al([q[3] for q in ilk], gun)
    try: sezon.guncelle(ARSIV, ALAN, gun, GM, {e[k] for e in fut for k in ("HN", "AN")}, cek, kaynak, oku, yaz)
    except (ValueError, KeyError, TypeError, IndexError) as h: print("sezon:", type(h).__name__, h); kaynak("sportmonks", ok=False, durum="veri biçimi değişmiş", adet=0)
    global KRN
    try: KRN = korner.guncelle()
    except ValueError as h: print("korner:", h)
    import guc; GU = guc.guncelle(gun); A = arsiv_oku(); DG = dis.topla(ev, gun, cek, kaynak, oku, yaz, os.path.join(AUTO, "dis.json"))
    for e in fut:
        x = X[e["C"]]; G = GM.get(str(e["C"])); B = birlestir(A, e, G)
        if "gol" in B and (q := guc.beklenti(GU, e["HN"], e["AN"], e["_l"], gun)): B["gol"]["guc"] = [round(v, 2) for v in q]
        z = x or arsiv_gorus(B); pb = None if x else piyasa_beklenti(e)      # canlı maç ajanı maç öncesi gol beklentisini buradan alır: model, yoksa piyasa, o da yoksa geçmiş
        M.append(dict(c=e["C"], dis=sorted(DG.get(str(e["C"]), {})), bek=pb or ([round(z["lambda_home"], 2), round(z["lambda_away"], 2)] if z else None), t=e["T"], m=f"{e['HN']} – {e['AN']}", l=e["_l"], **{k: {q: v[q] for q in ("ev", "dep", "toplam", "ust", "n")} for k, v in B.items()}))
        if e["_t"] > t + dt.timedelta(minutes=75): GA += genel_adaylari(e, x, arsiv_gorus(B), DG.get(str(e["C"])), B.get("korner"), (G, A)); GE[e["C"]] = (e, x, t, A, B, G, eksik_bul(DG.get(str(e["C"]), {})))
        S = secenekler(e, x, arsiv_gorus(B), DG.get(str(e["C"])), B.get("korner"), (G, A))
        S = [s for s in ust_guclu(S) if s["pr"] >= KURAL["pr_min"] and any(r.match(s["p"]) for _, r in TUR.values())]
        if not S: elenen["pr düşük"] += 1; continue
        S = [s for s in S if s["mbs"] <= KURAL["mac"]]
        if not S: elenen["MBS"] += 1; continue
        for t_, (_, r) in TUR.items():      # her tür kendi adayını çıkarır
            St = sorted((s for s in S if r.match(s["p"])), key=sira)
            if not St: continue
            f = futbol_item(e, x, St, t, A, B, G, eksik_bul(DG.get(str(e["C"]), {}))); q = set(hata.isaretler(f))
            if q & KUR: dersli += 1; continue      # hata analistinin kuralı: daha önce kaybettiren durum
            f["_hata"] = sorted(q & SUP); f["_uyari"] = (f.get("_uyari") or []) + [f"hata analisti: {hata.ISARET[k]}" for k in f["_hata"]]
            if (ad := hata.cesit(t_, f["p"])) in DERS:      # daha önce yanlış okunan nokta: sağlam olmayan aday geriye düşer, güven değişmez
                if (ok := hata.ders_gecer(ad, f)): ek_ders += 1
                else: f["_hata"].append("ders"); f["_uyari"].append(f"hata analisti: ek kontrolü geçmedi ({DERS[ad]})")
                f["why"].insert(-1, f"Hata kontrolü: {DERS[ad]}; bu maç {'geçti' if ok else 'geçmedi'}.")
            its[t_].append(f)
    DN = sezon.dene(oku(os.path.join(VERI, "kaynak_listesi.json"), []), gun, cek_ham, t.isoformat(timespec="minutes")); yaz(os.path.join(AUTO, "deneme.json"), DN)
    C, yedek = kupon_kur(its, gun); DUN = {str(i.get("code")) for c in oku(os.path.join(VERI, f"{dt.date.fromisoformat(str(gun)) - dt.timedelta(days=1)}.json"), {}).get("coupons", []) for i in c["items"]}; bv = [e for e in ev if e["GT"] == 2 and str(e["C"]) not in DUN]      # gece maçı dünkü kuponda olabilir
    GB = basket_gecmis(bv, gun); bk = basket(bv, gun, t, DG, GB)
    var = YY | {(i["code"], i["p"]) for c in C + bk for i in c["items"]}      # aynı maç başka kuponda olabilir, aynı seçim olamaz
    ge, gy, MAC = genel_kur([i for i in GA if (i["code"], i["p"]) not in var], gun)
    def dolu(i):
        S = [i["_s0"]] + [z["_s0"] for z in MAC[i["code"]] if z["p"] != i["p"]]
        f = futbol_item(GE[i["code"]][0], GE[i["code"]][1], S, *GE[i["code"]][2:]); f.update(id=f"g{i['code']}", k=f"g{i['code']}", _s=S, alt=[f"{q['p']} {tr(q['o'])} (%{q['pr']})" for q in S[1:]], _uyari=[])
        if i["pa"] is not None: f["why"].insert(2, f"Performans: {'güçlü' if g_guclu(i) else 'ortalamanın üstünde' if i['pa'] >= G_GUC[i['p']][0] else 'ortalamanın altında'} (kendi beklentimiz %{tr(i['pa'], 0)}, piyasa %{tr(i['pm'], 0)}; bu seçenekte olağan %{G_GUC[i['p']][0]}, güçlü sınırı %{G_GUC[i['p']][1]}).")
        return f
    if ge: ge["items"] = [dolu(i) for i in ge["items"]]; bk = bk + [ge]; yedek += [dolu(i) | {"tur": "genel"} for i in gy]
    en = max((c["conf"] for c in C), default=0); eks = [ad for t_, (ad, _) in TUR.items() if sum(c["tur"] == t_ for c in C) < KURAL["tur_kupon"]]
    note = (f"En güvenilir kupon %{tr(en,1)}; art arda 5 basamak ≈ %{tr(100*(en/100)**5,1)}." if C else "Seçili liglerde kurallara uyan futbol kuponu yok; bugün pas." if fut else "Seçili liglerde bugün futbol maçı yok; bugün pas.") + \
           (f" Şu türlerde 2 kupon çıkmadı, uyan maç az: {', '.join(eks)}." if C and eks else "") + \
           (f" Hata kuralı yüzünden {dersli} aday elendi." if dersli else "") + (f" Ek hata kontrolü: {', '.join(DERS)}; {ek_ders} aday geçti." if DERS else "")
    yay = {f"{i['code']}|{i['p']}": dis.yazilan_oran(DG.get(str(i["code"]), {}).get("Avrupa piyasası"), i["p"]) for c in oku(os.path.join(VERI, f"{gun}.json"), {}).get("coupons", []) for i in c["items"] if i.get("code")}
    puan = {ank(c["items"][0]): puanla(c) for c in oku(os.path.join(VERI, f"{gun}.json"), {}).get("coupons", []) if not c.get("puan")}
    ESKI = oku(os.path.join(AUTO, f"{gun}.json"), {}); donuk = taslak_sabit(ESKI, t, str(gun) in oku(os.path.join(AUTO, "taslak.json"), {}) or bool(oku(os.path.join(VERI, f"{gun}.json"), {}).get("coupons")))
    if ESKI: M += [m for m in ESKI.get("maclar", []) if m["c"] not in {q["c"] for q in M}]      # başlamış maçlar istatistikten düşmesin
    d = dict(date=str(gun), puan=puan, disOran={k: [tr(v) if v else None for v in z] for k, z in yay.items() if any(z)}, oddsAt=damga(t) + " (Nesine)", note=note, coupons=C, basket=bk, yedek=yedek, maclar=sorted(M, key=lambda m: m["t"]),
             tarama=dict(futbol=len(fut), bulten=tum, basket=sum(e["GT"] == 2 for e in ev), gecmis=sum(bool(GM.get(str(e["C"]))) for e in fut), model=sum(bool(v) for v in X.values()), dis={ad: sum(ad in v for v in DG.values()) for ad, _ in dis.KAYNAK.values()}, aday=len({i["code"] for L in its.values() for i in L}), elenen=elenen))
    try:      # dış oranı boş kalan seçimler: kupon yayındaysa yayındakiler, değilse taslak
        import bosluk; YC = oku(os.path.join(VERI, f"{gun}.json"), {}).get("coupons", []); BY = os.path.join(AUTO, "bosluk.json"); BD = oku(BY, {}); BD = BD if BD.get("gun") == str(gun) else {"gun": str(gun), "oran": {}}
        TC = [i for c in (ESKI if donuk else d).get("coupons", []) + (ESKI if donuk else d).get("basket", []) for i in c["items"]]; HI = [i for c in YC for i in c["items"]] or TC
        bosluk.doldur([i for i in HI if i.get("code") and not i.get("xo") and not (d["disOran"].get(f"{i['code']}|{i['p']}") or [None])[0]], BD["oran"], ev, t, cek); yaz(BY, BD)
        for k, r in BD["oran"].items():
            if r.get("x"):
                for i in TC:
                    if f"{i.get('code')}|{i['p']}" == k and not i.get("xo"): i["xo"] = tr(r["x"])
                if YC and not (d["disOran"].get(k) or [None])[0]: d["disOran"][k] = [tr(r["x"]), (d["disOran"].get(k) or [None, None])[1]]
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as h: print("boş dış oran:", type(h).__name__, h)
    if donuk: d.update({k: ESKI[k] for k in ("oddsAt", "note", "coupons", "basket", "yedek", "tarama") if k in ESKI}); print("Bugünün taslağı Analizci'ye verildi: yeni kupon üretilmedi, yalnızca veriler yenilendi.")
    yaz(os.path.join(AUTO, f"{gun}.json"), d); oran_izle(ev, gun); karne()
    eksik_olc(t)
    with open(os.path.join(AUTO, "ozet.md"), "w", encoding="utf8") as f: f.write(ozet(d))
    print(ozet(d))

# ---------- risk ve karne ----------
def basabas(o): return tr(100 / sayi(o), 1)

def risk(o, conf):
    """Çeyrek Kelly, kasanın en çok %1'i. Tutar yok, yalnızca yüzde. Ajan bu tavanı düşürebilir, yükseltemez."""
    o, q = sayi(o), float(conf) / 100; f = (q * o - 1) / (o - 1) / 4
    if f >= .001: return f"risk: en çok kasanın %{tr(min(100 * f, 1), 1)}'i"
    return f"risk: pas (başa baş için güven %{tr(100 / o, 1)} gerekir)"

# ---------- kupon puanı: her çalışan 10 üzerinden puan verir, sitede ortalaması görünür ----------
KADRO = ("sef", "arastirmaci", "analizci", "risk", "veri", "skor")

def kural_puani(c, K):
    """Ajan puan yazmadıysa hesapla verilen puanlar: {çalışan: [puan, neden, "hesap"]}. Veri toplayıcı ve skor görevlisi hep hesapla puanlar."""
    P = {}; I = c["items"]; ge = c["name"] == GENEL; o = sayi(c["odd"]); q = float(c["conf"]) / 100; sk = lambda x: round(max(1, min(10, x)), 1)
    P["risk"] = [sk(7 + (q * o - 1) * 16), f"Bu güvenle 100 birim oynansa ortalama {tr(100 * q * o, 0)} birim döner."]
    if ge: v = sum(map(g_deger, I)) / len(I); P["risk"] = [sk(6 + (v - .9) * 16), f"Sürpriz kupon: seçim başına güven x oran ortalaması {tr(v)}, 1 başa baştır."]
    g = min(i["pr"] for i in I); P["analizci"] = [sk(6.5 + (g - 75) * .3), f"En zayıf seçimin güveni %{g}."]
    if ge: P["analizci"] = [sk(5.5 + (v - .9) * 25), f"Seçimlerin güveni {', '.join('%' + str(i['pr']) for i in I)}; yüksek oran için normal."]
    R = [sayi(i["o"]) / sayi(i.get("xo") or i.get("xf")) for i in I if (i.get("xo") or i.get("xf")) and not i.get("dn")]
    P["veri"] = [sk(6.5 + (sum(R) / len(R) - 1) * 40 - 1.5 * sum(not i.get("dn") and not (i.get("xo") or i.get("xf")) for i in I)), f"{len(I)} seçimin {len(R)} tanesinde dış oranla karşılaştırdım, Nesine ortalama %{tr(abs(100 * (sum(R) / len(R) - 1)), 0)} {'fazla' if sum(R) >= len(R) else 'az'} veriyor."] if R else [6.5, "Oran zaten dış piyasadan, Nesine bu seçime oran vermiyor."] if all(i.get("dn") for i in I) else [4, "Karşılaştıracak dış oran yok."]
    b = "Basket" in c["name"]; T = [("secim", "Basket") if b or i.get("sport") == "basketbol" else ("tur", "Oyuncu" if ":" in i["p"] else "Korner" if "Korner" in i["p"] else "Maç sonucu" if i["p"].startswith("MS ") else "Çifte şans" if "ÇŞ" in i["p"] else "Üst" if "Üst" in i["p"] else "Alt" if "Alt" in i["p"] else "Diğer") for i in I]
    k = [K.get(x, {}).get(y) for x, y in dict.fromkeys(T)]; k = [x for x in k if x]; n, t, bk = (sum(x[a] for x in k) for a in ("n", "tutan", "beklenen"))
    P["skor"] = [sk(6 + (t / bk - 1) * 20), f"Bu tür seçimlerimiz {t}/{n} tuttu, beklediğimiz {tr(bk, 1)}."] if n >= 10 and bk else [5, f"Karnede bu türden {n} seçim var, yorum için az."]
    return {a: v + ["hesap"] for a, v in P.items()}

def puanla(c, Y={}, K=None):
    """Kuponun puan tablosu; Y["puan"][kupondaki bir maç kodu] ajanların verdiği puanlardır ve hesabın yerine geçer."""
    P = kural_puani(c, oku(os.path.join(AUTO, "karne.json"), {}) if K is None else K)
    for i in c["items"]:
        for a, v in (Y.get("puan", {}).get(ank(i)) or {}).items():
            if a not in ("sef", "arastirmaci", "analizci", "risk"): continue
            try: P[a] = [round(max(1, min(10, float(v[0]))), 1), str(v[1])[:240], "ajan"]
            except (TypeError, ValueError, IndexError, KeyError): print("PUAN OKUNAMADI:", c["name"], a, v)
    return {a: P[a] for a in KADRO if a in P}

def puan_ort_ham(P): return sum(v[0] for v in P.values()) / len(P) if P else 0

def puan_ort(P): return round(sum(v[0] for v in P.values()) / len(P), 1) if P else 0

def merdiven_satiri(L, C=()):
    """Merdivenin durumu ve bugünkü kuponlarla ulaşma ihtimali; tutar yok, başlangıç = 1 birim."""
    b = max([r["n"] for r in L["rungs"] if r["status"] == "won"], default=0) if not L["rungs"] or L["rungs"][-1]["status"] != "lost" else 0
    s = [f"Merdiven: {b + 1}. basamaktayız (hedef {L['steps']} basamak). Kural: bir kupon oynanır, tutarsa kazancın tamamı sonraki basamağa geçer, yatarsa baştan başlanır."]
    for c in sorted(C, key=lambda c: -c["conf"])[:7]:
        q, o = c["conf"] / 100, sayi(c["odd"]); s.append(f"  {c['name']}: tutarsa 1 birim {tr(o)} olur; art arda 3 basamak %{tr(100 * q ** 3, 0)}, {L['steps']} basamak %{tr(100 * q ** L['steps'], 1)}")
    return "\n".join(s)

def oran_izle(ev, gun):
    """Kupondaki futbol seçimlerinin oranını izler: ilk görülen ve maçtan önce son görülen. Kapanışta oran düştüyse piyasa seçimi haklı bulmuş demektir."""
    y = os.path.join(AUTO, "oran.json"); O = oku(y, {}); t = simdi(); E = {str(e["C"]): e for e in ev if e["GT"] == 1 and e["_t"] > t}
    for g in {str(gun), str(t.date() - dt.timedelta(days=1))}:
        for d in (oku(os.path.join(VERI, g + ".json"), {}), oku(os.path.join(AUTO, g + ".json"), {})):
            for i in [i for c in d.get("coupons", []) for i in c["items"] if str(i.get("code")) in E]:
                o = next((s["o"] for s in secenekler(E[str(i["code"])], None, kor=KOR_ORAN) if s["p"] == i["p"]), None)
                if o: O.setdefault(g, {}).setdefault(f"{i['code']}|{i['p']}", {"ilk": o}).update(son=o, zaman=t.isoformat(timespec="minutes"))
    yaz(y, {g: O[g] for g in sorted(O)[-90:]})

KARNE_BAS = "2026-12-25"      # Yusuf (26.12.2026): karne ajanların işe başladığı günden sayılır; eski kuponlar data/ içinde durur

def karne():
    """Yayınlanan bütün kuponların karnesi: tür, lig ve oran aralığına göre tutan / beklenen / 1 birimlik düz oyunda dönüş."""
    K = {}; S = oku(os.path.join(AUTO, "sonuc.json"), {}); import hata; OR = hata.kaynak_oran(); BR = []; KP = []; MP = []; AG = []; ORT = oku(os.path.join(VERI, "ortak.json"), {})
    def ekle(grup, ad, tuttu, pr, o):
        k = K.setdefault(grup, {}).setdefault(ad, dict(n=0, tutan=0, beklenen=0, donus=0)); k["n"] += 1; k["tutan"] += tuttu; k["beklenen"] += pr / 100; k["donus"] += sayi(o) * tuttu
    for f in sorted(glob.glob(VERI + "/20*.json")):
        d = oku(f, {})
        if d.get("date", "") < KARNE_BAS: continue
        uygula(d.get("coupons", []), S.get(d.get("date"), {}))
        AG.append((d["date"], d.get("coupons", []), next((c for c in d.get("coupons", []) if c["id"] == (ORT.get(d["date"]) or {}).get("kupon")), None)))
        for c in d.get("coupons", []):
            b = "Basket" in c["name"]; kt = "Genel" if c["name"] == GENEL else "Basket" if b else TEK if c["name"] == TEK else "Futbol"
            if c["status"] in ("won", "lost"):
                ekle("kupon", kt, c["status"] == "won", float(c["conf"]), c["odd"])
                if d["date"] >= str(simdi().date() - dt.timedelta(days=7)): ekle("kupon_7gun", kt, c["status"] == "won", float(c["conf"]), c["odd"])
            for i in c["items"]:
                if i["res"] not in ("won", "lost") or not i.get("pr"): continue
                w = i["res"] == "won"; p = i["p"]; o = sayi(i["o"])
                if b or i.get("sport") == "basketbol": ekle("secim", "Basket", w, i["pr"], i["o"]); continue
                BR.append((i["pr"] / 100, w))
                if i.get("pm") and i.get("pl"): MP.append((sayi(i["pm"]) / 100, sayi(i["pl"]) / 100, w))
                if (z := hata.kapanis(d["date"], i, *OR)): KP.append(o / z - 1)
                ekle("secim", "Futbol", w, i["pr"], i["o"]); ekle("lig", i["l"].strip(), w, i["pr"], i["o"])
                ekle("tur", "Oyuncu" if ":" in p else "Korner" if "Korner" in p else "Maç sonucu" if p.startswith("MS ") else "Çifte şans" if "ÇŞ" in p else "Üst" if "Üst" in p else "Alt" if "Alt" in p else "Diğer", w, i["pr"], i["o"])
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
    K["pay"] = pay_olc(arsiv_oku()); K["ajan"], K["oneri"] = ajan_karne(AG); K["ikili"] = ikili_karne(AG); K["taslak"] = taslak_karne(oku(os.path.join(AUTO, "taslak.json"), {}), {g: C for g, C, _ in AG}, S)
    yaz(os.path.join(AUTO, "karne.json"), K); hata.guncelle()

def wilson(k, n, z=1.96):
    """Tutma oranının %95 aralığı (yüzde)."""
    p = k / n; o = (p + z * z / 2 / n) / (1 + z * z / n); y = z * (p * (1 - p) / n + z * z / 4 / n / n) ** .5 / (1 + z * z / n)
    return [round(100 * (o - y), 1), round(100 * (o + y), 1)]

def yaris_yorum(y): return "fark henüz şanstan ayırt edilemiyor" if abs(y["fark"]) <= y["pay"] else "piyasa daha isabetli" if y["fark"] > 0 else "model daha isabetli"

KDR_AD = dict(sef="Koordinatör", arastirmaci="Araştırmacı", analizci="Analizci", risk="Risk uzmanı", danisman="Danışman", veri="Veri toplayıcı", skor="Veri girişi uzmanı")

def oynanir(c): return c["name"] != GENEL

def dan_puan(gun): return oku(os.path.join(AUTO, "danisman.json"), {}).get(gun, {})

def tam_puan(c, gun):
    """Kuponun puanları, varsa Danışman'ınkiyle birlikte. Sitedeki ortalama da böyle hesaplanır."""
    d = dan_puan(gun).get(ank(c["items"][0])); return (c.get("puan") or {}) | ({"danisman": [d[0], d[2], "danisman"]} if d else {})

TASLAK_N = 20      # ajanların taslaktan çıkardığı bu kadar seçim sonuçlanmadan hüküm verilmez

def taslak_sade(D):
    """Yayından hemen önceki taslak: Veri toplayıcının ajanlar dokunmadan önceki işi."""
    return dict(oddsAt=D["oddsAt"], coupons=[{k: c.get(k) for k in ("name", "tur", "odd", "conf")} | {"status": "pending", "items": [{k: i.get(k) for k in ("code", "m", "l", "t", "p", "o", "pr")} | {"res": "pending", "score": ""} for i in c["items"]]} for c in D["coupons"] + D["basket"]])

def taslak_karne(H, YAY, S):
    """Taslak mı daha iyi, ajanlardan geçmiş hâli mi? H: taslak.json, YAY: {gün: yayındaki kuponlar}. Genel Kupon girmez.
    ortak: iki yanda da olan seçim; cikan: ajanların taslaktan çıkardığı; giren: ajanların koyduğu."""
    bos = lambda: dict(n=0, tutan=0, beklenen=0, bekleyen=0); T = {k: bos() for k in ("ortak", "cikan", "giren")}; KU = {k: bos() for k in ("taslak", "yayin")}; GN = []
    def ekle(k, res, pr):
        if res in ("won", "lost"): k["n"] += 1; k["tutan"] += res == "won"; k["beklenen"] += pr / 100
        elif res == "pending": k["bekleyen"] += 1
    for g in sorted(H):
        L = {"taslak": json.loads(json.dumps(H[g]["coupons"])), "yayin": YAY.get(g, [])}; P = {}; gr = {"gun": g}
        for ad, C in L.items():
            uygula(C, S.get(g, {})); C = [c for c in C if c["name"] != GENEL]; gr[ad] = bos()
            for c in C: ekle(KU[ad], c["status"], float(c["conf"])); ekle(gr[ad], c["status"], float(c["conf"]))
            P[ad] = {(str(i.get("code")), i["p"]): i for c in C for i in c["items"]}
        a, b = P["taslak"], P["yayin"]
        for ad, X in (("ortak", [a[k] for k in a if k in b]), ("cikan", [a[k] for k in a if k not in b]), ("giren", [b[k] for k in b if k not in a])):
            for i in X: ekle(T[ad], i["res"], i.get("pr") or 0)
        GN.append(gr)
    for k in [*T.values(), *KU.values(), *(x[y] for x in GN for y in KU)]: k["beklenen"] = round(k["beklenen"], 1)
    c = T["cikan"]; return dict(secim=T, kupon=KU, gun=GN[-14:], esik=TASLAK_N, onde=c["n"] >= TASLAK_N and c["tutan"] >= c["beklenen"])

def ikili_karne(G):
    """Danışman ve risk uzmanının ortak seçimleri nasıl gitti? G: ajan_karne ile aynı günler."""
    O = dict(n=0, tutan=0, beklenen=0, donus=0); H = oku(os.path.join(VERI, "ortak.json"), {})
    for gun, C, _ in G:
        c = next((c for c in C if c["id"] == (H.get(gun, {}).get("ikili") or {}).get("kupon")), None)
        if c and c["status"] in ("won", "lost"): w = c["status"] == "won"; O["n"] += 1; O["tutan"] += w; O["beklenen"] += float(c["conf"]) / 100; O["donus"] += sayi(c["odd"]) * w
    return O | {"beklenen": round(O["beklenen"], 1), "donus": round(O["donus"], 2)}

def ajan_karne(G):
    """Kim iyi ayırt ediyor? G: [(gün, sonuçlanan kuponlar, ortak karar kuponu)]. Genel Kupon girmez, baştan düşük ihtimallidir.
    cift: aynı günün tutan ve yatan kuponu yan yana; dogru: tutana daha yüksek puan verilmiş (eşitse yarım). Yazı tura %50 yapar."""
    A = {}; O = dict(n=0, tutan=0, beklenen=0, donus=0)
    for gun, C, ort in G:
        P = [(c, tam_puan(c, gun)) for c in C if c["name"] != GENEL]
        for a in KDR_AD:
            V = [(p[a][0], c) for c, p in P if a in p and (p[a][2] != "hesap" or a in ("veri", "skor"))]
            B = [(v, c["status"] == "won") for v, c in V if c["status"] in ("won", "lost")]
            if not B: continue
            k = A.setdefault(a, dict(n=0, tutan=[], yatan=[], cift=0, dogru=0, ilk_n=0, ilk_tutan=0)); k["n"] += len(B)
            for v, w in B: k["tutan" if w else "yatan"].append(v)
            for v, w in B:
                for v2, w2 in B:
                    if w and not w2: k["cift"] += 1; k["dogru"] += 1 if v > v2 else .5 if v == v2 else 0
            U = [x for x in V if oynanir(x[1])]; e = max((v for v, _ in U), default=None); E = [c for v, c in U if v == e]      # en yüksek puanı verdiği kupon; birden çoksa ilk tercih sayılmaz
            if len(E) == 1 and E[0]["status"] in ("won", "lost"): k["ilk_n"] += 1; k["ilk_tutan"] += E[0]["status"] == "won"
        if ort and ort["status"] in ("won", "lost"): O["n"] += 1; O["tutan"] += ort["status"] == "won"; O["beklenen"] += float(ort["conf"]) / 100; O["donus"] += sayi(ort["odd"]) * (ort["status"] == "won")
    m = lambda L: round(sum(L) / len(L), 1) if L else None
    for k in A.values(): k["tutan"], k["yatan"] = m(k["tutan"]), m(k["yatan"])
    O["beklenen"] = round(O["beklenen"], 1); O["donus"] = round(O["donus"], 2)
    return A, O

def dan_istek(yol, sor=False):
    u = oku(os.path.join(KOK, "ayar.json"), {}).get("danisman")
    if not u: return {}
    try:
        with urllib.request.urlopen(urllib.request.Request(u.rstrip("/") + yol, method="POST" if sor else "GET", headers={"Origin": "https://yusufbas34.github.io", "User-Agent": "kupon"}), timeout=20) as f: return json.load(f)
    except (OSError, ValueError) as h: return {"durum": "hata", "neden": str(h)[:80]}

def dan_al(gunler):
    """Danışman'ın verdiği kupon puanlarını deftere alır; yalnızca okur, yapay zekâ çalıştırmaz."""
    y = os.path.join(AUTO, "danisman.json"); H = oku(y, {})
    for g in gunler:
        for c in oku(os.path.join(VERI, g + ".json"), {}).get("coupons", []):
            k = ank(c["items"][0])
            if k in H.get(g, {}): continue
            d = dan_istek("/kupon/" + k); s = d.get("sonuc") or {}
            if d.get("durum") == "tamam" and s.get("puan"): H.setdefault(g, {})[k] = [s["puan"], s.get("karar"), (s.get("cevap") or [""])[0][:300], [x[:500] for x in (s.get("cevap") or [])[1:]]]
    yaz(y, H); return H

def danis(gun):
    """Yayındaki bütün bekleyen kuponları Danışman'a sorar (günde 16 hak; puanı yüksek olan önce, Genel Kupon en son), cevapları bekler ve yazar. Ortak karara en yüksek puanlı 3 oynanabilir kupon aday olur. Kuponlar sitede yayında olmalı."""
    C = [c for c in oku(os.path.join(VERI, gun + ".json"), {}).get("coupons", []) if c["status"] == "pending"]; dan_al([gun])
    C.sort(key=lambda c: (not oynanir(c), -puan_ort_ham(c.get("puan") or {}))); bek = [c for c in C if ank(c["items"][0]) not in dan_puan(gun)]; C = [c for c in C if oynanir(c)][:3]
    for c in bek[:]:
        d = dan_istek("/kupon/" + ank(c["items"][0]), True)
        if d.get("durum") == "hata": print(f"DANIŞMAN CEVAP VERMEDİ: {c['name']}: {d.get('neden')}"); bek.remove(c)
    for _ in range(40):
        if not bek: break
        time.sleep(6); dan_al([gun]); bek = [c for c in bek if ank(c["items"][0]) not in dan_puan(gun) and dan_istek("/kupon/" + ank(c["items"][0])).get("durum") == "calisiyor"]
    print("Ortak karar adayları (ajanlara ver, son oylarını iste):")
    for c in sorted(C, key=lambda c: -puan_ort_ham(tam_puan(c, gun))):
        P = tam_puan(c, gun); d = dan_puan(gun).get(ank(c["items"][0])); print(f"{ank(c['items'][0])} {c['name']}: " + " + ".join(f"{i['m']} {i['p']} ({i['o']}, güven {i['pr']})" for i in c["items"]) + f". Oran {c['odd']}, tutma %{tr(c['conf'], 1)}. Puanlar: " + "; ".join(f"{KDR_AD[a]} {tr(v[0], 1)}" for a, v in P.items()) + f"; ortalama {tr(puan_ort_ham(P), 1)}." + (f" Danışman: {d[2]} {' '.join(d[3])}" if d else ""))

def ikili(gun, C=None):
    """Danışman ile risk uzmanının birlikte seçtiği kupon (Yusuf, 30.12.2026): ikisinin de puanladığı kuponlarda ortalaması en yüksek olan; eşitse düşük puanı yüksek olan, sonra güven.
    Genel Kupon girmez. Hesapla yazılmış risk puanı sayılmaz. İkisi ortak kupon puanlamadıysa None."""
    C = [c for c in (C if C is not None else oku(os.path.join(VERI, gun + ".json"), {}).get("coupons", [])) if oynanir(c)]; D = dan_puan(gun)
    P = [(c, r, d) for c in C if (r := (c.get("puan") or {}).get("risk")) and r[2] == "ajan" and (d := D.get(ank(c["items"][0])))]
    if not P: return None
    c, r, d = max(P, key=lambda x: (x[1][0] + x[2][0], min(x[1][0], x[2][0]), x[0]["conf"]))
    return dict(kupon=c["id"], ad=c["name"], puan=round((r[0] + d[0]) / 2, 2), risk=[r[0], r[1]], danisman=[d[0], d[1], d[2]], bakilan=len(P), toplam=len(C))

def ortak(oylar, gun):
    """Son oylardan tek ortak kupon. oylar: {"<ajan>": ["<kuponun ilk maç kodu>", "+|0", "neden"]}. Danışman'ın oyu en yüksek puanı verdiği kupondur; "pas" dediyse oy sayılmaz ("p"), yalnızca puanı eşitliği bozar."""
    C = {ank(c["items"][0]): c for c in oku(os.path.join(VERI, gun + ".json"), {}).get("coupons", []) if oynanir(c)}; V = {}
    for a in ("sef", "arastirmaci", "analizci", "risk"):
        v = oylar.get(a)
        if not v or str(v[0]) not in C: print(f"OY EKSİK YA DA OYNANAMAZ KUPONA: {a}"); continue
        V[a] = [str(v[0]), "+" if v[1] == "+" else "0", str(v[2])[:300]]
    if len(V) < 3: print("Ortak karar yazılmadı: en az 3 oy gerekir."); return None
    if (D := {k: v for k, v in dan_puan(gun).items() if k in C}):
        k = max(D, key=lambda k: (D[k][0], C[k]["conf"])); V["danisman"] = [k, "p" if D[k][1] == "pas" else "+", D[k][2]]
    say = collections.Counter(v[0] for v in V.values() if v[1] != "p"); k = max(say, key=lambda k: (say[k], puan_ort_ham(tam_puan(C[k], gun)), C[k]["conf"]))
    y = os.path.join(VERI, "ortak.json"); H = oku(y, {}); H[gun] = dict(kupon=C[k]["id"], ad=C[k]["name"], zaman=simdi().isoformat(timespec="minutes"), oy={a: ["p" if v[1] == "p" else "+" if v[0] == k and v[1] == "+" else "0" if v[0] == k else "-", v[2], C[v[0]]["name"]] for a, v in V.items()})
    if (q := ikili(gun)): H[gun]["ikili"] = q
    yaz(y, H); print(f"Ortak karar: {C[k]['name']} ({say[k]}/{sum(say.values())} oy)")
    print(f"Danışman ve risk uzmanının ortak seçimi: {q['ad']} (risk {tr(q['risk'][0], 1)}, Danışman {tr(q['danisman'][0], 1)}, kararı {q['danisman'][1]}; {q['toplam']} kupondan {q['bakilan']} tanesine ikisi de baktı)" if q else "Danışman ve risk uzmanı ortak seçim yapamadı: ikisinin de puanladığı kupon yok.")
    return H[gun]

def karne_satiri():
    K = oku(os.path.join(AUTO, "karne.json"), {})
    y = lambda g, a: (lambda k: f"{a} {k['tutan']}/{k['n']} (beklenen {tr(k['beklenen'],1)}, 1 birimlik oyunda {tr(k['n'],0)} → {tr(k['donus'],1)})")(K[g][a])
    m = K.get("olcum"); ol = [f"Ölçüm: Brier {tr(m['brier'],3)} (hep ortalama yazsak {tr(m['temel'],3)}; düşük iyi)" + (f" · kapanışta oranı düşen {m['dusen']}/{m['kapanis_n']}, ortalama fark %{tr(m['kapanis_ort'],1)}" if m["kapanis_n"] else "")] if m else []
    if m and m.get("aralik"): ol.append(f"Seçimler: beklenen %{tr(m['beklenen'],1)}, gerçekte %95 aralık %{tr(m['aralik'][0],0)}–%{tr(m['aralik'][1],0)}")
    if (r := K.get("taslak")) and r["gun"]:
        z = lambda k: f"{r['secim'][k]['tutan']}/{r['secim'][k]['n']} (beklenen {tr(r['secim'][k]['beklenen'],1)})"
        ol.append(f"Taslak karnesi: ajanların çıkardığı seçimler {z('cikan')}, koydukları {z('giren')}, ortak olanlar {z('ortak')} → " + ("TASLAK ÖNDE: çıkardıklarımız beklendiği kadar tutuyor. Taslaktaki seçimi yalnızca somut nedenle (doğrulanmış kadro haberi, kaçmış oran) değiştir" if r["onde"] else f"karar erken, {r['esik']} çıkarılmış seçim gerekir" if r["secim"]["cikan"]["n"] < r["esik"] else "çıkardıklarımız beklenenden az tuttu, ajanların elemesi işe yarıyor"))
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
    d = oku(os.path.join(AUTO, f"{simdi().date()}.json"), {}); print(merdiven_satiri(L, d.get("coupons", []) + d.get("basket", [])))
    if not O: print("Oynandı işaretli, sonuçlanmış kupon yok."); return
    son = [x for x in O if x[0] >= str(simdi().date() - dt.timedelta(days=7))]; kayip = 0
    for x in reversed(O):
        if x[1] == "won": break
        kayip += 1
    print(f"Oynanan {len(O)} kupon; son 7 günde {len(son)} kupon, net {tr(sum(o - 1 if s == 'won' else -1 for _, s, o in son),2)} birim; üst üste kayıp {kayip}.")

def ozet(d):
    """Yorum için kısa özet: uzun analizler yok, yalnızca karar için gerekenler."""
    s = lambda i: f"{ank(i)} | {i['t']} {i['m']} | {i['l']} | {i['p']} {i['o']} | piyasa {i['pm']} model {i.get('pl') or '-'} geçmiş {(i.get('_s') or [{}])[0].get('pa') or i.get('pa') or '-'}{f" bizim veri {v}" if (v := i.get('vt')) is not None and vt_say(i['p']) else ''}{''.join(f" · {ad} {v}" for ad, v in ((i.get('_s') or [{}])[0].get('dis') or {}).items())} → %{i['pr']} (başa baş %{basabas(i['o'])}) | alt: {'; '.join(i['alt']) or '-'}" + (f" | ⚠ {', '.join(i['_uyari'])}" if i.get("_uyari") else "")
    def bs(i):
        b = i.get("_b") or {}
        return [f"  birleşik: " + " | ".join(f"{k} {tr(b[k],1)} (" + ", ".join(f"{c}Ü %{p}" for c, p in b["ust"][k].items()) + ")" for k in CIZGI if k in b)] if b.get("ust") else []
    ek = lambda i: ["  eksik " + eksik_yazi(i["_eksik"])] if i.get("_eksik") else []
    import hareket
    st = lambda L: [z for i in L for z in [s(i)] + bs(i) + ek(i) + [f"  {h}" for h in [hareket.satir(i["code"])] if h]]
    T = d["tarama"]
    yay = oku(os.path.join(VERI, f"{d['date']}.json"), {}).get("coupons")
    o = ["**BUGÜNÜN KUPONLARI YAYINDA: üç ajanı çalıştırma, kupon yazma; yalnızca biten maçların sonuçlarını işle.**\n"] if yay else []
    o += [f"# {d['date']} taslak · oranlar {d['oddsAt']}", f"Seçili liglerde {T['futbol']} futbol maçı var (bültende {T['bulten']}); {T['aday']} aday; güven yüzünden {T['elenen']['pr düşük']}, MBS yüzünden {T['elenen']['MBS']} maç elendi.", d["note"]]
    for c in d["coupons"] + d["basket"]: o += [f"\n## {c['name']} · oran {c['odd']} · güven %{c['conf']} · {risk(c['odd'], c['conf'])}"] + st(c["items"])
    for t_, (ad, _) in (TUR | {"genel": (GENEL, 0)}).items():
        if (Y := [i for i in d["yedek"] if i.get("tur") == t_]): o += [f"\n## Yedek: {ad} (yalnızca bu türün kuponuna{"" if t_ == "genel" else f" ve {TEK} kuponuna"} girer)"] + st(Y)
    KY = oku(os.path.join(AUTO, "kaynaklar.json"), {}); DN = oku(os.path.join(AUTO, "deneme.json"), {})
    o += ["\n## Bu sabahki kaynaklar", "Geldi: " + ", ".join(f"{k} ({v['adet']})" for k, v in KY.items() if v["ok"]), "Gelmedi: " + (", ".join(f"{k} ({v['durum']})" for k, v in KY.items() if not v["ok"]) or "yok")]
    if DN: o.append("Yoklanan açık kaynaklar: " + ", ".join(f"{k} {'yanıt verdi' if v['ok'] else 'yanıt vermedi (' + str(v['kod']) + ')'}" for k, v in DN.items()) + ". Tüm liste ve nedenleri: data/kaynak_listesi.json")
    import hata; o += ["", karne_satiri()] + hata.ozet_satirlari()
    o.append(f"\nBirleşik istatistiği olan maç: {sum('gol' in m for m in d['maclar'])}/{len(d['maclar'])}")
    return "\n".join(o) + "\n"

# ---------- sonuç ----------
def sonucla(p, m, ft, iy, ik=None, kt=None):
    """Seçim metnini skora göre sonuçlar. ik, kt: ilk yarı ve maç sonu kornerleri (ev, dep). Tanımadığı ya da verisi olmayan seçimde None döner (elle bakılır)."""
    if (k := re.match(r"İY Korner (\d+,5) (Alt|Üst)\b", p)): return (sum(ik) > sayi(k[1])) == (k[2] == "Üst") if ik else None
    if (k := re.match(r"(Ev |Dep )?Korner (\d+,5) (Alt|Üst)\b", p)): return ((sum(kt) if not k[1] else kt[k[1] == "Dep "]) > sayi(k[2])) == (k[3] == "Üst") if kt else None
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
IST = {"korner": "1", "iykorner": "201", "sari": "3", "isabet": "6", "faul": "13", "top": "11", "sut": "119", "xg": "121", "kirmizi": "18"}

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
        site = oku(os.path.join(VERI, g + ".json"), {}); tas = oku(os.path.join(AUTO, g + ".json"), {}); ilk = oku(os.path.join(AUTO, "taslak.json"), {}).get(g, {})
        for i in [i for c in site.get("coupons", []) + ilk.get("coupons", []) + tas.get("coupons", []) + tas.get("basket", []) for i in c["items"]]:
            anahtar = f"{i.get('code')}|{i['p']}"
            if i.get("code") and anahtar not in S.get(g, {}): bek.append((g, anahtar, i))
    if not bek: print("bekleyen maç yok"); return
    R = skor_al(sorted({int(i["code"]) for _, _, i in bek})); n = 0; DV = oku(os.path.join(AUTO, "devre.json"), {})
    for g, k, i in bek:
        z = DV.get(str(i["code"])) or {}; ik = z.get("korner"); kn = f", İY korner {ik[0]}-{ik[1]}" if ik and i["p"].startswith("İY Korner") else ""
        if int(i["code"]) in R: ft, iy, ek = R[int(i["code"])]; kt = ist({"ist": ek[2]}, "korner"); kn = kn or (f", korner {kt[0]:.0f}-{kt[1]:.0f}" if kt and "Korner" in i["p"] and not i["p"].startswith("İY") else ""); sk = (f"İY {iy[0]}-{iy[1]}, " if iy else "") + f"MS {ft[0]}-{ft[1]}{kn}"; v = sonucla(i["p"], i["m"], ft, iy, ik, kt)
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
def biten_skor(kod):
    """iddaa.com istatistik kaydından biten maçın 90 dakika skoru: (ms, iy, None). Kupa maçında uzatma ayrılamadığı için boş döner."""
    try:
        c = json.loads(cek("iddaa_istatistik", U_GECMIS.split("recent-matches")[0] + f"match-card/{kod}"))["data"]; d = json.loads(cek("iddaa_istatistik", U_GECMIS.format(kod, 2)))["data"]
        if re.search(r"kupa|\bcup\b|copa|coppa|pokal|coupe|taça", c["lg"]["n"], re.I): return None
        m = next(m for m in d["m"] if m["t"] == c["ts"] and m["h"]["n"] == d["h"]["n"] and m["a"]["n"] == d["a"]["n"]); h, a = m["h"], m["a"]
        return None if None in (h["rs"], a["rs"]) else ((h["rs"], a["rs"]), (h["fhs"], a["fhs"]), None)
    except (TypeError, KeyError, ValueError, StopIteration): return None

def canli_isle():
    """Canlı ajanın sitede verdiği önerileri Danışman aracısındaki defterden alır, biten maçı sonuçlar: canli.json"""
    y = os.path.join(AUTO, "canli.json"); L = oku(y, {}).get("liste", []); var = {(x["g"], x["kod"], x["p"]) for x in L}
    u = oku(os.path.join(KOK, "ayar.json"), {}).get("danisman")
    b = cek("canli_oneri", u.rstrip("/") + "/canli", {"Origin": "https://yusufbas34.github.io"}) if u else None
    try: yeni = json.loads(b)["liste"] if b else []
    except (ValueError, KeyError): yeni = []
    L += [{k: x.get(k) for k in ("g", "z", "kod", "br", "m", "l", "p", "o", "pr", "dk", "sk")} | {"res": "pending", "score": ""} for x in sorted(yeni, key=lambda x: x["z"]) if (x["g"], x["kod"], x["p"]) not in var]
    if b: kaynak("canli_oneri", ok=True, durum="HTTP 200", adet=len(yeni))
    bek = [x for x in L if x["res"] == "pending" and time.time() - x["z"] / 1000 < 4 * 86400]
    if any(not x["br"] for x in bek):      # numarasız eski kayıt: maç sürerken iddaa.com listesinden tamamlanır
        s = cek("iddaa_canli", "https://sportsbookv2.iddaa.com/sportsbook/events?st=1&type=1&version=0"); N = {e["i"]: e.get("bri") for e in json.loads(s)["data"]["events"]} if s else {}
        for x in bek: x["br"] = x["br"] or N.get(x["kod"])
    ters = lambda: {br: int(c) for G in oku(os.path.join(AUTO, "kod.json"), {}).values() for c, br in G.items()}
    M = ters()
    if any(x["br"] and x["br"] not in M for x in bek):      # bültenden düşmüş (başlamış) maç: bugünkü maçların skor kaydından
        s = cek("nesine_skor", U_SKOR, NESINE, sorted(int(c) for c in oku(os.path.join(AUTO, "dosya.json"), {}).get("mac", {})))
        kod_ekle({(str(d["MD"])[:10], d["C"]): d.get("LSBRID") for d in (json.loads(s).get("d") or [] if s else [])}); M = ters()
    kod = {id(x): M[x["br"]] for x in bek if x["br"] in M}; R = skor_al(sorted(set(kod.values()))) if kod else {}
    for k in sorted({x["kod"] for x in bek if id(x) not in kod}):      # Nesine kodu bulunamadı: iddaa.com istatistik kaydı canlı kodu da tanır
        if s := biten_skor(k):
            R[-k] = s
            for x in bek:
                if x["kod"] == k: kod[id(x)] = -k
    for x in bek:
        if kod.get(id(x)) in R:
            ft, iy, _ = R[kod[id(x)]]; v = sonucla(x["p"], x["m"], ft, iy); x.update(res="elle" if v is None else "won" if v else "lost", score=f"MS {ft[0]}-{ft[1]}")
    L = L[-400:]; B = [x for x in L if x["res"] in ("won", "lost")]
    yaz(y, dict(ozet=dict(n=len(B), tutan=sum(x["res"] == "won" for x in B), beklenen=round(sum(x["pr"] for x in B) / 100, 1), donus=round(sum(x["o"] for x in B if x["res"] == "won"), 2)), liste=L))
    print(f"canlı öneri: {len(L)} kayıt, {len(B)} sonuçlandı")

def uygula(coupons, son):
    for c in coupons:
        for i in c["items"]:
            r = son.get(f"{i.get('code')}|{i['p']}")
            if i["res"] == "pending" and r and r["res"] != "elle": i["res"], i["score"] = r["res"], r["score"]
        v = [i["res"] for i in c["items"]]
        c["status"] = "lost" if "lost" in v else "won" if all(x in ("won", "void") for x in v) else "pending"

AYRINTI = ("ham", "form", "src", "alt", "why")
def sigdir(L, gun, sinir=215_000):
    """ladder/current en çok 256 KB olabilir. Sınıra yaklaşınca en eski biten günlerin uzun analizi buradan çıkar; tam hâli data/<gün>.json içinde kalır."""
    boy = lambda: len(json.dumps(L, ensure_ascii=False, separators=(",", ":")).encode())
    G = [[*r["coupons"], *L.get("extra", {}).get(r["date"], [])] for r in sorted(L["rungs"], key=lambda r: r["date"]) if r["date"] < gun]
    for sil in (("ham", "form"), AYRINTI):
        for C in G:
            if boy() <= sinir: return
            for i in (i for c in C if c["status"] != "pending" for i in c["items"]):
                i["kisa"] = True
                for k in sil:
                    if k == "why": i[k] = [w for w in i.get(k, []) if w.startswith(("Seçim:", "Yorum:", "Güven:"))]
                    elif k in i and k in ("src", "alt"): i[k] = []
                    else: i.pop(k, None)
    if boy() > sinir: print(f"UYARI: ladder/current {boy() // 1000} KB, sınır 256 KB")

def tamamla(cs, eski):
    """Kısaltılmış seçimlerin ayrıntısını yayın dosyasındaki eski hâlinden geri koyar."""
    E = {(i.get("code"), i["p"]): i for c in eski for i in c["items"]}
    for i in (i for c in cs for i in c["items"] if i.pop("kisa", None)): i.update({k: v for k, v in E.get((i.get("code"), i["p"]), {}).items() if k in AYRINTI})
    return cs

def yayinla(ladder, yorum, cikti):
    with open(ladder, encoding="utf8") as f: ham = f.read()
    try: L = json.loads(ham)
    except ValueError: L = next(json.loads(s) for s in ham.splitlines() if s.startswith("{"))
    ver = L.get("version"); L = L.get("data", L); Y = oku(yorum, {}) if yorum else {}
    if (z := re.search(r"[^.\"]{0,40}\beditör[^.\"]{0,40}|[^.\"]{0,40}iddaa masası[^.\"]{0,20}", json.dumps(Y, ensure_ascii=False), re.I)): sys.exit(f"Editör yorumları yayınlanmaz, yorum.json içinden çıkar: …{z[0]}…")
    S = oku(os.path.join(AUTO, "sonuc.json"), {}); gun = str(simdi().date()); D = oku(os.path.join(AUTO, gun + ".json"))
    for r in L["rungs"]:
        uygula(r["coupons"], S.get(r["date"], {}))
        o = [c["status"] for c in r["coupons"] if c.get("played")]; hepsi = all(c["status"] != "pending" for c in r["coupons"])
        if r["status"] == "pending":
            if o: r["status"] = "lost" if "lost" in o else "won" if all(x == "won" for x in o) else "pending"
            elif hepsi: r["status"] = "skipped"
    for g, cs in L.get("extra", {}).items(): uygula(cs, S.get(g, {}))
    if yorum and D and (D["coupons"] or D["basket"]):      # ajanlardan önceki hâli saklanır, gün sonunda yayınla karşılaştırılır
        y_t = os.path.join(AUTO, "taslak.json"); H_t = oku(y_t, {})
        if gun not in H_t: H_t[gun] = taslak_sade(D); yaz(y_t, {g: H_t[g] for g in sorted(H_t)[-120:]})
    eski = [json.loads(json.dumps(r)) | {"attempt": L["attempt"]} for r in L["rungs"]]
    son = L["rungs"][-1] if L["rungs"] else None; yeni = None
    if D and not any(r["date"] == gun for r in L["rungs"]) and D["coupons"]:
        if son and son["status"] == "pending": print("Önceki basamak bitmedi; yeni basamak eklenmedi.")
        else:
            if son and (son["status"] == "lost" or son["status"] == "won" and son["n"] >= L["steps"]):
                L["history"].append(dict(attempt=L["attempt"], end=son["date"], note=f"{son['n']}. basamakta yattı" if son["status"] == "lost" else "Merdiven tamamlandı"))
                L["attempt"] += 1; L["start"] = gun; L["rungs"] = []; n = 1
            else: n = 1 + max([r["n"] for r in L["rungs"] if r["status"] == "won"], default=0)
            C = D["coupons"]; hav = {(i.get("tur"), a): i for i in D["yedek"] for a in (str(i["code"]), ank(i))}; var = {(i["code"], i["p"]) for c in C for i in c["items"]}      # aynı bahis iki kez yazılmaz
            for c in C:
                for k, i in enumerate(c["items"]):
                    yy = Y.get("mac", {}).get(ank(i), {})
                    if yy.get("yedek"):
                        y_ = str(yy["yedek"]); z = next((h for t in TUR if (h := hav.get((t, y_))) and tek_olur(h)), None) if c.get("tur") == "tek" else hav.get((c.get("tur"), y_))
                        if z and ((z["code"], z["p"]) in var or any(o is not i and o["code"] == z["code"] for o in c["items"])): z = None
                        if not z: print(f"YEDEK UYMADI: {ank(i)} yerine {y_} ({c['name']}): başka türün yedeği ya da zaten kullanılmış; eski maç kaldı"); continue
                        var.add((z["code"], z["p"])); i = c["items"][k] = z; c["note"] = yy.get("neden", ""); continue
                    if yy.get("alt") and c.get("tur") == "tek" and not any(s["p"] == yy["alt"] and tek_olur(s) for s in i["_s"]): print(f"ALT UYMADI: {i['code']} {yy['alt']} ({c['name']}): MBS 1, güven ve oran şartı tutmuyor; eski seçim kaldı"); continue
                    if yy.get("alt") and (i["code"], yy["alt"]) in var - {(i["code"], i["p"])}: print(f"ALT UYMADI: {ank(i)} {yy['alt']} ({c['name']}): aynı bahis başka kuponda; eski seçim kaldı"); continue
                    if yy.get("alt"): alt_uygula(i, yy["alt"]); var.add((i["code"], i["p"])); c["note"] = yy.get("neden", "")
                for i in c["items"]: i["why"] += Y.get("mac", {}).get(ank(i), {}).get("why", [])
                dn = dis_notu(c["items"]); c["note"] = " ".join(filter(None, [c["note"] if c["note"] != dn else "", dn])); c.update(odd=tr(math.prod(sayi(i["o"]) for i in c["items"])), conf=round(100 * math.prod(i["pr"] / 100 for i in c["items"]), 1), played=False)
                for i in c["items"]: i.pop("tur", None); i.pop("_s", None); i.pop("_uyari", None); i.pop("_b", None); i.pop("_eksik", None); i.pop("_hata", None)
            cikar = {str(k) for k in Y.get("cikar", [])}; C = [c for c in C if not cikar & {ank(i) for i in c["items"]}]
            tl = list(TUR); C.sort(key=lambda c: (tl.index(c["tur"]) if c.get("tur") in TUR else 9, -c["conf"])); sn = {}
            for c in C: c["note"] = risk_notu(c, Y); c["puan"] = puanla(c, Y)
            for k, c in enumerate(C, 1): t_ = c.get("tur"); sn[t_] = sn.get(t_, 0) + 1; c.update(name=f"{TUR[t_][0]} Kuponu {sn[t_]}" if t_ in TUR else TEK if t_ == "tek" else f"Kupon {k}", id=f"d{int(gun[8:])}{'t1' if t_ == 'tek' else f'k{k}'}")
            yeni = dict(n=n, date=gun, oddsAt=D["oddsAt"], note=" ".join(filter(None, [f"Merdivenin {n}. basamağı ({L['attempt']}. deneme).", Y.get("not", ""), D["note"], "Kaybetmeyi göze alabileceğin kadarıyla oyna kral."])), status="pending", coupons=C)
            if C: L["rungs"].append(yeni)
            else: yeni = None; print("Bütün futbol kuponları çıkarıldı; bugün pas.")
    EK = [c for c in D["basket"] if c["name"] not in {x["name"] for x in L.setdefault("extra", {}).get(gun, [])}] if D else []
    if EK:
        for c in EK:
            if c.get("tur") == "genel": genel_duzelt(c, D["yedek"], Y)
            for i in c["items"]:
                i["why"] += Y.get("mac", {}).get(ank(i), {}).get("why", [])
                for k in ("tur", "_s", "_uyari", "_b", "_eksik", "_hata"): i.pop(k, None)
        cik = {str(k) for k in Y.get("cikar", [])}
        if (EK := [c | {"played": False, "note": risk_notu(c, Y), "puan": puanla(c, Y)} for c in EK if not cik & {ank(i) for i in c["items"]}]): L["extra"][gun] = L["extra"].get(gun, []) + EK
    if D and (Y.get("mac") or Y.get("risk")): ajan_kaydi(yorum, Y, gun)
    if yorum and D:      # Kupon Takibi'ndeki "son değerlendirme" bu ham listeyi Claude'a verir
        H = oku(os.path.join(AUTO, "dosya.json"), {}).get("mac", {}); sat = lambda M: [f"{x[0][5:]} {'iç' if x[1] else 'dep'} {x[2]} {x[3]}-{x[4]} {x[7]}" for x in M[:10]]
        for i in (i for r in ([yeni] if yeni else []) + [{"coupons": L["extra"].get(gun, [])}] for c in r["coupons"] for i in c["items"]):
            if (h := H.get(str(i["code"]))) and h.get("gec"): i["ham"] = dict(ev=sat(h["gec"]["h"]), dep=sat(h["gec"]["a"]), aralarinda=sat(h["gec"]["ara"]), tablo=h.get("tablo"))
        yok = [c["name"] for c in (yeni["coupons"] if yeni else []) + L["extra"].get(gun, []) if sum(v[2] == "ajan" for v in c["puan"].values()) < 4]
        if yok: print("PUAN EKSİK:", "; ".join(yok))
        eksik = analizsiz(([yeni] if yeni else []) + [{"coupons": L["extra"].get(gun, [])}])
        T = Y.get("tartisma", {}); yok = [f"{ank(i)} {i['m']}" for r in ([yeni] if yeni else []) + [{"coupons": L["extra"].get(gun, [])}] for c in r["coupons"] for i in c["items"] if not T.get(ank(i), {}).get("s")]
        if yok: print("TARTIŞMA EKSİK:", "; ".join(yok))
        if eksik: print("ANALİZ EKSİK, analizci tamamlamadan yayınlama:", "; ".join(eksik))
    os.makedirs(cikti, exist_ok=True); L_k = json.loads(json.dumps({k: L[k] for k in ("attempt", "start", "history", "rungs", "extra")})); sigdir(L_k, gun)
    with open(os.path.join(cikti, "ladder.json"), "w", encoding="utf8") as f: json.dump(L_k, f, ensure_ascii=False, separators=(",", ":"))
    for r in eski + ([yeni | {"attempt": L["attempt"]}] if yeni else []):
        cs = [{k: v for k, v in c.items() if k != "played"} for c in r["coupons"] + L["extra"].get(r["date"], [])]
        cs = tamamla(json.loads(json.dumps(cs)), oku(os.path.join(VERI, r["date"] + ".json"), {}).get("coupons", []))
        yaz(os.path.join(VERI, r["date"] + ".json"), dict(date=r["date"], n=r["n"], attempt=r["attempt"], oddsAt=r["oddsAt"], note=r["note"], status=r["status"], coupons=cs))
    yaz(os.path.join(VERI, "index.json"), {"dates": sorted(re.findall(r"\d{4}-\d\d-\d\d", " ".join(os.path.basename(f) for f in glob.glob(VERI + "/20*.json"))))})
    sn = dict(extra={gun: L["extra"][gun]} if gun in L["extra"] else {}, format=2, steps=L["steps"], attempt=L["attempt"], rungs=L["rungs"][-1:])
    with open(os.path.join(cikti, "snap.txt"), "w", encoding="utf8") as f: f.write("const SNAP=" + json.dumps(sn, ensure_ascii=False).replace("<", "\\u003c") + ";")
    print(f"Hazır. ladder/current okunan sürüm: {ver}. Yeni basamak: {yeni['n'] if yeni else 'yok'}")
    for r in L["rungs"][-2:]: print(r["date"], r["status"], [(c["name"], c["status"], c["odd"], c["conf"]) for c in r["coupons"]])

def ekle(ladder, istek, cikti):
    """Yusuf isteyince güne elle seçilmiş tek maç ya da basket kuponu ekler; merdivene ve öteki kuponlara dokunmaz, güveni hesap ne diyorsa öyle yazar.
    istek: [{"tur": "tek" | "basket", "kod": maç kodu, "p": seçim, "puan": {"sef": [puan, neden], "arastirmaci": …, "analizci": …, "risk": …}, "not": "...", "why": ["Yorum: ..."]}]; dört ajanın puanı da zorunludur"""
    with open(ladder, encoding="utf8") as f: ham = f.read()
    try: H = json.loads(ham)
    except ValueError: H = next(json.loads(s) for s in ham.splitlines() if s.startswith("{"))
    L = H.get("data", H); t = simdi(); gun = str(t.date()); D = oku(os.path.join(AUTO, gun + ".json"), {}); ev = bulten() or []
    if not any(r["date"] == gun for r in L["rungs"]): sys.exit("Bugünün kuponları yayında değil; elle ekleme yayından sonra yapılır.")
    X = L.setdefault("extra", {}).setdefault(gun, []); var = {c["name"] for c in X} | {c["name"] for r in L["rungs"] if r["date"] == gun for c in r["coupons"]}
    for s in oku(istek):
        if (y_ := [KDR_AD[a] for a in ("sef", "arastirmaci", "analizci", "risk") if not s.get("puan", {}).get(a)]): sys.exit(f"{s['kod']}: puan eksik: {', '.join(y_)}")
        e = next((e for e in ev if e["C"] == s["kod"]), None)
        if not e or e["_t"] <= t: sys.exit(f"{s['kod']}: maç bültende yok ya da başladı")
        if s["tur"] == "tek":
            i = next((json.loads(json.dumps(i)) for i in D.get("yedek", []) if i["code"] == s["kod"] and any(x["p"] == s["p"] for x in i.get("_s", []))), None)
            if not i: sys.exit(f"{s['kod']} {s['p']}: hesaplanmış seçenekler arasında yok")
            if i["p"] != s["p"]: alt_uygula(i, s["p"])
            ES = [x for c in X + [c for r in L["rungs"] if r["date"] == gun for c in r["coupons"]] for x in c["items"] if x.get("code") == s["kod"]]
            if any(x["p"] == i["p"] for x in ES): sys.exit(f"{s['kod']} {i['p']}: aynı bahis bugün başka kuponda var")
            i.pop("k", None); i.update({"k": f"t{s['kod']}"} if ES else {})
            c = dict(id=f"d{t.day}t1", tur="tek", name=TEK, odd=i["o"], conf=i["pr"], status="pending", note=dis_notu([i]), items=[i])
        else:
            DG = {str(e["C"]): {"Avrupa piyasası": x} if (x := oku(os.path.join(AUTO, "dis.json"), {}).get("kaynak", {}).get("odds_api", {}).get(str(e["C"]))) else {}}
            c = next(iter(basket([e], t.date(), t, DG, oku(os.path.join(AUTO, "gecmis_basket.json"), {}).get("mac", {}), s["p"])), None)
            if not c: sys.exit(f"{s['kod']} {s['p']}: Nesine'de açık değil ya da tek maç oynanmıyor")
        if c["name"] in var: sys.exit(f"{c['name']} bugün zaten var")
        i = c["items"][0]; i["why"] += s.get("why", [])
        for k in ("tur", "_s", "_uyari", "_b", "_eksik", "_hata"): i.pop(k, None)
        n = ["İstek üzerine gün içinde eklendi."] + ([f"Güven %{i['pr']}, %{KURAL['pr_min']} sınırımızın altında."] if i["pr"] < KURAL["pr_min"] else [])
        c["note"] = " ".join(filter(None, [*n, s.get("not", ""), c["note"]])); c["note"] = risk_notu(c, {}); c.update(elle=True, played=False, puan=puanla(c, {"puan": {ank(i): s["puan"]}})); X.append(c); var.add(c["name"])
        print(f"Eklendi: {c['name']} | {i['m']} {i['p']} {i['o']} %{i['pr']}")
    y = os.path.join(cikti, "ladder-ekli.json"); os.makedirs(cikti, exist_ok=True); yaz(y, H); yayinla(y, None, cikti)

def analizsiz(R):
    """Yayındaki maçlardan analizcinin hiç yorum yazmadıkları."""
    return [f"{ank(i)} {i['m']}" for r in R for c in r["coupons"] for i in c["items"] if not any(w.startswith("Yorum: ") for w in i["why"])]

def bloklar(s):
    """arastirma.md -> {maç kodu: metin}"""
    B = {}; k = ""
    for l in s.split("\n"):
        m = re.match(r"^[#*\-\s`]*[a-z]?(\d{6,8})\b", l); k = m[1] if m else k; B[k] = B.get(k, "") + l + "\n"
    return B

def ajan_kaydi(yorum, Y, gun, prova=False):
    """Üç ajanın son işi: ofis.html bunu gösterir. arastirma.md, yorum.json ile aynı klasörde beklenir."""
    D = oku(os.path.join(AUTO, gun + ".json"), {}); y = os.path.join(os.path.dirname(os.path.abspath(yorum)), "arastirma.md"); ar = ""
    if os.path.exists(y):
        with open(y, encoding="utf8") as f: ar = f.read()[:20000]
    M = {ank(i): {k: i.get(k) for k in ("m", "l", "t", "p", "o", "pr")} for c in D.get("coupons", []) + D.get("basket", []) + [{"items": D.get("yedek", [])}] for i in c["items"]}
    Y = {k: Y[k] for k in ("not", "cikar", "risk", "mac", "tartisma", "puan") if k in Y}
    for x in Y.get("tartisma", {}).values(): x.setdefault("z", simdi().isoformat(timespec="minutes"))
    E = oku(os.path.join(AUTO, "ajan.json"), {})
    if E.get("gun") == gun and not E.get("prova") and not prova:      # aynı gün ikinci tur öncekini silmesin, üstüne eklensin
        e = E.get("yorum", {}); M = E.get("maclar", {}) | M
        for k in ("risk", "mac", "tartisma", "puan"): Y[k] = e.get(k, {}) | Y.get(k, {})
        Y["cikar"] = sorted({str(x) for x in e.get("cikar", []) + Y.get("cikar", [])})
        ar = "".join((bloklar(E.get("arastirma", "")) | bloklar(ar)).values())[:20000]
    yaz(os.path.join(AUTO, "ajan.json"), dict(gun=gun, zaman=simdi().isoformat(timespec="minutes"), prova=prova, arastirma=ar, yorum=Y, maclar=M))

def genel_duzelt(c, yedek, Y):
    """Analizcinin genel kupondaki alt / yedek değişikliklerini uygular, oranı ve güveni yeniden hesaplar."""
    H = {ank(i): i for i in yedek if i.get("tur") == "genel"}
    for k, i in enumerate(c["items"]):
        y = Y.get("mac", {}).get(ank(i), {})
        if y.get("yedek"):
            z = H.pop(str(y["yedek"]), None)
            if z: c["items"][k] = i = z; y = Y.get("mac", {}).get(ank(i), {})
            else: print(f"YEDEK UYMADI: {ank(i)} yerine {y['yedek']} ({c['name']}); eski maç kaldı")
        if y.get("alt"): alt_uygula(i, y["alt"])
    c.update(odd=tr(math.prod(sayi(i["o"]) for i in c["items"])), conf=round(100 * math.prod(i["pr"] / 100 for i in c["items"]), 1))
    if not G_TOPLAM[0] <= sayi(c["odd"]) <= G_TOPLAM[1]: print(f"GENEL KUPON oranı {c['odd']}, hedef {G_TOPLAM[0]}-{G_TOPLAM[1]} dışında")

def risk_notu(c, Y):
    ek = next((Y["risk"][ank(i)] for i in c["items"] if ank(i) in Y.get("risk", {})), "")
    x = risk(c["odd"], c["conf"]); return " ".join(filter(None, [c.get("note", ""), x[0].upper() + x[1:] + ".", ek]))

def alt_uygula(i, p):
    s = next(s for s in i["_s"] if s["p"] == p)
    i.update(p=s["p"], o=tr(s["o"]), pm=s["pm"], pl=s["pl"], pr=s["pr"], mbs=s["mbs"], xo=s.get("xo"), xf=s.get("xf"), dn=s.get("dn", False))
    i["why"] = [f"Seçim: {s['anlam']} tutar, aksi halde yatar.", piyasa_satiri(s)] + \
               [w for w in i["why"] if "En olası" in w or w.startswith(("Kadro", "Model:", "Korner beklentisi", "Korner istatistiği", "Gol birleşik"))] + ([f"Dış piyasa: Avrupa bahis şirketlerinin ortalama oranı {s['xo']}, Nesine {tr(s['o'])}."] if s.get("xo") and not s.get("dn") else []) + [f"Güven: %{s['pr']}."]

if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["sabah"]: sabah()
    elif a == ["oran"]:
        g = simdi().date()       # yalnızca bugün oynanacak kupon varsa bültene bakar
        if oku(os.path.join(VERI, f"{g}.json"), {}).get("coupons") or oku(os.path.join(AUTO, f"{g}.json"), {}).get("coupons"):
            ev = bulten()
            if ev: oran_izle(ev, g)
    elif a == ["sonuc"]: sonuc(); arsiv_isle(); dan_al([str(simdi().date() - dt.timedelta(days=n)) for n in (0, 1)]); karne(); canli_isle()
    elif a == ["danis"]: danis(str(simdi().date()))
    elif len(a) == 2 and a[0] == "ortak": ortak(oku(a[1], {}), str(simdi().date()))
    elif a == ["canli"]: canli_isle()
    elif a == ["karne"]: karne(); print(karne_satiri())
    elif a[:1] == ["kasa"] and len(a) == 2: kasa(a[1])
    elif a[:1] == ["yayinla"] and len(a) in (3, 4): yayinla(a[1], a[2] if len(a) == 4 else None, a[-1])
    elif a[:1] == ["ekle"] and len(a) == 4: ekle(*a[1:])
    else: sys.exit(__doc__)
