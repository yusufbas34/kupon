"""python3 engine/test_kupon.py : sonuç işleyiciyi arşivdeki gerçek kuponlarla karşılaştırır."""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kupon as K
from kupon import sonucla, VERI
ok = kotu = bos = 0
for f in sorted(glob.glob(VERI + "/20*.json")):
    for c in json.load(open(f, encoding="utf8"))["coupons"]:
        for i in c["items"]:
            ft = re.search(r"MS (\d+)-(\d+)", i["score"]) or re.match(r"(\d+)-(\d+)$", i["score"])
            if i["res"] not in ("won", "lost") or not ft: continue
            iy = re.search(r"İY (\d+)-(\d+)", i["score"])
            v = sonucla(i["p"], i["m"], tuple(map(int, ft.groups())), tuple(map(int, iy.groups())) if iy else None)
            if v is None: bos += 1; print("elle:", i["p"])
            elif v == (i["res"] == "won"): ok += 1
            else: kotu += 1; print("UYUŞMUYOR", f[-15:-5], i["m"], i["p"], i["score"], i["res"])
print(f"{ok} doğru, {kotu} uyuşmuyor, {bos} elle bakılacak")
# kurallar: ilk yarı korneri, Nesine'de olmayan dış oran, basket geçmişi
def esit(a, b, ad):
    global kotu
    if a != b: kotu += 1; print("HATA", ad, a, b)
esit(sonucla("İY Korner 4,5 Üst", "A – B", (0, 0), (0, 0), (3, 2)), True, "korner üst")
esit(sonucla("İY Korner 4,5 Alt", "A – B", (3, 2), (1, 0), (3, 2)), False, "korner alt")
esit(sonucla("İY Korner 4,5 Üst", "A – B", (3, 2), (1, 0)), None, "korner verisi yok")
esit(sonucla("İY 0,5 Üst", "A – B", (1, 0), (0, 0)), False, "İY gol")
if abs(sum(K.korner_p(4.7, 4.5, y) for y in ("Alt", "Üst")) - 100) > 1e-9 or not 45 < K.korner_p(4.7, 4.5, "Üst") < 55: kotu += 1; print("HATA korner_p")
pz = lambda id_, mst, sov, *o: dict(MTID=id_, MST=mst, SOV=sov, MS=1, MBS=1, OCA=[dict(N=n, O=v) for n, v in enumerate(o, 1)])
e = dict(HN="A", AN="B", MA=[pz(1, 1, 0, 1.5, 4, 6), pz(11, 101, 1.5, 3.2, 1.25), pz(218, 49, 4.5, 1.9, 1.5)])
av = {"Avrupa piyasası": {"ms": {"0": .62, "1": .22, "2": .16}, "au": {"3.5": .3, "1.5": .75}, "oran": {"1": 1.52, "X": 4.2, "2": 6, "3.5 Under": 1.4, "3.5 Over": 3, "1.5 Over": 1.27, "1.5 Under": 3.8}}}
S = {s["p"]: s for s in K.secenekler(e, None, None, av)}
esit(S["3,5 Alt"]["dn"], True, "Nesine'de olmayan"); esit(S["3,5 Alt"]["o"], 1.4, "dış oran"); esit(S["1,5 Üst"]["dn"], False, "Nesine'de olan"); esit(S["1,5 Üst"]["xo"], "1,27", "yan dış oran")
esit(any("Korner" in p for p in S), False, "korner geçmişi yokken korner"); esit("İY Korner 4,5 Üst" in {s["p"] for s in K.secenekler(e, None, kor={"toplam": 10})}, True, "korner geçmişi varken")
z = dict(h=[["2026-12-01", k % 2, 110 + k, 100] for k in range(12)], a=[["2026-12-01", k % 2, 100, 108 + k] for k in range(12)]); b = K.basket_beklenti(z)
esit([K.basket_p(b, "ms", 0, 1) > 90, K.basket_p(b, "hnd", -30.5, 1) < 10, K.basket_p(b, "ust", 190.5, 2) > 90, round(K.basket_p(b, "dep", 100.5, 1) + K.basket_p(b, "dep", 100.5, 2))], [True, True, True, 100], "basket_p")
esit([x[1:] for x in K.basket_tutma(dict(HN="A", AN="B"), z, "hnd", -5.5, 1)], [(12, 12), (12, 12)], "basket_tutma"); esit(K.basket_beklenti(dict(h=z["h"][:5], a=z["a"])), None, "az maç")
D = K.dis; a = {"ms": {"0": .5, "1": .25, "2": .25}, "au": {"2.5": .55}, "oran": {"1": 1.9, "2.5 Over": 1.75}}; a["plam"] = D.gol_coz(a)
esit([abs(D.ihtimal({"lam": a["plam"]}, *z) - v) < 2.5 for z, v in ((("ms", 0, "1"), 50), (("ms", 0, "2"), 25), (("ust", 2.5, "Üst"), 55))], [True] * 3, "gol_coz")
esit([D.yazilan_oran(a, "MS 1 (A)"), D.yazilan_oran(a, "2,5 Üst"), D.yazilan_oran(a, "İY Korner 4,5 Üst"), D.yazilan_oran(None, "MS 1")], [(1.9, None), (1.75, None), (None, None), (None, None)], "yazilan_oran")
esit([D.yazilan_oran(a, "3,5 Alt")[0], 1.2 < D.yazilan_oran(a, "3,5 Alt")[1] < 1.6], [None, True], "hesaplanan dış oran")
print("kural testleri tamam" if not kotu else f"{kotu} hata")
sys.exit(bool(kotu))
