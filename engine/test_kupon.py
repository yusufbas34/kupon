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
esit(S["İY Korner 4,5 Üst"]["pa"], None, "korner geçmişi yokken yalnızca piyasa"); esit("İY Korner 4,5 Üst" in {s["p"] for s in K.secenekler(e, None, kor=K.KOR_ORAN)}, True, "korner geçmişi varken")
z = dict(h=[["2026-12-01", k % 2, 110 + k, 100] for k in range(12)], a=[["2026-12-01", k % 2, 100, 108 + k] for k in range(12)]); b = K.basket_beklenti(z)
esit([K.basket_p(b, "ms", 0, 1) > 90, K.basket_p(b, "hnd", -30.5, 1) < 10, K.basket_p(b, "ust", 190.5, 2) > 90, round(K.basket_p(b, "dep", 100.5, 1) + K.basket_p(b, "dep", 100.5, 2))], [True, True, True, 100], "basket_p")
esit([x[1:] for x in K.basket_tutma(dict(HN="A", AN="B"), z, "hnd", -5.5, 1)], [(12, 12), (12, 12)], "basket_tutma"); esit(K.basket_beklenti(dict(h=z["h"][:5], a=z["a"])), None, "az maç")
D = K.dis; a = {"ms": {"0": .5, "1": .25, "2": .25}, "au": {"2.5": .55}, "oran": {"1": 1.9, "2.5 Over": 1.75}}; a["plam"] = D.gol_coz(a)
esit([round(t * D.torpu(t, 3), 2) for t in (2, 3, 4)], [2.2, 3.0, 3.8], "gol tahmininin uçları lig ortalamasına yaklaşır")
esit([abs(D.ihtimal({"lam": a["plam"]}, *z) - v) < 2.5 for z, v in ((("ms", 0, "1"), 50), (("ms", 0, "2"), 25), (("ust", 2.5, "Üst"), 55))], [True] * 3, "gol_coz")
esit([D.yazilan_oran(a, "MS 1 (A)"), D.yazilan_oran(a, "2,5 Üst"), D.yazilan_oran(a, "İY Korner 4,5 Üst"), D.yazilan_oran(None, "MS 1")], [(1.9, None), (1.75, None), (None, None), (None, None)], "yazilan_oran")
esit([D.yazilan_oran(a, "3,5 Alt")[0], 1.2 < D.yazilan_oran(a, "3,5 Alt")[1] < 1.6], [None, True], "hesaplanan dış oran")
# 26.12.2026: maç korneri, takım korneri, türe göre kupon, puan, oran takibi, sezon arşivi
esit([sonucla("Korner 9,5 Üst", "A – B", (1, 0), (0, 0), None, (6, 4)), sonucla("Dep Korner 4,5 Üst", "A – B", (1, 0), (0, 0), None, (6, 4)), sonucla("Ev Korner 4,5 Üst", "A – B", (1, 0), (0, 0), None, (6, 4)), sonucla("Korner 9,5 Üst", "A – B", (1, 0), (0, 0))], [True, False, True, None], "maç korneri")
def pk(kod, p, o, pr): return dict(code=kod, p=p, o=K.tr(o), pr=pr, m=f"T{kod} – R{kod}", t="18:00", l="x", why=[])
import datetime as dt
_l = K.lab_duzelt({"lambda_home": 2.03, "lambda_away": 1.19, "ms": {"1": .573, "0": .21, "2": .217}})
esit([round(K.model_p(_l, "ms", 0, "1"), 1), round(K.model_p(_l, "ms", 0, "X"), 1), round(K.model_p(_l, "cs", 0, "X-2"), 1), K.lab_duzelt({"a": 1})], [57.3, 21.0, 42.7, {"a": 1}], "iddaa-lab ms anahtarları")
esit([K.sonucla(p, "A – B", (2, 1), (1, 0)) for p in ("MS X", "KG Yok", "Dep 1,5 Alt", "2,5 Üst")], [False, False, True, True], "canlı öneri seçimleri")
_g = lambda c, p, o, pm, pa: dict(code=c, p=p, o=o, pr=pm, pm=pm, pa=pa, xo=None, xf=None, dn=False)
GK, GY, _ = K.genel_kur([_g(1, "3,5 Üst", "2,40", 38, 45), _g(2, "Korner 10,5 Üst", "2,00", 45, 58), _g(3, "KG Var", "1,70", 55, 50), _g(3, "2,5 Üst", "1,70", 55, 70), _g(4, "İY Korner 4,5 Üst", "1,90", 48, 60), _g(5, "Korner 9,5 Üst", "2,00", 45, None)], K.dt.date(2026, 12, 29))
esit([sorted(i["code"] for i in GK["items"]), len({K.g_grup(i["p"]) for i in GK["items"]}), GK["odd"], [i["code"] for i in GY]], [[1, 2, 4], 3, "9,12", [3, 5]], "sürpriz kupon: performansı güçlü üç maç")
esit([[K.g_grup(p) for p in K.G_GUC], any(p.startswith(("MS", "ÇŞ", "Ev", "Dep")) for p in K.G_GUC)], [["gol", "gol", "kg", "iygol", "korner", "korner", "iykorner"], False], "sürpriz kuponda taraf yok")
esit(K.genel_kur([_g(1, "KG Var", "1,80", 50, 58)], K.dt.date(2026, 12, 26))[0], None, "sürpriz kupon: 3 maç yoksa kurulmaz")
esit(K.ank({"code": 5, "k": "g5"}) + K.ank({"code": 5}), "g55", "anahtar")
C, Yd = K.kupon_kur({"gol": [pk(1, "1,5 Üst", 1.1, 78), pk(2, "1,5 Üst", 1.12, 76), pk(3, "1,5 Üst", 1.15, 72)], "korner": [pk(1, "Korner 8,5 Üst", 1.2, 75), pk(4, "İY Korner 3,5 Üst", 1.2, 75)], "sonuc": [pk(2, "ÇŞ 1-X", 1.1, 80)]}, dt.date(2026, 12, 27))
kd = [i["code"] for c in C for i in c["items"]]
esit([sorted(c["name"] for c in C), len({(i["code"], i["p"]) for c in C for i in c["items"]}) == len(kd), sorted(K.ank(i) for c in C for i in c["items"])], [["1,5 Üst Kuponu 1", K.TEK, "Korner Kuponu 1"], True, ["1", "2", "4", "r1", "t2"]], "kupon_kur: aynı maç farklı bahisle iki kuponda, anahtarı ayrı")
esit([[i["code"] for i in c["items"]] for c in C if c["tur"] == "gol"], [[1, 2]], "her tür en güçlü maçını alır")
_tk = lambda c, p, o, pr, mbs=1: pk(c, p, o, pr) | {"mbs": mbs}
_T, _Y = K.kupon_kur({"gol": [_tk(1, "1,5 Üst", 1.1, 78), _tk(2, "1,5 Üst", 1.12, 76), _tk(3, "1,5 Üst", 1.15, 75, 2), _tk(5, "1,5 Üst", 1.07, 75), _tk(7, "1,5 Üst", 1.14, 71), _tk(8, "1,5 Üst", 1.2, 74, 2)], "korner": [], "sonuc": [_tk(6, "MS 1", 1.2, 72), _tk(3, "ÇŞ 1-X", 1.12, 71)]}, dt.date(2026, 12, 27))
_t = [c for c in _T if c["name"] == K.TEK]
esit([len(_t), len(_t[0]["items"]), _t[0]["items"][0]["mbs"], _t[0]["conf"] == _t[0]["items"][0]["pr"], (_t[0]["items"][0]["code"], _t[0]["items"][0]["p"]) in {(i["code"], i["p"]) for c in _T if c["name"] != K.TEK for i in c["items"]} | {(i["code"], i["p"]) for i in _Y}], [1, 1, 1, True, False], "günün tek maçı: boşta kalan maç, MBS 1, yedekte tekrar yok")
esit(len({K.ank(i) for i in [i for c in _T for i in c["items"]] + _Y}), len([i for c in _T for i in c["items"]] + _Y), "kupon ve yedek anahtarları benzersiz")
_dp = K.dan_puan; K.dan_puan = lambda g: {"1": [4, "pas", "x"], "2": [6, "kucuk", "y"], "3": [9, "oyna", "z"], "g4": [9, "oyna", "z"]}
_ik = lambda k, ad, r, kim="ajan": dict(id="d" + k, name=ad, conf=70, items=[{"k": k}], puan={"risk": [r, "n", kim]})
_iq = K.ikili("2026-12-30", [_ik("1", "A", 7), _ik("2", "B", 5.5), _ik("3", "C", 9, "hesap"), _ik("g4", K.GENEL, 9), _ik("5", "D", 9)])
esit([_iq["ad"], _iq["puan"], _iq["bakilan"], _iq["toplam"], K.ikili("2026-12-30", [_ik("5", "D", 9)])], ["B", 5.75, 2, 4, None], "Danışman ve risk uzmanının ortak seçimi"); K.dan_puan = _dp
esit([K.tek_olur({"mbs": 2, "pr": 80, "o": "1,20"}), K.tek_olur({"mbs": 1, "pr": 69, "o": "1,20"}), K.tek_olur({"mbs": 1, "pr": 80, "o": 1.05}), K.tek_olur({"mbs": 1, "pr": 80, "o": 1.08}), K.tek_olur({"mbs": 1, "pr": 70, "o": "1,10"}), K.secim_tur("Korner 7,5 Üst"), K.secim_tur("ÇŞ 1-2")], [False, False, False, True, True, "korner", "sonuc"], "tek maç şartları")
P = K.puanla(C[0], {"puan": {str(C[0]["items"][1]["code"]): {"risk": [12, "x"], "analizci": ["bozuk"], "veri": [9, "ajan yazamaz"]}}}, {})
esit([P["risk"], P["analizci"][2], P["veri"][0], P["skor"][0], "sef" in P], [[10, "x", "ajan"], "hesap", 4, 5, False], "puanla")
import hareket, sezon
t0 = dt.datetime(2026, 12, 27, 10, tzinfo=K.TSI); ev = lambda o: dict(e, C=9, GT=1, _t=t0 + dt.timedelta(hours=5), _l="İngiltere Premier Lig", MA=[pz(11, 101, 1.5, 3.2, o)])
H = hareket.isle([ev(1.25)], t0, {}); H = hareket.isle([ev(1.25)], t0, H); H = hareket.isle([ev(1.12)], t0, H)
esit([(x["p"], x["ilk"], x["son"], x["dus"]) for x in H["dusen"]] + [len(H["mac"]["9"]["o"]["1,5 Üst"])], [("1,5 Üst", 1.25, 1.12, 10.4), 2], "oran takibi")
esit(hareket.isle([], t0, H)["izlenen"], 0, "başlayan maç düşer")
import csv, tempfile, nba
with tempfile.TemporaryDirectory() as td:
    t1 = t0 + dt.timedelta(hours=5); kn = [hareket.arsivle(t0, H, td), hareket.arsivle(t1, H, td), hareket.arsivle(t1, H, td)]
    with open(td + "/kapanis-2026-12.csv", encoding="utf8", newline="") as h: kr = [r for r in csv.DictReader(h) if r["secim"] == "1,5 Üst"]
esit([kn, kr], [[0, 1, 0], [dict(kod="9", tarih="2026-12-27", dk="300", secim="1,5 Üst", ilk="1.25", son="1.12")]], "kapanış arşivi: başlayan maç bir kez yazılır")
bk = lambda z, s: (hareket.bakis(H | {"zaman": (t0 + dt.timedelta(minutes=z)).isoformat()}, t0 + dt.timedelta(minutes=s)) - t0).total_seconds() / 60
esit([bk(0, 5), bk(275, 280), bk(285, 286)], [30, 292, 315], "oran bakış saati: yarım saatte bir, maçtan 8 dakika önce")
nt = nba.oku_yanit({"data": {"groups": [{"team": {"displayName": x}, "injuries": [{"athlete": {"displayName": "O", "position": "G"}, "status": "Day-To-Day", "bodyPart": "Knee"}]} for x in ("Los Angeles Lakers", "LA Clippers", "Oklahoma City Thunder", "New York Knicks")]}})
esit([nba.takim(nt, x) for x in ("LA Lakers", "LA Clippers", "Oklahoma", "New York", "LA")], ["Los Angeles Lakers", "LA Clippers", "Oklahoma City Thunder", "New York Knicks", None], "NBA takım adı")
esit(nba.satirlar({"zaman": "2026-12-28T06:00+03:00", "takim": nt}, [("Oklahoma", "Utah", t0)])[1:], ["Oklahoma: O (G) şüpheli, Knee", "Utah: eksik bildirilmemiş"], "NBA eksik satırı")
A = [[f"2026-10-0{n}", f"D2|2026-10-0{n}|{a}|{b}", "x", a, b, "0", "0", h, d, "", "", ""] for n, a, b, h, d in ((1, "FC X", "Y", "2", "1"), (2, "Z", "FC X", "0", "0"), (3, "FC X", "Q", "3", "0"), (4, "W", "FC X", "1", "4"))]; ad = {}
sezon.ogren(A, ad, [("Iks", "2026-10-01", True, 2, 1), ("Iks", "2026-10-02", False, 0, 0), ("Iks", "2026-10-03", True, 3, 0), ("Iks", "2026-10-04", False, 4, 1)]); esit(ad, {"D2|FC X": "Iks"}, "takım adını sonuçlardan öğrenme")
oo = lambda b, t, l, v, tot=None: dict(bookmaker_id=b, market_id=t, label=l, value=v, total=tot, name=None, stopped=False)
F, Q, n = D.sm_oran([oo(2, 69, "Over", "1.80", "9.5"), oo(2, 69, "Under", "2.00", "9.5"), oo(3, 69, "Over", "1.90", "9.5"), oo(2, 74, "1", "1.72", "Over 4.5"), oo(2, 74, "1", "2.00", "Under 4.5"), oo(2, 80, "Over", "1.20", "1.5"), oo(2, 80, "Under", "4.50", "1.5"), oo(2, 80, "Over", "1.9", "2")])
esit([F["kor 9.5 Üst"], round(Q["evkor 4.5 Üst"], 3), sorted(F)[-1], n, "ust 2 Üst" in F], [1.8, .538, "ust 1.5 Üst", 1, False], "sm_oran")
av2 = {"Avrupa piyasası": D.kat({}, dict(o=F, pd=Q, n=n))}; S2 = {s["p"]: s for s in K.secenekler(dict(HN="A", AN="B", MA=[]), None, None, av2)}
esit([S2["Korner 9,5 Üst"]["dn"], S2["Korner 9,5 Üst"]["o"], S2["1,5 Üst"]["o"]], [True, 1.8, 1.2], "Nesine'de olmayan korner dışarıdan")
X_ = dict(lambda_home=1.5, lambda_away=1.1, ms={"0": .5, "1": .25, "2": .25}, kg={"Var": .5, "Yok": .5}, au25={"Üst": .5, "Alt": .5}, scores=[])
K.skorlar = lambda x: "-"
for x_ in (None, X_):
    for s_ in K.secenekler(dict(e, _t=t0, _l="x", C=9), x_, None, av2, None)[:40]: K.futbol_item(dict(e, _t=t0, _l="x", C=9, T="18:00"), x_, [s_], t0, [], {}, [])
_k = lambda ad, st, **p: dict(id=ad, name=ad, status=st, conf=60, odd="1,20", items=[dict(code=1)], puan={a: [v, "", "ajan"] for a, v in p.items()})
K.dan_puan = lambda g: {}
AK, OK_ = K.ajan_karne([("2026-12-25", [_k("a", "won", risk=6, analizci=5), _k("b", "lost", risk=4, analizci=5), _k("c", "lost", risk=7), _k(K.GENEL, "lost", risk=9)], _k("a", "won"))])
esit([AK["risk"]["cift"], AK["risk"]["dogru"], AK["risk"]["ilk_n"], AK["risk"]["ilk_tutan"], AK["analizci"]["dogru"], AK["analizci"]["ilk_n"], OK_["tutan"], OK_["donus"]], [2, 1, 1, 0, .5, 0, 1, 1.2], "ajan karnesi")
import bsd, os as _os
_os.environ["BSD_KEY"] = "x"; _t = K.dt.datetime(2026, 12, 27, 17, tzinfo=K.TSI); _z = lambda d, L: dict(lineup_status=d, unavailable_players={"home": [dict(name="Ali", status="suspended")], "away": []}, lineups={s: dict(formation="4-4-2", players=[dict(short_name=x) for x in L]) for s in ("home", "away")})
_kd = ["predicted", ["A", "B"]]
def _cek(ad, u, h):
    return json.dumps({"results": [dict(id=1, home_team="Coventry City", away_team="Chelsea", home_team_id=1, away_team_id=2, event_date="2026-12-27T14:00:00Z"), dict(id=2, home_team="Coventry City", away_team="Chelsea", event_date="2026-12-27T18:00:00Z")]} if "/events/?" in u else _z(*_kd) if "lineups" in u else {}).encode()
_Y = bsd.bul(_cek, {7: ("Coventry", "Chelsea", _t), 8: ("Genk", "Gent", _t)}); _m = dict(h="Coventry", a="Chelsea", bas=_t.isoformat())
bsd.guncelle(_cek, _m, _Y["7"], _t - K.dt.timedelta(hours=5)); _kd[:] = ["confirmed", ["A", "C"]]; bsd.guncelle(_cek, _m, _Y["7"], _t - K.dt.timedelta(hours=4)); _ara = _m["bsd"]["durum"]; bsd.guncelle(_cek, _m, _Y["7"], _t - K.dt.timedelta(minutes=50))
esit([list(_Y), _Y["7"]["id"], _m["bsd"]["eksik"]["h"], _ara, _m["bsd"]["durum"], _m["bsd"]["surpriz"]["h"]], [["7"], 1, ["Ali (cezalı)"], "tahmini", "açıklandı", ["B"]], "BSD eşleme ve kadro")
import hata, korner
_m = lambda n, h, a: dict(id=n, event_date=f"2026-08-{n:02}T18:00:00+00:00", home_team_id=h, away_team_id=a, home_team=f"Takım{h}ville", away_team=f"Takım{a}ville")
_D = {"lig": {}, "takim": {}}
for n in range(1, 7): korner.isle(_D, 11, _m(n, 1, 2), [6, 4])
korner.isle(_D, 11, _m(7, 2, 1), [None, 3])
esit([_D["takim"]["1"]["g"], _D["takim"]["2"]["dep"], _D["takim"]["2"]["ev"], _D["lig"]["11"]["imlec"][1], korner.kay([20, 5.0], [7], 20), korner.kay([2, 4.0], [7], 20)], [[6, 6.0, 4.0], [6, 4.0, 6.0], [0, 0, 0], 7, [21, 5.1], [3, 5.0]], "korner ortalaması")
_e = dict(HN="Takım1ville", AN="Takım2ville", _l="Türkiye Süper Lig", C=1); K.KRN = _D
esit([[round(v, 2) for v in K.korner_beklenti([], _e)], K.birlestir([], _e)["korner"]["n"], K.korner_beklenti([], _e | {"AN": "Bilinmeyen"}), K.korner_beklenti([], _e | {"_l": "Mısır 2. Lig"})], [[6.2, 3.83], [5, 5, 5, 5], None, None], "BSD korner beklentisi"); K.KRN = {}
import datetime as _dt, tempfile      # sahte BSD: 60 maç, 45 istekten sonra hak bitiyor, ertesi gün kaldığı yerden sürüyor
korner.YOL = tempfile.mktemp(); _say = [0]; _lig, korner.LIG = korner.LIG, korner.LIG[:1]
def _al(y, sinir=[45]):
    _say[0] += 1
    if _say[0] == 60: sinir[0] = 999
    if _say[0] > sinir[0]: raise korner.Doldu()
    return {"stats": {"home": {"corner_kicks": 6}, "away": {"corner_kicks": 4}}} if "/stats/" in y else {"results": [_m(k % 28 + 1, k % 7, 7 + k % 5) | dict(id=k, status="finished") for k in range(60)], "next": None}
_g, korner.al = korner.al, _al; _t = lambda g: _dt.datetime(2026, 12, g, 2, tzinfo=_dt.timezone.utc)
a = korner.guncelle(_t(28))["lig"]["11"]["ort"][0]; b = korner.guncelle(_t(28))["lig"]["11"]["ort"][0]; _say[0] = 59; c = korner.guncelle(_t(29)); d = korner.guncelle(_t(29))["gunluk"][1]
esit([a, b, c["lig"]["11"]["ort"], c["gunluk"], d], [40, 40, [60, 6.0, 4.0], ["2026-12-29", 21], 21], "korner güncellemesi"); os.remove(korner.YOL); korner.al, korner.LIG = _g, _lig
_i = lambda p, **k: dict(p=p, o="1,10", pr=77, pm=77, why=[], t="15:30", code=5) | k; _r = lambda i, h=0, a=0: dict(ist=i, ms_ev=h, ms_dep=a)
esit([hata.otopsi(_i(p), r)[0] for p, r in (("1,5 Üst", _r("121:1.60/1.10")), ("1,5 Üst", _r("121:0.23/0.56")), ("1,5 Üst", _r("6:3/3")), ("ÇŞ 1-2", _r("121:1.0/1.1")), ("ÇŞ 1-2", _r("121:2.9/1.1")), ("ÇŞ 1-X", _r("121:0.5/1.9", 0, 2)), ("ÇŞ X-2", _r("121:0.5/1.9", 1, 0)), ("Korner 10,5 Üst", _r("1:2/8")), ("Korner 13,5 Alt", _r("1:10/9")), ("3,5 Alt", _r("121:3.1/1.9", 3, 2)), ("İY KG Yok", _r("121:1/1")), ("1,5 Üst", None))],
     ["sans", "okuma", "arada", "okuma", "sans", "okuma", "sans", "sans", "okuma", "okuma", "belirsiz", "belirsiz"], "yatan seçimin nedeni")
esit([hata.isaretler(_i("1,5 Üst", pl=68, vt=70)), hata.isaretler(_i("Korner 7,5 Üst", o="1,07", dn=True, why=["Korner beklentisi: A 4,0, B 4,2, maç geneli 8,2, ilk yarı 3,7.", "Kadro: güncel haber bulunamadı."])), hata.isaretler(_i("1,5 Üst", why=["Kadro ve sakatlık (BSD): A: bildirilen eksik yok"]))], [["ayrisma"], ["haber", "korner", "oran", "dn"], []], "hata işaretleri")
_g = lambda n, tut: [(f"2027-01-{k+1:02}", [(.77, k % 10 < tut)]) for k in range(n)]
_w = lambda m, g: dict(why=[f"iddaa·lab modeli: beklenen gol {m}, bu seçim %77,0.", f"Gol birleşik (son 20 maç ve lig ortalaması): beklenen toplam {g} (1,4 + 1,5) → 1,5 üst %77."])
_k = lambda t: dict(why=[f"Korner birleşik: beklenen toplam {t} (5,0 + 5,0) → 7,5 üst %77."])
esit([hata.ders_gecer("Maçta 1,5 Üst", _i("1,5 Üst", **_w("1,45 – 1,55", "2,8"))), hata.ders_gecer("Maçta 1,5 Üst", _i("1,5 Üst", **_w("1,45 – 1,45", "2,9"))), hata.ders_gecer("Maçta 1,5 Üst", _i("1,5 Üst")),
      hata.ders_gecer("Korner Üst", _i("Korner 7,5 Üst", **_k("10,0"))), hata.ders_gecer("Korner Alt", _i("Korner 13,5 Alt", **_k("11,1"))), hata.ders_gecer("ÇŞ 1-2", _i("ÇŞ 1-2", pl=71, vt=90)), hata.ders_gecer("ÇŞ 1-2", _i("ÇŞ 1-2", pl=78, vt=73))], [False, True, False, True, False, False, True], "ek hata kontrolü")
esit([K.siralama(dict(p=p, pr=76, vt=86)) for p in ("ÇŞ 1-2", "1,5 Üst", "Ev Korner 4,5 Üst")] + [hata.isaretler(_i(p, vt=70)) for p in ("1,5 Üst", "Korner 13,5 Alt")], [76, 76, 81, [], ["veri"]], "takımların tutturma oranı yalnızca kornerde sayılır")
esit([x["code"] for x in sorted([dict(code=1, p="1,5 Üst", o="1,10", pr=77, vt=None), dict(code=2, p="1,5 Üst", o="1,08", pr=80, vt=None, dn=True)], key=K.sira)], [2, 1], "dış oranlı seçim güveniyle sıralanır")
import guc
gc_o, gc_T = guc.puanla([("a", "b", 3, 0), ("c", "d", 1, 1), ("b", "a", 0, 2), ("d", "c", 1, 1)] * 40); gc_D = dict(gun="2027-01-01", lig={"1": dict(ort=gc_o, takim={"Arsenal": gc_T["a"], "Chelsea": gc_T["b"]})}); gc_g = K.dt.date(2027, 1, 3)
gc_h, gc_a = guc.beklenti(gc_D, "Arsenal", "Chelsea", "İngiltere Premier Lig", gc_g); esit(gc_h > 1.6 > .8 > gc_a, True, "güçlü takımın beklentisi yüksek")
esit([guc.beklenti(gc_D, "Arsenal", "Chelsea", "İngiltere Premier Lig", K.dt.date(2027, 1, 20)), guc.beklenti(gc_D, "Arsenal", "Yok FK", "İngiltere Premier Lig", gc_g), guc.beklenti({}, "a", "b", "x", gc_g)], [None] * 3, "güç puanı eskiyse ya da takım yoksa kullanılmaz")
gc_p = K.sonuc_p(1.4, 1.2); esit([round(sum(gc_p.values()), 6), round(gc_p["1"], 2)], [1.0, .28], "beraberlik düzeltmesi")
gc_u = lambda a, b: [s["p"] for s in K.ust_guclu([dict(p="ÇŞ 1-2", pr=a), dict(p="1,5 Üst", pr=b), dict(p="ÇŞ 1-X", pr=70)])]
esit([gc_u(76, 76), gc_u(77, 76), len(K.ust_guclu([dict(p="ÇŞ 1-2", pr=70)]))], [["1,5 Üst", "ÇŞ 1-X"], ["ÇŞ 1-2", "1,5 Üst", "ÇŞ 1-X"], 1], "1,5 Üst güçlüyse ÇŞ 1-2 seçilmez")
import editor
_s = lambda s: K.dt.datetime(2027, 1, 1, s, 30, tzinfo=K.TSI)
esit([K.taslak_sabit({}, _s(9), False), K.taslak_sabit({"coupons": []}, _s(3), False), K.taslak_sabit({"coupons": []}, _s(3), True), K.taslak_sabit({"coupons": []}, _s(6), False), K.taslak_sabit({"coupons": []}, _s(18), False)], [False, False, True, True, True], "gün içinde yeni kupon üretilmez")
esit([(editor.cevir(s) or [None])[0] for s in ("Maç Sonucu, 0, 3.33", "Çifte Şans, 0 ve 2, 1.75", "Karşılıklı Gol, Var, 1.45", "Ev Sahibi Altı/Üstü 1.5, Üst, 1.55", "İlk Yarı Altı/Üstü 1.5, Üst, 2.15", "İlk Yarı Sonucu, 2, 1.43", "Handikap 1:0, 2, 1.48", "Toplam Gol, 2-3 gol, 1.78", "")], ["MS X", "ÇŞ X-2", "KG Var", "Ev 1,5 Üst", "İY 1,5 Üst", "İY MS 2", None, None, None], "editör seçimini çevirme")
try: editor.ana(os.path.join(K.KOK, "data", "x.md")); esit(1, 0, "editör yorumu depoya yazılmaz")
except SystemExit: pass
_c = lambda ad, *I: dict(name=ad, odd="1,20", conf=60, status="pending", items=[dict(code=k, m="A – B", p=p, pr=75, res="pending", score="") for k, p in I])
_x = K.taslak_karne({"2027-01-01": {"coupons": [_c("Korner Kuponu 1", (1, "MS 1"), (2, "MS 1")), _c("Korner Kuponu 2", (3, "MS 1"), (4, "MS 1")), _c(K.GENEL, (9, "MS 2"))]}}, {"2027-01-01": [_c("Korner Kuponu 1", (1, "MS 1"), (5, "MS 1"))]}, {"2027-01-01": {f"{k}|MS 1": dict(res=v, score="") for k, v in ((1, "won"), (2, "lost"), (3, "won"), (5, "won"))}})
esit([[_x["secim"][k][q] for q in ("n", "tutan", "bekleyen")] for k in ("ortak", "cikan", "giren")] + [[_x["kupon"][k]["n"], _x["kupon"][k]["tutan"]] for k in ("taslak", "yayin")] + [_x["onde"]], [[1, 1, 0], [2, 1, 1], [1, 1, 0], [1, 0], [1, 1], False], "taslak ile yayın karşılaştırması")
_t = lambda *q: {a: bool(c["ders"]) for a, c in hata.tur_ozeti("sonuc", [("ÇŞ 1-2", .77, not x, x) for x in q], [])["cesit"].items()}["ÇŞ 1-2"]
esit([_t(1, 0, 0), _t(1, 1), _t(1, 1, *[0] * 8), _t(1, 1, *[0] * 9), hata.cesit("sonuc", "ÇŞ X-2"), hata.cesit("gol", "Ev 1,5 Üst"), hata.cesit("basket", "MS 2 (Memphis kazanır)")], [False, True, True, False, "ÇŞ 1-X ve X-2", "Takım ya da ilk yarı 1,5 Üst", "Basket maç sonucu"], "ek kontrol ne zaman gelir")
esit([hata.say(_g(19, 3), "2027-01-20", 14)["dinlenme"], (_s := hata.say(_g(20, 5), "2027-01-21", 14))["dinlenme"], _s["son_n"], hata.say(_g(20, 5), "2027-02-04", 14)["dinlenme"], hata.say(_g(28, 8), "2027-01-29", 14)["dinlenme"], hata.say(_g(9, 5), "2027-01-10", 14)["suphe"]],
     [None, dict(bas="2027-01-21", bit="2027-02-03", n=20, tutan=10, beklenen=15.4), 0, None, None, True], "hata kuralı")
_O = lambda s: ({"2026-12-27": {"5|1,5 Üst": dict(son=1.08, zaman=f"2026-12-27T{s}+03:00")}}, {"2026-12-27": {"5|1,5 Üst": [1.05, "2026-12-27T09:00+03:00"]}})
esit([hata.kapanis("2026-12-27", _i("1,5 Üst"), *_O("15:11")), hata.kapanis("2026-12-27", _i("1,5 Üst"), *_O("11:00")), hata.kapanis("2026-12-27", _i("1,5 Üst", t="01:30"), *_O("23:41")), hata.kapanis("2026-12-27", _i("KG Var"), *_O("15:11"))], [1.08, None, 1.08, None], "kapanış oranı")
esit([i["n"] for i in sorted([dict(n=1, pr=80, o="1,10", _hata=["ders"]), dict(n=2, pr=71, o="1,10"), dict(n=3, pr=77, o="1,10", _hata=["haber"]), dict(n=4, pr=76, o="1,10")], key=K.sira)], [4, 3, 2, 1], "ek kontrolden geçmeyen en sona")
import onu, gecmis_oran as GO, datetime as dt
_z = lambda s: dt.datetime.fromisoformat(f"2026-12-27T{s}:00+03:00"); _s = dict(code=5, p="1,5 Üst", o="1,10")
_m = lambda o=1.1, sp=(), ek=(), durum="açıklandı": dict(h="A", a="B", sp=1, bas="2026-12-27T20:00+03:00", oran={"1,5 Üst": [o, 80]}, bsd=dict(zaman="x", durum=durum, eksik={"h": list(ek), "a": []}, surpriz={"h": list(sp), "a": []}))
_d = lambda *a, t="19:15", eski={}, **k: onu.bak(_s, _m(*a, **k), eski, _z(t))["durum"]
esit([_d(), _d(1.15), _d(1.12), _d(sp="abc"), _d(sp="abcd"), _d(ek=["X (sakat)"]), _d(ek=["X (sakat)"], eski={"eksik0": {"h": [], "a": []}}), _d(durum="tahmini"), _d(durum="tahmini", t="19:45"), _d(t="12:00")],
     ["tamam", "dikkat", "tamam", "tamam", "dikkat", "tamam", "dikkat", "bekliyor", "tamam", "bekliyor"], "maç önü kontrolü")
_o = lambda **x: {"2026-12-27": {"5|1,5 Üst": x}}; _b = _z("20:00")
esit([onu.isler(5, "1,5 Üst", "2026-12-27", _b, _z("12:00"), O) for O in ({}, _o(zaman="2026-12-27T12:00+03:00"), _o(zaman="2026-12-27T19:11+03:00"), _o(zaman="2026-12-27T19:11+03:00", hazir=True), _o(zaman="2026-12-27T19:41+03:00"))] + [onu.isler(5, "1,5 Üst", "2026-12-27", _b, _b, {})],
     [_z("19:10"), _z("19:10"), _z("19:40"), None, None, None], "maç önü bakış saatleri")
_g = {"mac": {}, "kova": {}}; _x = dict(home_score=2, away_score=0, event_date="2026-12-20T20:30:00+00:00"); _q = dict(home_win=2, draw=4, away_win=4, over_15_goals=1.25, under_15_goals=5, over_25_goals=None)
esit([GO.isle(_g, _x, dict(odds=_q, last_update_at="2026-12-20T20:15:16Z")), GO.isle(_g, _x, dict(odds=_q, last_update_at="2026-12-20T21:15:16Z")), GO.isle(_g, _x, {}), _g["mac"], _g["kova"]["once"]["ms"], _g["kova"]["once"]["ust15"], _g["kova"]["once"]["cs"]],
     [True, True, False, {"once": 1, "sonra": 1}, {"50": [1, 1, 50.0], "25": [2, 0, 50.0]}, {"80": [1, 1, 80.0]}, {"50": [1, 0, 50.0], "75": [2, 2, 150.0]}], "geçmiş oran kovaları")
_nd = {"zaman": "2026-12-28T20:00+03:00", "takim": {"Phoenix Suns": [["A", "F", "yok", "", ""], ["B", "G", "şüpheli", "", ""]], "Golden State Warriors": []}}; _nt = dt.datetime.fromisoformat("2026-12-28T21:00+03:00")
_ne = [dict(C=1, HN="Phoenix", AN="Golden State", _t=_nt + dt.timedelta(hours=8)), dict(C=2, HN="Phoenix", AN="Golden State", _t=_nt + dt.timedelta(hours=30))]
esit([[(x["c"], x["eh"], x["ea"]) for x in nba.gece(_nd, _ne, _nt)], nba.gece(_nd, _ne, _nt + dt.timedelta(days=1)), nba.gece({}, _ne, _nt)], [[(1, ["A"], [])], [], []], "NBA akşam eksik listesi")
_nm = dict(h="Phoenix", a="Golden State", sp=2, bas="2026-12-29T05:00+03:00", nba=dict(h=["A"], a=[])); _ni = dict(p="MS 1 (Phoenix kazanır)", o="1,05"); _n1 = onu.bak(_ni, _nm, {}, _nt)
esit([_n1["durum"], onu.bak(_ni, _nm | {"nba": dict(h=["A", "C"], a=[])}, _n1, _nt)["durum"]], ["bekliyor", "dikkat"], "NBA'da kupondan sonra yeni eksik uyarır")
_si = lambda k: dict(code=k, p="MS 1", ham="h" * 900, form="f", src=["s"], alt=["a"], why=["Seçim: x", "uzun " * 200, "Güven: y"]); _sk = lambda g, s: dict(date=g, status=s, coupons=[dict(status=s, items=[_si(1)])])
_sl = dict(rungs=[_sk("2026-12-01", "won"), _sk("2026-12-02", "pending"), _sk("2026-12-03", "won")], extra={}); _tam = json.loads(json.dumps(_sl)); K.sigdir(_sl, "2026-12-03", 100)
_sx = [r["coupons"][0]["items"][0] for r in _sl["rungs"]]; esit([_sx[0].get("ham"), _sx[0]["why"], _sx[1] == _si(1), _sx[2] == _si(1)], [None, ["Seçim: x", "Güven: y"], True, True], "kayıt küçülünce bekleyen ve bugünkü kupon tam kalır")
esit(K.tamamla(_sl["rungs"][0]["coupons"], _tam["rungs"][0]["coupons"]), _tam["rungs"][0]["coupons"], "yayın dosyasında ayrıntı kaybolmaz")
import dis_gorus as _dg
esit([_dg.esle("N. Madeira", ["CS Marítimo", "CD Nacional", "FC Porto"]), _dg.esle("Maritimo", ["CS Marítimo", "CD Nacional"])], ["CD Nacional", "CS Marítimo"], "Nacional eşleşmesi")
_hk = lambda n, st, o="1,20", cf=60: dict(name=n, status=st, odd=o, conf=cf, items=[dict(res=st, pr=77)])
_hf = hata.haftalar([("2026-12-26", [_hk("Korner Kuponu 1", "won"), _hk("Korner Kuponu 2", "won"), _hk("1,5 Üst Kuponu 1", "lost"), _hk("1,5 Üst Kuponu 2", "lost"), _hk(K.GENEL, "lost", "9,00", 6)]), ("2026-12-28", [_hk("Basket Kuponu", "pending")])],
                    [dict(gun="2026-12-26", karar="okuma", tur="gol")], {"duzeltme": [dict(gun="2026-12-27"), dict(gun="2026-12-28")], "yorum": {"2026-12-21": "y"}}, dt.date(2026, 12, 29))
esit([[h["hafta"], h["bitti"], h["kupon"]["n"], h["kupon"]["tutan"], h["kupon"]["bekleyen"], h["yorum"], len(h["duzeltme"])] for h in _hf["hafta"]], [["2026-12-28", False, 0, 0, 1, None, 1], ["2026-12-21", True, 4, 2, 0, "y", 1]], "haftalık özet: hafta sınırı, sürpriz toplama girmez")
esit([_hf["tum"]["kupon"]["donus"], _hf["tum"]["neden"], _hf["hafta"][1]["bas"], _hf["tum"]["satir"][2:]], [2.4, {"okuma": 1}, "2026-12-25", ["En iyi giden: Korner (2/2).", "En çok zorlanan: 1,5 Üst (0/2)."]], "haftalık özet satırları")
import haftalik as HF
_t0 = dt.datetime(2026, 12, 28, 1, 10, tzinfo=K.TSI)
_mc = lambda n, h, a, g, st="finished", hs=2, as_=1, hh=1, ah=0: dict(id=n, league_id=1, home_team_id=h, away_team_id=a, home_team=f"T{h}", away_team=f"T{a}", event_date=g + "T18:00:00+00:00", status=st, home_score=hs, away_score=as_, home_score_ht=hh, away_score_ht=ah)
_bt = [_mc(n, 1 + n % 4, 5 + n % 4, f"2026-{9 + n // 28:02}-{1 + n % 28:02}", hs=2 if n % 4 < 2 else 0, as_=1 if n % 4 < 2 else 0, hh=int(n % 4 < 2)) for n in range(40)]
_fk = [_mc(100, 1, 5, "2026-12-30", "notstarted"), _mc(101, 2, 7, "2027-01-03", "notstarted"), _mc(102, 3, 7, "2027-01-02", "notstarted"), _mc(103, 1, 6, "2027-01-04", "notstarted")]
_kr = {"takim": {str(t): {"ad": f"T{t}", "l": 1, "g": [12, 6.5 if t < 3 else 4, 5 if t < 3 else 4]} for t in range(1, 9)}, "lig": {"1": {"ort": [170, 5.4, 4.4]}}}
_al = lambda y: {"results": [] if "league_id=1&" not in y else _bt if "status=finished" in y else _fk, "next": None}
_h = HF.kur(_t0, _al, _kr)
esit([_h["hafta"], _h["son"], _h["bakilan"], [(c["tur"], c["esik"], sorted(i["id"] for i in c["mac"])) for c in _h["kupon"]]], ["2026-12-28", "2027-01-03", 3, [("korner", 9.5, [100, 101]), ("ust", 80, [100, 101]), ("iy", 80, [100, 101])]], "haftalık: pazartesi-pazar, eşik az maçta iner, eşik altı takımlar girmez")
_fk2 = [_mc(100, 1, 5, "2026-12-30", hs=1, as_=0, hh=0), _mc(101, 2, 7, "2027-01-03", "postponed")]
HF.sonucla(_h, dt.datetime(2027, 1, 4, 1, tzinfo=K.TSI), lambda y: {"stats": {"home": {"corner_kicks": 6}, "away": {"corner_kicks": 3}}} if "stats" in y else {"results": _fk2 if "league_id=1&" in y else []}); HF.ozetle(_h)
esit([{i["id"]: (i["res"], i["skor"]) for i in c["mac"]} for c in _h["kupon"]], [{100: ("won", "9 korner"), 101: ("void", None)}, {100: ("lost", "1-0"), 101: ("void", None)}, {100: ("lost", "İY 0-0"), 101: ("void", None)}], "haftalık sonuç: korner, gol, ilk yarı, ertelenen iptal")
_od = [dict(res="pending", pr=80, sira=1, id=1, lig=13, ev="Rangers", dep="Celtic", bas="2027-01-03T15:00+03:00", p=p, o=o) for p, o in (("1,5 Üst", 1), ("1,5 Üst", 1.1), ("Korner 8,5 Üst", None), ("İY 0,5 Üst", None))]
_sm = [dict(league_id=501, starting_at_timestamp=dt.datetime(2027, 1, 3, 12, tzinfo=dt.timezone.utc).timestamp(), participants=[dict(name="Rangers", meta=dict(location="home")), dict(name="Celtic", meta=dict(location="away"))], odds=[dict(market_id=67, label=l, total="8.5", value=v, bookmaker_id=1) for l, v in (("Over", "1.25"), ("Under", "3.6"))])]
_hd = {"kupon": [{"mac": _od}]}; HF.dis_oranla(_hd, _t0, lambda y: {"odds": {"over_15_goals": 1.2}}, _sm); HF.ozetle(_hd); _hz = _hd["kupon"][0]["hepsi"]
esit([_hz["ic"], _hz["dis"], _hz["ort"]], [[1.1, 1], [1.8, 3], 80], "haftalık değer: iç yalnızca Nesine, dış yalnızca dış bahis, oransız 1")
_bq = lambda c: {"bookmakers": [{"markets": [{"key": "alternate_totals_corners", "outcomes": [{"name": "Over", "price": p, "point": c}, {"name": "Under", "price": 3, "point": c}]}]} for p in (1.2, 1.3)]}
_bt = dt.datetime(2026, 12, 28, 12, tzinfo=K.TSI); _bi = lambda **k: {"kupon": [{"mac": [dict(res="pending", p="Korner 8,5 Üst", l="İngiltere Championship", ev="Norwich City", dep="Charlton Athletic", bas="2026-12-29T22:45+03:00") | k]}]}
_bm = [{"id": "z", "commence_time": "2026-12-29T19:45:00Z", "home_team": "Norwich City", "away_team": "Charlton Athletic"}]
_bs = lambda c, kalan=300, bol="uk": lambda s, y="", e="": (_bm if not y else _bq(c) if "regions=" + bol in e else {"bookmakers": []}, kalan, 100)
_b1, _b2, _b3, _b4 = _bi(), _bi(), _bi(), _bi(x=1.5); esit([HF.bos_doldur(_b1, _bt, _bs(8.5)), HF.bos_doldur(_b2, _bt, _bs(9.5)), HF.bos_doldur(_b3, _bt, _bs(8.5, 5)), HF.bos_doldur(_b4, _bt, _bs(8.5))], [1, 0, 0, 0], "haftalık boş oran: bulur; başka çizgiyi yazmaz; hak azsa sormaz; oranı olana dokunmaz")
esit([_b1["kupon"][0]["mac"][0]["x"], _b2["kupon"][0]["mac"][0].get("x"), _b2["kupon"][0]["mac"][0]["xs"], _b4["kupon"][0]["mac"][0]["x"]], [1.25, None, 1, 1.5], "haftalık boş oran değerleri")
import bosluk as BO
import bsd as _BS, hata as _HA
_b0, _a0 = _BS.bul, _BS.al; _BS.bul = lambda c, m: {"7": {"id": 1}}; _BS.al = lambda c, y: {"odds": {"over_15_goals": 1.15, "under_15_goals": 4.85, "over_35_goals": 1, "under_35_goals": 1.5}}
_bp = D.bsd_piyasa(None, [dict(C=7, HN="A", AN="B", _t=None)], None); _BS.bul, _BS.al = _b0, _a0
esit(sorted(_bp["7"]["o"]), ["ust 1.5 Alt", "ust 1.5 Üst"], "BSD piyasası: iki yönü olmayan çizgi alınmaz")
esit([(s["p"], s["o"], s["dn"]) for s in K.secenekler(dict(HN="A", AN="B", MA=[]), None, None, {"Avrupa piyasası": D.kat({}, _bp["7"])}) if s["p"] == "1,5 Üst"], [("1,5 Üst", 1.15, True)], "Nesine oynatmasa da BSD oranıyla aday olur")
_hr = lambda ist: dict(ev="A", dep="B", ms_ev=0, ms_dep=2, iy_ev=0, iy_dep=0, ist=ist)
esit([_HA.otopsi(dict(p="ÇŞ 1-X"), _hr("6:1/9 18:1/0"))[0], _HA.otopsi(dict(p="ÇŞ 1-X"), _hr("6:1/9 18:0/1"))[0], _HA.otopsi(dict(p="ÇŞ 1-X"), _hr("6:1/9"))[0], _HA.otopsi(dict(p="İY 1,5 Üst"), _hr("121:0.80/0.52"))[0], _HA.otopsi(dict(p="Ev 1,5 Üst"), _hr("121:2.30/0.52"))[0]], ["sans", "okuma", "okuma", "okuma", "sans"], "otopsi: kırmızı kart, ilk yarı ve takım golü")
_bo = lambda n, p, c=None, **k: dict(name=n, price=p, point=c) | k
esit([BO.oku([_bo("H", 2), _bo("Draw", 4), _bo("A", 4)], ("cs", 0, "1-X"), "H", "A"), BO.oku([_bo("H", 1.9, -1.5), _bo("A", 1.8, 1.5)], ("hnd", -1.5, "2"), "H", "A"), BO.oku([_bo("Over", 1.4, 1.5, description="H"), _bo("Over", 2, 1.5, description="A")], ("dep", 1.5, "Üst"), "H", "A"), BO.oku([_bo("Yes", 1.7), _bo("No", 2)], ("kg", 0, "Var"), "H", "A")], [1.333, 1.8, 2, 1.7], "boş oran pazarları")
esit([BO.bsd_oran({"over_35_goals": 2.1, "home_win": 2, "draw": 4, "btts_no": 1.9}, p) for p in ("3,5 Üst", "ÇŞ 1-X", "KG Yok", "Korner 7,5 Üst", "MS 2")], [2.1, 1.333, 1.9, None, None], "boş oran BSD")
_be = [dict(C=7, HN="Norwich City", AN="Charlton Athletic", _l="İngiltere Championship", _t=dt.datetime(2026, 12, 29, 22, 45, tzinfo=K.TSI))]; _bd = {}
BO.doldur([dict(code=7, p="Korner 8,5 Üst"), dict(code=7, p="Korner 8,5 Üst"), dict(code=8, p="1,5 Üst")], _bd, _be, _bt, lambda *a: None, _bs(8.5, 5)); esit(_bd, {"7|Korner 8,5 Üst": {"x": 1.25}}, "boş oran günlük: hak az olsa da günlük kupon sorulur")
_oe = lambda o: {"MA": [{"MST": 101, "SOV": 1.5, "OCA": [{"N": 1, "O": 6}, {"N": 2, "O": o}]}]}
esit([HF.oran_bul(_oe(1.08), "1,5 Üst"), HF.oran_bul(_oe(1), "1,5 Üst"), HF.oran_bul(_oe(1.08), "Korner 8,5 Üst")], [1.08, 1, None], "haftalık oran: 1,00 kapalı, pazar yoksa bekliyor")
esit([c["hepsi"]["res"] for c in _h["kupon"]], ["won", "lost", "lost"], "haftalık kupon durumu")
print("kural testleri tamam" if not kotu else f"{kotu} hata")
sys.exit(bool(kotu))
