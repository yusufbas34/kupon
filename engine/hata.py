"""Hata analisti: yatan seçimin nedenini maç istatistiğinden bulur, tekrar eden hata işaretlerini sayar, yanlış okuduğumuz seçim çeşidine ek kontrol koyar (güvene dokunmaz),
aldığımız oranı kapanış oranıyla karşılaştırır -> data/auto/hata.json. Yapay zekâ kullanmaz.

Tek yatan kupondan kural çıkmaz: %77 güvenli seçimin 100 tanesinden 23'ü zaten yatar. İşaret, tutanlarla birlikte sayılır;
en az N seçimde beklenenin Z standart sapma altında kalırsa kural olur ve süresi dolunca yeniden denenir."""
import datetime as dt, glob, os, re
import kupon as K

YOL = os.path.join(K.AUTO, "hata.json")
N, Z, PENCERE = 20, -2, 40            # en az seçim, eşik, bakılan son seçim sayısı
SUPHE_N, SUPHE_Z = 8, -1              # bu kadarı kural değil: aday geriye düşer, ajanlar uyarılır
GUN = {"isaret": 30}                  # kuralın süresi (gün)
DERS_N, DERS_PENCERE = 2, 10          # bir çeşidin son 10 seçiminde 2 yanlış okuma olunca o çeşide ek kontrol gelir; güven yüzdesi değişmez
CESIT = [("gol", r"1,5 Üst", "Maçta 1,5 Üst"), ("gol", r".*1,5 Üst", "Takım ya da ilk yarı 1,5 Üst"), ("korner", r".*Korner .*Üst", "Korner Üst"), ("korner", r".*Korner .*Alt", "Korner Alt"),
         ("sonuc", r"ÇŞ 1-2", "ÇŞ 1-2"), ("sonuc", r"ÇŞ ", "ÇŞ 1-X ve X-2"), ("sonuc", r"MS ", "Maç sonucu"), ("basket", r"MS ", "Basket maç sonucu"), ("basket", r"Hnd", "Basket handikap"), ("basket", r"", "Basket sayı alt/üst")]
KAPANIS_SAAT = 3                      # son görülen oran maçtan en çok bu kadar saat önceyse kapanış sayılır
ISARET = {"ayrisma": "Kaynaklar anlaşamıyor (piyasa ile model, kornerde kendi verimiz de, arasında 8 puan ve üstü fark)", "veri": "Kornerde kendi verimiz güvenden 5 puan ya da daha düşük",
          "haber": "Güncel kadro haberi yok", "korner": "Korner beklentisi çizgiye 1 kornerden yakın", "oran": "Oran 1,07 ve altı", "dn": "Nesine'nin oran vermediği seçim"}
# Ölçüldü (27.12.2026, BSD, 14 lig, bu sezon): bu durumlardaki maçlar da piyasanın beklediği kadar tuttu; oran bunları zaten hesaba katıyor. Ders sayılmaz.
SUCSUZ = [["1,5 Üst'te maç başı 1 golden az atan takım", 404, 77.9, 78.7], ["ÇŞ 1-2'de son 10 maçta 4 ve üstü beraberlik", 239, 75.2, 75.3], ["ÇŞ 1-2'de denk güçler", 274, 72.9, 75.5]]
KARAR = {"sans": "Şanssızlık", "okuma": "Yanlış okuma", "arada": "Ortada", "belirsiz": "Veri yetersiz"}
f1 = lambda x: K.tr(x, 1)

def isaretler(i):
    """Seçimin maçtan önce bilinen hata işaretleri."""
    s = lambda k: K.sayi(i[k]) if i.get(k) is not None and (k != "vt" or K.vt_say(i["p"])) else None
    L = [v for v in (s("pm"), s("pl"), s("vt")) if v is not None]; W = i.get("why") or []; R = []
    if len(L) > 1 and max(L) - min(L) >= 8: R.append("ayrisma")
    if s("vt") is not None and s("vt") <= i["pr"] - 5: R.append("veri")
    H = [w for w in W if w.startswith("Kadro")]
    if H and not any(re.search("BSD|API-Football", w) for w in H) and (re.search("bulunamadı|kontrol edil|kontrol etmedi", H[-1])): R.append("haber")
    if (m := re.search(r"Korner (\d+,\d) ", i["p"] + " ")) and not re.match("İY|Ev|Dep", i["p"]) and (b := next((x[1] for w in W if (x := re.search(r"maç geneli (\d+,\d)", w))), None)) and abs(K.sayi(b) - K.sayi(m[1])) < 1: R.append("korner")
    if K.sayi(i["o"]) <= 1.07: R.append("oran")
    if i.get("dn"): R.append("dn")
    return R

def otopsi(i, r):
    """otopsi_ + kırmızı kart: 10 kişi kalan takım notta yazılır; seçtiğimiz taraf eksik kaldıysa yanlış okuma sayılmaz."""
    kr, n = otopsi_(i, r); q = K.ist(r, "kirmizi") if r else None
    if not q or not any(q): return kr, n
    n += " Kırmızı kart: " + ", ".join(f"{r[k]} {c:.0f}" for k, c in zip(("ev", "dep"), q) if c) + "."
    y = re.match(r"(?:MS|ÇŞ) (1|2)(?:-X)?(?: |$)|ÇŞ X-(2)", i["p"]); t = (y[1] or y[2]) if y else None
    return ("sans" if kr == "okuma" and t and q[t == "2"] > q[t != "2"] else kr), n

def otopsi_(i, r):
    """Yatan futbol seçimi -> (karar, neden). r: arşivdeki maç (istatistik) ya da None."""
    p = i["p"]; bos = ("belirsiz", "Bu maçın ya da seçim türünün istatistiği yok, yalnızca skoru biliyoruz.")
    if not r: return bos
    xg, sut = K.ist(r, "xg"), K.ist(r, "isabet"); g = (r["ms_ev"], r["ms_dep"])
    ek = " · ".join(filter(None, [f"xG {K.tr(xg[0])}–{K.tr(xg[1])}" if xg else "", f"isabetli şut {sut[0]:.0f}–{sut[1]:.0f}" if sut else ""]))
    if (m := re.match(r"Korner (\d+,5) (Üst|Alt)", p)) and (k := K.ist(r, "korner")):
        t, c = sum(k), K.sayi(m[1]); f = abs(t - c)
        return ("sans", f"Kıl payı: maçta {t:.0f} korner oldu, çizgi {m[1]}.") if f < 1 else ("okuma" if f > 2 else "arada", f"Maçta {t:.0f} korner oldu, çizgi {m[1]}. Korner beklentimiz tutmadı.")
    if (m := re.match(r"(İY|Ev|Dep) (\d),5 (Üst|Alt)", p)) and xg:      # ilk yarıda ve takım golünde: o payın gol beklentisi
        c = int(m[2]) + .5; x = {"İY": sum(xg) * .45, "Ev": xg[0], "Dep": xg[1]}[m[1]]; ad = {"İY": "Maçın tamamında", "Ev": "Ev sahibi", "Dep": "Deplasman"}[m[1]]; az, cok = x <= c - .5, x >= c + .5
        if m[3] == "Üst": return ("okuma", f"{ad} az pozisyon üretildi ({ek}).") if az else ("sans", f"{ad} pozisyon çoktu, gol olmadı ({ek}).") if cok else ("arada", f"Çizgiye yakın bir maçtı ({ek}).")
        return ("okuma", f"{ad} beklenenden çok pozisyon üretildi ({ek}).") if cok else ("sans", f"Az pozisyondan çok gol çıktı ({ek}).") if az else ("arada", f"Çizgiye yakın bir maçtı ({ek}).")
    if (m := re.match(r"(\d),5 (Üst|Alt)", p)):
        c = int(m[1]) + .5; ust = m[2] == "Üst"
        if not xg and not sut: return bos
        acik, kapali = (sum(xg) >= c + 1, sum(xg) <= c) if xg else (sum(sut) >= 9, sum(sut) <= 5)
        if ust: return ("sans", f"Pozisyon vardı, gol olmadı ({ek}).") if acik else ("okuma", f"Maç kapalı geçti ({ek}). Gol beklentisi yüksek kalmış.") if kapali else ("arada", f"Ne kapalı ne açık bir maçtı ({ek}).")
        return ("sans", f"Az pozisyondan çok gol çıktı ({ek}).") if kapali else ("okuma", f"Maç beklenenden açık geçti ({ek}).") if acik else ("arada", f"Çizgiye yakın bir maçtı ({ek}).")
    if (m := re.match(r"(?:MS ([12])|ÇŞ (1-X|1-2|X-2))( |$)", p)):
        if not xg and not sut: return bos
        d, e = (xg[0] - xg[1], (.3, .8)) if xg else (sut[0] - sut[1], (2, 4)); y = m[1] or m[2]
        if y == "1-2": return ("sans", f"Üstün taraf vardı ama kazanamadı ({ek}).") if abs(d) >= e[1] else ("okuma", f"Denk bir maç oldu ({ek}). Kazanan çıkacağını yanlış okuduk.")
        d = d if y in ("1", "1-X") else -d
        return ("sans", f"Seçtiğimiz taraf daha çok pozisyon buldu ({ek}).") if d >= e[0] else ("okuma", f"Rakip daha üstündü ({ek}).") if d <= -e[0] else ("arada", f"Denk bir maçtı ({ek}).")
    return bos

def z_puan(L):
    b = sum(p for p, _ in L); s = sum(p * (1 - p) for p, _ in L) ** .5
    return (sum(w for _, w in L) - b) / s if s else 0

def say(G, gun, sure):
    """G: [(gün, [(ihtimal, tuttu)])] sırayla -> sayım ve dinlenme. Eşik aşılınca ertesi günden `sure` gün dinlenir, sayım sıfırdan başlar."""
    L = []; D = None; T = []
    for g, S in G:
        T += S; L = (L + S)[-PENCERE:]
        if len(L) >= N and z_puan(L) <= Z:
            b = dt.date.fromisoformat(g) + dt.timedelta(days=1); D = dict(bas=str(b), bit=str(b + dt.timedelta(days=sure - 1)), n=len(L), tutan=sum(w for _, w in L), beklenen=round(sum(p for p, _ in L), 1)); L = []
    z = z_puan(L)
    return dict(n=len(T), tutan=sum(w for _, w in T), beklenen=round(sum(p for p, _ in T), 1), son_n=len(L), z=round(z, 2), dinlenme=D if D and D["bit"] >= gun else None, suphe=len(L) >= SUPHE_N and z <= SUPHE_Z)

def cesit(tur, p): return next((ad for t, r, ad in CESIT if t == tur and re.match(r, p)), None)
DERS = {"Maçta 1,5 Üst": "beklenen toplam gol hem modelde hem bizim veride en az 2,9 olmalı", "Korner Üst": "korner beklentisi çizgiden en az 2,5 fazla olmalı", "Korner Alt": "korner beklentisi çizgiden en az 2,5 az olmalı",
        "ÇŞ 1-2": "bütün kaynaklar en az %72 vermeli", "ÇŞ 1-X ve X-2": "bütün kaynaklar en az %72 vermeli"}

def ders_gecer(ad, i):
    """Aday, daha önce yanlış okuduğumuz noktada sağlam mı? Kontrol edecek veri yoksa sağlam sayılmaz."""
    W = i.get("why") or []; bul = lambda d: next((m for w in W if (m := re.search(d, w))), None)
    if ad == "Maçta 1,5 Üst":
        a, b = bul(r"^iddaa·lab modeli: beklenen gol (\d+,\d+) – (\d+,\d+)"), bul(r"^Gol birleşik.*?beklenen toplam (\d+,\d)")
        L = ([K.sayi(a[1]) + K.sayi(a[2])] if a else []) + ([K.sayi(b[1])] if b else [])
        return bool(L) and min(L) >= 2.9 - 1e-9
    if ad in ("Korner Üst", "Korner Alt"):
        b, c = bul(r"^Korner birleşik: beklenen toplam (\d+,\d)"), re.match(r"Korner (\d+,5) ", i["p"])
        return bool(b and c) and (K.sayi(b[1]) - K.sayi(c[1])) * (1 if ad == "Korner Üst" else -1) >= 2.5 - 1e-9
    L = [float(v) for v in (i.get("pm"), i.get("pl"), i.get("vt") if K.vt_say(i["p"]) else None) if v is not None]
    return len(L) > 1 and min(L) >= 72

def tur_ozeti(t, S, Y):
    """S: [(çeşit, ihtimal, tuttu, yanlış okuma mı)], sırayla."""
    oz = lambda L: dict(n=len(L), tutan=sum(x[2] for x in L), beklenen=round(sum(x[1] for x in L), 1)); C = {}
    for ad in dict.fromkeys(a for x, _, a in CESIT if x == t):
        L = [x for x in S if x[0] == ad]; ok = sum(x[3] for x in L[-DERS_PENCERE:]); C[ad] = oz(L) | {"okuma": ok, "ders": DERS.get(ad) if ok >= DERS_N else None}
    N_ = [y["karar"] for y in Y if y["tur"] == t and y["gun"] >= K.KARNE_BAS]
    return oz(S) | {"cesit": C, "neden": {k: N_.count(k) for k in KARAR if k in N_}}

def dersler():
    """Şu an ek kontrol uygulanan çeşitler: {çeşit: kontrol}"""
    return {a: c["ders"] for v in K.oku(YOL, {}).get("tur", {}).values() for a, c in (v.get("cesit") or {}).items() if c.get("ders")}

def basla(gun, t):
    s, d = map(int, re.split("[:.]", t[:5])); return dt.datetime.combine(dt.date.fromisoformat(gun) + dt.timedelta(days=s < 7), dt.time(s, d), K.TSI)

def kapanis(gun, i, OR, HR):
    """Maçtan önce son görülen Nesine oranı; maça KAPANIS_SAAT'ten uzaksa None."""
    k = f"{i.get('code')}|{i['p']}"; a, b = OR.get(gun, {}).get(k), HR.get(gun, {}).get(k)
    L = ([(a["zaman"], a["son"])] if a else []) + ([(b[1], b[0])] if b else [])
    if not L or i.get("dn"): return None
    z, o = max(L); return o if (basla(gun, i["t"]) - dt.datetime.fromisoformat(z)).total_seconds() <= KAPANIS_SAAT * 3600 else None

def kaynak_oran(): return K.oku(os.path.join(K.AUTO, "oran.json"), {}), K.oku(os.path.join(K.AUTO, "hareket.json"), {}).get("kapanis", {})

KUPON_AD = [("Genel Kupon", "Sürpriz"), ("Günün Tek Maçı", "Günün Tek Maçı"), ("Basket", "Basket"), ("1,5 Üst", "1,5 Üst"), ("Korner", "Korner"), ("Maç Sonucu", "Maç Sonucu")]
def kupon_ad(n): return next((a for b, a in KUPON_AD if n.startswith(b)), "Karışık")

def donem_ozet(bas, son, GK, Y, DZ, yorum=None):
    """Bir dönemin (bas ve son dahil) karnesi. GK: [(gün, kuponlar)], Y: yatan seçimler, DZ: düzeltme defteri. Sürpriz kupon ayrı durur, toplama girmez."""
    T = {}; SC = [0, 0, 0.0]; top = dict(n=0, tutan=0, beklenen=0.0, donus=0.0, bekleyen=0)
    for g, C in GK:
        if not bas <= g <= son: continue
        for c in C:
            ad = kupon_ad(c["name"]); t = T.setdefault(ad, dict(n=0, tutan=0, beklenen=0.0, donus=0.0, bekleyen=0))
            for k in (t, *([top] if ad != "Sürpriz" else [])):
                if c["status"] in ("won", "lost"): w = c["status"] == "won"; k["n"] += 1; k["tutan"] += w; k["beklenen"] += float(c["conf"]) / 100; k["donus"] += K.sayi(c["odd"]) * w
                elif c["status"] == "pending": k["bekleyen"] += 1
            if ad != "Sürpriz":
                for i in c["items"]:
                    if i["res"] in ("won", "lost") and i.get("pr"): SC[0] += 1; SC[1] += i["res"] == "won"; SC[2] += i["pr"] / 100
    for k in (top, *T.values()): k["beklenen"], k["donus"] = round(k["beklenen"], 1), round(k["donus"], 2)
    M = []; n, w, b = top["n"], top["tutan"], top["beklenen"]
    if n:
        s = (b * (1 - b / n)) ** .5 or 1; M.append(f"{n} kuponun {w} tanesi tuttu, beklenen {f1(b)}: {'beklenenden iyi' if w - b > s else 'beklenenden kötü' if b - w > s else 'beklendiği kadar'}." + (" Sayı az, hüküm vermek için erken." if n < 30 else ""))
        M.append(f"Hepsi eşit oynansaydı 100 birimin {round(100 * top['donus'] / n)} birimi dönerdi.")
        L = sorted(((v["tutan"] / v["n"] - v["beklenen"] / v["n"], a, v) for a, v in T.items() if v["n"] >= 2 and a != "Sürpriz"), key=lambda q: q[0])
        if len(L) > 1 and L[-1][0] > 0: M.append(f"En iyi giden: {L[-1][1]} ({L[-1][2]['tutan']}/{L[-1][2]['n']}).")
        if len(L) > 1 and L[0][0] < 0: M.append(f"En çok zorlanan: {L[0][1]} ({L[0][2]['tutan']}/{L[0][2]['n']}).")
    return dict(bas=bas, son=son, kupon=top, tur={a: T[a] for a in [q[1] for q in KUPON_AD] + ["Karışık"] if a in T}, secim=dict(n=SC[0], tutan=SC[1], beklenen=round(SC[2], 1)),
                neden={k: v for k in KARAR if (v := sum(y["karar"] == k and bas <= y["gun"] <= son and y["tur"] != "genel" for y in Y))}, satir=M, yorum=yorum, duzeltme=[d for d in DZ[::-1] if bas <= d["gun"] <= son])

def haftalar(GK, Y, D, bugun):
    """[baştan beri, bu hafta, geçen hafta, ...]; hafta pazartesiden pazara. Pazartesi günü geçen hafta kendiliğinden kapanır."""
    b0 = dt.date.fromisoformat(K.KARNE_BAS); p = b0 - dt.timedelta(days=b0.weekday()); DZ, YR = D.get("duzeltme", []), D.get("yorum", {}); H = []
    while p <= bugun:
        q = p + dt.timedelta(days=6); H.append(donem_ozet(max(str(p), K.KARNE_BAS), str(q), GK, Y, DZ, YR.get(str(p))) | {"hafta": str(p), "bitti": q < bugun}); p += dt.timedelta(days=7)
    return dict(tum=donem_ozet(K.KARNE_BAS, str(bugun), GK, Y, DZ), hafta=H[::-1])

def pazartesi(bugun):
    """Pazartesi sabahı koordinatöre: geçen haftanın sayıları ve yorum isteği. Yorum yazıldıysa ya da gün pazartesi değilse None."""
    p = str(bugun - dt.timedelta(days=7)); h = next((h for h in K.oku(os.path.join(K.AUTO, "hafta.json"), {}).get("hafta", []) if h["hafta"] == p), None)
    if bugun.weekday() or not h or h["yorum"] or not (h["kupon"]["n"] or h["tur"]): return None
    return f"## PAZARTESİ: geçen haftanın değerlendirmesi ({h['bas']} – {h['son']})\n" + " ".join(h["satir"]) + " Türler: " + ", ".join(f"{a} {v['tutan']}/{v['n']}" for a, v in h["tur"].items()) + ". Yatanlar: " + (", ".join(f"{v} {KARAR[k].lower()}" for k, v in h["neden"].items()) or "yok") + \
           f". Düzeltme: {len(h['duzeltme'])}.\nKoordinatör: SISTEM.md \"Haftalık değerlendirme\" bölümünü uygula (data/degerlendirme.json, yorum anahtarı {p})."

def guncelle():
    S = K.oku(os.path.join(K.AUTO, "sonuc.json"), {}); A = {r["kod"]: r for r in K.arsiv_oku()}; OR, HR = kaynak_oran(); gun = str(K.simdi().date())
    TG = {t: [] for t in (*K.TUR, "basket")}; IG = {k: [] for k in ISARET}; Y = []; KP = []; UY = {}; GK = []
    for y in sorted(glob.glob(K.VERI + "/20*.json")):
        d = K.oku(y, {}); g = d.get("date", ""); C = d.get("coupons", []); K.uygula(C, S.get(g, {})); I = {k: [] for k in ISARET}
        if g >= K.KARNE_BAS: GK.append((g, C))
        for c in C:
            bk = "Basket" in c["name"]; gn = c["name"] == K.GENEL; t = "basket" if bk else c.get("tur")
            if t == "tek": t = K.secim_tur(c["items"][0]["p"])      # tek maç, seçiminin türünde sayılır
            for i in c["items"]:
                if i["res"] == "pending" and g == gun and not bk: UY[f"{K.ank(i)}|{i['p']}"] = isaretler(i)
                if i["res"] not in ("won", "lost") or not i.get("pr"): continue
                w = i["res"] == "won"; k = None if bk else kapanis(g, i, OR, HR)
                if k: KP.append(dict(t=t or "", al=K.sayi(i["o"]), son=k, w=w))
                if g >= K.KARNE_BAS and t in TG: TG[t].append((cesit(t, i["p"]), i["pr"] / 100, w, not w and not bk and otopsi(i, A.get(str(i.get("code"))))[0] == "okuma"))
                L = [] if bk else isaretler(i)
                if not gn: [I[q].append((i["pr"] / 100, w)) for q in L]
                if not w:
                    kr, n = ("belirsiz", "Basket istatistiği henüz yorumlanmıyor.") if bk else otopsi(i, A.get(str(i.get("code"))))
                    Y.append(dict(tur=t, gun=g, kupon=c["name"], kod=K.ank(i), m=i["m"], l=i["l"].strip(), p=i["p"], o=i["o"], pr=i["pr"], skor=i["score"], karar=kr, neden=n, isaret=L, kapanis=k))
        for k in IG: IG[k].append((g, I[k])) if I[k] else None
    K.yaz(os.path.join(K.AUTO, "hafta.json"), haftalar(GK, Y, K.oku(os.path.join(K.VERI, "degerlendirme.json"), {}), K.simdi().date()))
    say_ = lambda L: dict(n=len(L), tutan=sum(x["w"] for x in L))
    ay = lambda f: [x for x in KP if f(x["al"] / x["son"] - 1)]
    kp = dict(n=len(KP), dustu=say_(ay(lambda v: v > .004)), ayni=say_(ay(lambda v: abs(v) <= .004)), cikti=say_(ay(lambda v: v < -.004)), ort=round(100 * sum(x["al"] / x["son"] - 1 for x in KP) / len(KP), 2) if KP else None,
              tur={t: [len(v), round(100 * sum(v) / len(v), 2)] for t in (*K.TUR, "genel") if (v := [x["al"] / x["son"] - 1 for x in KP if x["t"] == t])})
    IS = {k: say(IG[k], gun, GUN["isaret"]) | {"ad": ISARET[k]} for k in ISARET}; TR = {t: tur_ozeti(t, TG[t], Y) | {"ad": "Basket" if t == "basket" else K.TUR[t][0]} for t in TG}
    K.yaz(YOL, dict(zaman=K.simdi().isoformat(timespec="minutes"), esik=dict(n=N, z=Z, ders_n=DERS_N, ders_pencere=DERS_PENCERE, isaret_gun=GUN["isaret"]), tur=TR, isaret=IS, sucsuz=SUCSUZ, kapanis=kp, uyari=UY, sayim={k: sum(y["karar"] == k for y in Y) for k in KARAR}, yatan=Y[::-1][:60]))

def durum(gun):
    """Sabah kupon kurulurken: (kural olan işaretler, şüpheli işaretler)"""
    H = K.oku(YOL, {}); ac = lambda D: {k: v["dinlenme"]["bit"] for k, v in D.items() if (q := v.get("dinlenme")) and q["bas"] <= str(gun) <= q["bit"]}
    return set(ac(H.get("isaret", {}))), {k for k, v in H.get("isaret", {}).items() if v.get("suphe")}

def ozet_satirlari():
    H = K.oku(YOL, {})
    if not H: return []
    g2 = str(K.simdi().date() - dt.timedelta(days=2)); sy = lambda v: f"{v['ad']} {v['tutan']}/{v['n']} (beklenen {f1(v['beklenen'])})"
    o = [*(["\n" + p] if (p := pazartesi(K.simdi().date())) else []), "\n## Hata analisti", "Son yatanlar: " + (" · ".join(f"{y['m']} {y['p']}: {KARAR[y['karar']].lower()}, {y['neden']}" for y in H["yatan"] if y["gun"] >= g2) or "yok")]
    if (L := [v for v in H["isaret"].values() if v.get("dinlenme")]): o.append("KURAL, bu işareti taşıyan seçim kupona alınmaz: " + " · ".join(map(sy, L)))
    if (L := [v for v in H["isaret"].values() if v.get("suphe") and not v.get("dinlenme")]): o.append("Şüpheli işaret (kural değil; bunu taşıyan seçimi savunmak için ek gerekçe iste): " + " · ".join(map(sy, L)))
    if (D := dersler()): o.append("Ek kontrol (yanlış okumadan sonra; güveni ve puanı düşürme, bu kontrolü geçen maçı öne al): " + " · ".join(f"{a}: {k}" for a, k in D.items()))
    return o
