"""Editör yorumları (iddaa.com, herkese açık; robots.txt Claude'a adıyla izin veriyor): analizci ve Danışman için iç bilgi.

YAYINLANMAZ (Yusuf, 27.12.2026): metin, editör adı ve isabet sayısı siteye, depoya ya da karneye yazılmaz. Bu yüzden çıktı yolu dışarıdan verilir ve depo içindeki yol reddedilir.
Kullanım: python3 engine/editor.py <depo dışında bir dosya>"""
import collections, json, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
import kupon as K

U = "https://contentv2.iddaa.com/statistics/eventcommentary/{}"
AZ, GUN = 30, 21      # bu kadar sonuçlanmış seçimi olmayan editörün isabeti yorumlanmaz; isabet son kaç günün maçından ölçülür

def cevir(s):
    """'Altı/Üstü 2.5, Üst, 1.77' -> ('2,5 Üst', 1.77). Bizim yazımımızda karşılığı olmayan pazar None."""
    m = re.match(r"(.+), (.+), (\d+(?:\.\d+)?)$", s or "")
    if not m: return None
    a, b, o = m[1].strip(), m[2].strip(), float(m[3]); iy = "İY " if a.startswith("İlk Yarı") and a != "İlk Yarı Sonucu" else ""; a = a.removeprefix("İlk Yarı ") if iy else a
    x = b.replace("0", "X")
    if a in ("Maç Sonucu", "Sonucu") and x in "1X2": return f"{iy}MS {x}", o
    if a == "İlk Yarı Sonucu" and x in "1X2": return f"İY MS {x}", o
    if a == "Çifte Şans" and re.fullmatch(r"[1X2] ve [1X2]", x): return f"{iy}ÇŞ {x.replace(' ve ', '-')}", o
    if a == "Karşılıklı Gol" and b in ("Var", "Yok"): return f"{iy}KG {b}", o
    if (k := re.fullmatch(r"(Ev Sahibi |Deplasman )?(Korner )?Altı/Üstü (\d+\.5)", a)) and b in ("Alt", "Üst"):
        return f"{iy}{ {'Ev Sahibi ': 'Ev ', 'Deplasman ': 'Dep '}.get(k[1], '')}{'Korner ' if k[2] else ''}{k[3].replace('.', ',')} {b}", o
    return None

def al(kod):
    try:      # K.cek kullanılmaz: o, kaynağın durumunu sitedeki kaynaklar sayfasına yazar
        with urllib.request.urlopen(urllib.request.Request(U.format(kod), headers={"User-Agent": "kupon"}), timeout=15) as f: b = f.read()
        return [dict(ad=(x.get("editorName") or "?").strip(), secim=x.get("marketOutcomeInfo") or "", metin=re.sub(r"\s+", " ", x.get("commentText") or "").strip()) for x in json.loads(b).get("data") or []]
    except (OSError, ValueError, AttributeError, TypeError): return None

def topla(kodlar):
    with ThreadPoolExecutor(4) as p: return dict(zip(kodlar, p.map(al, kodlar)))

def karne(A, Y):
    """A: arşiv maçları, Y: {kod: yorumlar} -> {editör: [seçim, tutan, orandan beklenen, 1 birimlik oyunda dönüş]}. Aynı editörün aynı maçtaki aynı seçimi bir kez sayılır."""
    R = collections.defaultdict(lambda: [0, 0, 0., 0.])
    for r in A:
        gor = set()
        for y in Y.get(str(r["kod"])) or []:
            c = cevir(y["secim"])
            if not c or (y["ad"], c[0]) in gor: continue
            gor.add((y["ad"], c[0])); iy = (int(r["iy_ev"]), int(r["iy_dep"])) if str(r["iy_ev"]).isdigit() else None
            v = K.sonucla(c[0], f"{r['ev']} – {r['dep']}", (int(r["ms_ev"]), int(r["ms_dep"])), iy, None, K.ist(r, "korner"))
            if v is None: continue
            for ad in (y["ad"], "HEPSİ"): z = R[ad]; z[0] += 1; z[1] += v; z[2] += .93 / c[1]; z[3] += v * c[1]
    return dict(R)

def yazi(M, Y, R):
    o = ["# Editör yorumları (iddaa.com). İÇ BİLGİ: yayınlanan hiçbir metinde alıntılama, editör ya da site adı verme.", ""]
    if (h := R.get("HEPSİ")): o.append(f"Editörlerin isabeti (son {GUN} gün, kendi skor arşivimizle ölçüldü): {h[1]}/{h[0]} tuttu, oranların beklediği {K.tr(h[2], 1)}, 1 birimlik oyunda {h[0]} → {K.tr(h[3], 1)}. " + ("Örnek az, sonuç çıkarma." if h[0] < 100 else "Orandan belirgin iyi değilse görüşe değil, gerekçedeki habere bak."))
    for k, (ad, S) in M.items():
        L = Y.get(k); o.append(f"\n## {k} {ad} | bizim: {', '.join(S) or 'yedek'}")
        if not L: o.append("Yorum yok." if L is not None else "Alınamadı."); continue
        for y in L:
            z = R.get(y["ad"]); o.append(f"- {y['ad']}" + (f" (isabet {z[1]}/{z[0]}, beklenen {K.tr(z[2], 1)})" if z and z[0] >= AZ else " (isabeti için örnek az)" ) + f": {y['secim']}. {y['metin'][:700]}")
    return "\n".join(o) + "\n"

def ana(yol):
    yol = os.path.realpath(yol)
    if os.path.commonpath([yol, os.path.realpath(K.KOK)]) == os.path.realpath(K.KOK): sys.exit("Editör yorumları depoya yazılmaz; depo dışında bir yol ver.")
    gun = K.simdi().date(); D = K.oku(os.path.join(K.AUTO, f"{gun}.json"), {}); M = {}
    for i in [i for c in K.oku(os.path.join(K.VERI, f"{gun}.json"), {}).get("coupons", []) + D.get("coupons", []) + D.get("basket", []) for i in c["items"]]:
        S = M.setdefault(str(i["code"]), (i["m"], []))[1]; S.append(i["p"]) if i["p"] not in S else None
    for i in D.get("yedek", []): M.setdefault(str(i["code"]), (i["m"], []))
    bas = str(gun - K.dt.timedelta(days=GUN)); A = [r for r in K.arsiv_oku() if str(r["kod"]).isdigit() and r["tarih"] >= bas and re.match(rf"({K.LIG[1]})\s*(,|$)", r["lig"])]
    Y = topla([*M, *[str(r["kod"]) for r in A if str(r["kod"]) not in M]]); R = karne(A, Y)
    with open(yol, "w", encoding="utf8") as f: f.write(yazi(M, Y, R))
    print(f"{sum(bool(Y.get(k)) for k in M)}/{len(M)} maçta editör yorumu var; {len(A)} geçmiş maç tarandı → {yol}"); return R

if __name__ == "__main__":
    ana(sys.argv[1]) if len(sys.argv) == 2 else sys.exit(__doc__)
