"""Maç önü kontrolü: yayındaki seçimlere maçtan 50 dakika önce (kadro çıkmadıysa 20 dakika önce bir daha) yeniden bakar -> data/auto/onu.json
Yalnızca uyarır: kupona, yüzdeye ve orana dokunmaz, yeni seçim üretmez. dosya.py her turda, takip.py maç saatine göre çağırır."""
import datetime as dt, os
import kupon as K

YOL = os.path.join(K.AUTO, "onu.json")
SURPRIZ, PUAN = 4, 3      # tahmini 11'den bu kadar oyuncu yoksa (1-3 değişiklik olağan); orana göre ihtimal bu kadar puan düştüyse dikkat
VAKIT = (50, 20)

def bak(i, m, eski, t):
    """i: yayındaki seçim, m: dosya.json maçı, eski: önceki kayıt -> yeni kayıt"""
    N = []; dik = False; B = m.get("bsd") or {}; R = {"zaman": t.isoformat(timespec="minutes")}; kalan = (dt.datetime.fromisoformat(m["bas"]) - t).total_seconds() / 60
    if B.get("zaman"):
        E = B.get("eksik") or {}; R["eksik0"] = eski.get("eksik0") or {k: E.get(k, []) for k in "ha"}      # kupon çıktıktan sonra ilk görülen liste
        for k in "ha":
            y = [x for x in E.get(k, []) if x.split(" (")[0] not in {z.split(" (")[0] for z in R["eksik0"][k]}]
            if y: dik = True; N.append(f"{m[k]}: kupondan sonra eksik listesine giren {', '.join(y[:5])}")
        if B.get("durum") == "açıklandı":
            R["kadro"] = True
            for k in "ha":
                s = (B.get("surpriz") or {}).get(k)
                if s is None: continue
                if len(s) >= SURPRIZ: dik = True; N.append(f"{m[k]}: beklenen 11'den {len(s)} oyuncu yok ({', '.join(s[:6])})")
                elif s: N.append(f"{m[k]}: beklenen 11'den {len(s)} değişiklik, olağan")
    if (Q := m.get("nba")) and None not in Q.values():
        R["nba0"] = eski.get("nba0") or Q; y = {k: [x for x in Q[k] if x not in R["nba0"][k]] for k in "ha"}
        for k in "ha":
            if y[k]: dik = True; N.append(f"{m[k]}: kupondan sonra eksik listesine giren {', '.join(y[k][:5])}")
    o = (m.get("oran") or {}).get(i["p"])
    if o and not i.get("dn"):
        a, b = K.sayi(i["o"]), o[0]; f = 100 / b - 100 / a; R["oran"] = [a, b]
        if f <= -PUAN: dik = True; N.append(f"Oran {K.tr(a)} → {K.tr(b)} yükseldi: piyasa bu seçime {K.tr(-f, 0)} puan daha az güveniyor")
        elif f >= PUAN: N.append(f"Oran {K.tr(a)} → {K.tr(b)} düştü: piyasa bu seçime daha çok güveniyor")
        else: N.append(f"Oran {K.tr(a)} → {K.tr(b)}, belirgin değişiklik yok")
    son = kalan <= VAKIT[0] + 5; hazir = son and (R.get("kadro") or m.get("sp") == 2 or kalan <= VAKIT[1] + 5)
    if hazir and m.get("sp") == 1 and not R.get("kadro"): N.append("Kesin kadro kaynağımıza düşmedi")
    return R | dict(durum="dikkat" if dik else "tamam" if hazir else "bekliyor", son=bool(son), hazir=bool(hazir), not_=N)

def guncelle(D, t):
    """D: dosya.json maçları. Başlamış maçın kaydı olduğu gibi kalır."""
    O = K.oku(YOL, {})
    for g in (t.date() - dt.timedelta(days=1), t.date()):
        for c in K.oku(os.path.join(K.VERI, f"{g}.json"), {}).get("coupons", []):
            for i in c["items"]:
                k = str(i.get("code")); m = D.get(k)
                if not m or not m.get("bas") or dt.datetime.fromisoformat(m["bas"]) <= t: continue
                G = O.setdefault(str(g), {}); G[f"{k}|{i['p']}"] = bak(i, m, G.get(f"{k}|{i['p']}", {}), t)
    K.yaz(YOL, {g: O[g] for g in sorted(O)[-14:]})

def isler(kod, p, gun, bas, t, O):
    """Bu seçim için sıradaki bakış saati; yapıldıysa ya da maç başladıysa None."""
    if t >= bas: return None
    x = O.get(str(gun), {}).get(f"{kod}|{p}") or {}
    if x.get("hazir"): return None
    z = dt.datetime.fromisoformat(x["zaman"]) if x.get("zaman") else None
    for v in VAKIT:
        s = bas - dt.timedelta(minutes=v)
        if z is None or z < s: return s
