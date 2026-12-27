"""Takım gücü puanı: atılan ve yenen golü rakibin gücüne göre değerlendirir -> data/auto/guc.json. Yapay zekâ kullanmaz. Yalnızca maç sonucu ve çifte şans hesabına girer.

Ölçüm (27.12.2026, openfootball, 56 lig, sınama Temmuz 2025 sonrası 2.268 maç): maç sonucunda log kaybı 1,031 → 1,017; 2,5 üst, 1,5 üst ve KG'de fark yok, o yüzden golde kullanılmaz.
Maç listesi BSD'den (skorlar dahil) günde bir kez okunur; lisans ham veriyi dağıtmayı yasakladığı için yalnızca takım puanları saklanır."""
import collections, datetime as dt, json, math, os
import korner

YOL = os.path.join(korner.AUTO, "guc.json")
ADIM, AGIRLIK, EN_AZ, ESKI = .035, .8, 10, 7      # maç başına öğrenme, toplam golde takımların payı, takım başına en az maç, dosya en çok kaç gün eski olabilir

def puanla(M):
    """M: tarih sırasıyla [(ev kimliği, dep kimliği, ev gol, dep gol)] -> (lig ortalaması [ev, dep, maç], {takım: [hücum, savunma, maç]})."""
    T = collections.defaultdict(lambda: [0., 0., 0]); L = []; oe = od = 0
    for h, a, x, y in M:
        L.append((x, y)); q = L[-600:]; oe, od = (max(sum(g[i] for g in q) / len(q), .3) for i in (0, 1)); H, A = T[h], T[a]
        if len(L) > 60:
            dh, da = ADIM * (x - oe * math.exp(H[0] - A[1])), ADIM * (y - od * math.exp(A[0] - H[1]))
            H[0] += dh; A[1] -= dh; A[0] += da; H[1] -= da
        H[2] += 1; A[2] += 1
    return [round(oe, 3), round(od, 3), len(L)], {t: [round(v[0], 3), round(v[1], 3), v[2]] for t, v in T.items()}

def oku():
    try:
        with open(YOL, encoding="utf8") as f: return json.load(f)
    except FileNotFoundError: return {}

def guncelle(gun):
    """Günde bir kez: geçen sezonun başından bugüne biten maçlar. Hak dolarsa ya da kaynak düşerse eski puanlar kalır."""
    D = oku()
    if D.get("gun") == str(gun): return D
    Y = {"gun": str(gun), "lig": {}}; bas = f"{gun.year - (gun.month < 7) - 1}-07-01"; n = 0
    try:
        for l, _ in korner.LIG:
            M, s = korner.yeniler(l, None, str(gun), bas); n += s; ad = {str(m[f"{t}_team_id"]): m[f"{t}_team"] for m in M for t in ("home", "away")}
            o, T = puanla([(str(m["home_team_id"]), str(m["away_team_id"]), m["home_score"], m["away_score"]) for m in M if None not in (m["home_score"], m["away_score"])])
            if o[2] >= 100: Y["lig"][str(l)] = {"ort": o, "takim": {ad[t]: v for t, v in T.items()}}
    except (korner.Doldu, OSError, KeyError, TypeError, ValueError) as h: print("güç:", type(h).__name__, h, "· eski puanlar kullanılıyor"); return D
    if not Y["lig"]: return D
    with open(YOL, "w", encoding="utf8") as f: json.dump(Y, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print(f"güç: {n} istek, {len(Y['lig'])} lig, {sum(len(v['takim']) for v in Y['lig'].values())} takım"); return Y

def beklenti(D, ev, dep, lig, gun):
    """İki takımın rakip düzeltmeli gol beklentisi (ev, dep); puan eskiyse, takım bulunamazsa ya da 10 maçtan azsa None."""
    if not D or (gun - dt.date.fromisoformat(D["gun"])).days > ESKI: return None
    l = next((l for l, r in korner.LIG if korner.re.match(r, lig.strip())), None); L = D["lig"].get(str(l))
    if not L: return None
    T = L["takim"]; H, A = [T.get(korner.TAKMA.get(a, a)) or T.get(korner.esle(a, set(T))) for a in (ev, dep)]
    if not H or not A or H is A or min(H[2], A[2]) < EN_AZ: return None
    oe, od, _ = L["ort"]; x, y = oe * math.exp(H[0] - A[1]), od * math.exp(A[0] - H[1]); t = AGIRLIK * (x + y) + (1 - AGIRLIK) * (oe + od)
    return max((t + x - y) / 2, .2), max((t - x + y) / 2, .2)
