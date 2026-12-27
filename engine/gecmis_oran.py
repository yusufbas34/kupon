"""Biten maçların maç öncesi oranı ile sonucunu karşılaştırır -> data/auto/gecmis_oran.json. "Piyasa %80 dediğinde yüzde kaç tutuyor?"
Kaynak BSD (maç başına 1 istek). Lisans ham veriyi dağıtmayı yasakladığı için oran saklanmaz: yalnızca kova sayıları ve bakılan maç numaraları.
Güven yüzdesine şu an dokunmaz; ölçüm yeterince birikince değerlendirilir."""
import concurrent.futures as cf, datetime as dt, json, os, urllib.error
import korner

YOL = os.path.join(korner.AUTO, "gecmis_oran.json"); BAS = "2025-07-01"
BUTCE, BOS = 3000, 25      # UTC gününde en çok istek (hak 7.500; kadro ve korner önce gelir); ligde art arda bu kadar maçta oran yoksa daha eskisine bakılmaz

def oku():
    try:
        with open(YOL, encoding="utf8") as f: return json.load(f)
    except FileNotFoundError: return {}

def secimler(o, h, a):
    """Maçın oranları ve skoru -> [(pazar, payı ayıklanmış yüzde, tuttu mu)]"""
    R = []; A = lambda *k: all(o.get(x) and o[x] > 1 for x in k)
    if A("home_win", "draw", "away_win"):
        t = sum(1 / o[x] for x in ("home_win", "draw", "away_win")); q = [100 / o[x] / t for x in ("home_win", "draw", "away_win")]; s = 0 if h > a else 1 if h == a else 2
        R += [("ms", q[i], s == i) for i in range(3)] + [("cs", 100 - q[i], s != i) for i in range(3)]
    for c in (1, 2, 3):
        u, v = f"over_{c}5_goals", f"under_{c}5_goals"
        if A(u, v): p = 100 / o[u] / (1 / o[u] + 1 / o[v]); w = h + a > c; R += [(f"ust{c}5", p, w), (f"alt{c}5", 100 - p, not w)]
    if A("btts_yes", "btts_no"): p = 100 / o["btts_yes"] / (1 / o["btts_yes"] + 1 / o["btts_no"]); w = h > 0 and a > 0; R += [("kg_var", p, w), ("kg_yok", 100 - p, not w)]
    return R

def ekle(K, S):
    """K: {pazar: {kova: [maç, tutan, yüzde toplamı]}}; kovalar 5 puanlık."""
    for z, p, w in S:
        k = K.setdefault(z, {}).setdefault(str(min(int(p // 5) * 5, 95)), [0, 0, 0]); k[0] += 1; k[1] += bool(w); k[2] = round(k[2] + p, 2)

def oran_al(m):
    try: return korner.al(f"/events/{m['id']}/odds/")
    except urllib.error.HTTPError as h:
        if h.code == 404: return {}
        raise

def isle(D, m, d):
    """Bir maçı sayar. Son güncellemesi maç başladıktan sonraysa ayrı tutulur ("sonra"): oran canlıdan kalmış olabilir."""
    S = secimler(d.get("odds") or {}, m["home_score"], m["away_score"])
    if not S: return False
    z = d.get("last_update_at"); o = z and dt.datetime.fromisoformat(z.replace("Z", "+00:00")) <= dt.datetime.fromisoformat(m["event_date"].replace("Z", "+00:00"))
    ad = "once" if o else "sonra"; D["mac"][ad] = D["mac"].get(ad, 0) + 1; ekle(D["kova"].setdefault(ad, {}), S); return True

def guncelle(simdi=None):
    t = simdi or dt.datetime.now(dt.timezone.utc); g = str(t.date()); D = oku() or {"mac": {}, "kova": {}, "lig": {}}; n = D["gunluk"][1] if D.get("gunluk", [""])[0] == g else 0; bas = n
    sinir = (t - dt.timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M"); bitti = True
    try:
        with cf.ThreadPoolExecutor(4) as H:
            for l, _ in korner.LIG:
                L = D["lig"].setdefault(str(l), {"yap": [], "bos": 0, "dip": BAS}); Y = set(L["yap"])
                M, s = korner.yeniler(l, None, g, L["dip"]); n += s
                M = [m for m in M if m["id"] not in Y and m["event_date"] < sinir and None not in (m["home_score"], m["away_score"])][::-1]
                while M and n < BUTCE:      # yeniden eskiye
                    P, M = M[:16], M[16:]; n += len(P)
                    for m, d in zip(P, list(H.map(oran_al, P))):
                        L["bos"] = 0 if isle(D, m, d) else L["bos"] + 1; L["yap"].append(m["id"])
                    if L["bos"] >= BOS: L["dip"] = P[-1]["event_date"][:10]; L["bos"] = 0; M = []
                if M: bitti = False; break
    except korner.Doldu: bitti = False; print("geçmiş oran: BSD günlük hakkı doldu, yarın sürer")
    except (OSError, KeyError, TypeError, ValueError) as h: bitti = False; print("geçmiş oran:", type(h).__name__, h)
    for L in D["lig"].values(): L["yap"].sort()
    D.update(gunluk=[g, n], zaman=t.isoformat(timespec="minutes"), bitti=bitti)
    with open(YOL, "w", encoding="utf8") as f: json.dump(D, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print(f"geçmiş oran: {n - bas} istek, toplam {D['mac']}" + ("" if bitti else ", sürüyor")); return D

def tablo(K, en_az=30):
    """[(pazar, piyasa ortalaması, gerçekte tutan, maç)]"""
    return [(z, round(k[2] / k[0], 1), round(100 * k[1] / k[0], 1), k[0]) for z in sorted(K) for _, k in sorted(K[z].items(), key=lambda q: int(q[0])) if k[0] >= en_az]

def sira_geldi(t):
    """Önce günün kuponları (Yusuf, 28.12.2026): bugünün kuponu yayınlanmadan BSD hakkı harcanmaz; kupon hiç çıkmadıysa 12.00'den sonra başlar. t: Türkiye saati"""
    return os.path.exists(os.path.join(korner.AUTO, "..", f"{t.date()}.json")) or t.hour >= 12

if __name__ == "__main__":
    if not sira_geldi(dt.datetime.now(dt.timezone(dt.timedelta(hours=3)))): print("bugünün kuponları henüz çıkmadı; geçmiş oranlar sonra toplanır"); raise SystemExit
    D = guncelle()
    for ad, K in D["kova"].items(): print(ad); [print("  %-7s piyasa %5.1f gerçek %5.1f (%d)" % x) for x in tablo(K)]
