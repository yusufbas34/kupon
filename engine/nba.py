"""NBA eksik oyuncu listesi (realtimesportsapi.com, ücretsiz plan: ayda 125 istek) -> data/auto/nba.json
Kuponda NBA maçı varken 8 saatte bir ve maça 90 dakikadan az kala bir kez; kuponda yoksa gece maçı olan günlerde akşam 20.00'den sonra bir kez istek atar. Yüzdeyi değiştirmez; Araştırmacı ve Analizci okur."""
import datetime as dt, json, os
import kupon as K

YOL = os.path.join(K.AUTO, "nba.json"); U = "https://www.realtimesportsapi.com/api/v1/sports/basketball/leagues/nba/injuries"
DURUM = {"out": "yok", "doubtful": "büyük ihtimalle yok", "questionable": "şüpheli", "day-to-day": "şüpheli", "probable": "büyük ihtimalle oynar"}

def oku_yanit(d):
    """{takım: [[oyuncu, mevki, durum, sorun, dönüş günü]]}"""
    return {g["team"]["displayName"]: [[i["athlete"]["displayName"], i["athlete"].get("position") or "", DURUM.get((i.get("status") or "").lower(), i.get("status") or "?"),
        " ".join(filter(None, (i.get("bodyPart"), i.get("detail")))), i.get("returnDate") or ""] for i in g["injuries"]] for g in d["data"]["groups"]}

def takim(T, ad):
    """Nesine 'LA Lakers', 'Oklahoma' yazar; listede tam ad var. Tek takıma uymuyorsa None."""
    p = lambda s: set(s.replace("Los Angeles", "LA").lower().split()); R = [t for t in T if p(ad) <= p(t)]
    return R[0] if len(R) == 1 else None

def gelmez(D, ad):
    """Oynamayacağı yazılan oyuncular; liste yoksa None, takım listede yoksa boş."""
    return [x[0] for x in D["takim"].get(takim(D["takim"], ad), []) if x[2] in ("yok", "büyük ihtimalle yok")] if D.get("takim") else None

def gece(D, ev, t):
    """Önümüzdeki 16 saatin NBA maçları ve eksikleri: sitedeki akşam kontrolü. Liste 14 saatten eskiyse boş."""
    if not D.get("takim") or not D.get("zaman") or t - dt.datetime.fromisoformat(D["zaman"]) > dt.timedelta(hours=14): return []
    return [dict(c=e["C"], t=e["_t"].isoformat(timespec="minutes"), h=e["HN"], a=e["AN"], eh=gelmez(D, e["HN"]), ea=gelmez(D, e["AN"])) for e in sorted(ev, key=lambda e: e["_t"]) if t < e["_t"] <= t + dt.timedelta(hours=16)]

def guncelle(M, t, ev=()):
    """M: kupondaki NBA maçları [(ev, dep, başlama)], ev: bültendeki bütün NBA maçları. Listeyi gerekirse yeniler, eldekini döndürür."""
    D = _yenile(M, t, t.hour >= 20 and any(t < e["_t"] <= t + dt.timedelta(hours=16) for e in ev))
    if ev and D and (G := gece(D, ev, t)) != D.get("gece"): D["gece"] = G; K.yaz(YOL, D)
    return D

def _yenile(M, t, aksam):
    D = K.oku(YOL, {}); a = os.environ.get("RSA_KEY"); B = [b for _, _, b in M if b > t]
    if not a or not (B or aksam or not D.get("ok")): return D      # anahtar yeni geldiyse kuponda NBA olmasa da bir kez denenir
    yas = (t - dt.datetime.fromisoformat(D["deneme"])).total_seconds() / 3600 if D.get("deneme") else 99
    if yas < (1.5 if B and (min(B) - t).total_seconds() < 5400 else 8): return D
    D["deneme"] = t.isoformat(timespec="minutes"); b = K.cek("nba", U, {"Authorization": "Bearer " + a})
    try:
        if b: D.update(zaman=D["deneme"], takim=oku_yanit(json.loads(b)))
        D["ok"] = bool(b)
    except (KeyError, TypeError, ValueError) as h: D["ok"] = False; print("nba:", type(h).__name__, h)
    K.yaz(YOL, D); return D

def satirlar(D, M):
    """Özet için takım başına tek satır. Listede adı geçmeyen takım 'eksik bildirilmemiş' olur."""
    if not D.get("takim"): return []
    R = [f"Liste saati: {D['zaman'][:16].replace('T', ' ')}"]
    for ad in [a for h, d, _ in M for a in (h, d)]:
        t = takim(D["takim"], ad); L = D["takim"].get(t, [])
        R.append(f"{ad}: " + ("; ".join(f"{o} ({m}) {s}" + (f", {n}" if n else "") + (f", dönüş {d}" if d else "") for o, m, s, n, d in L) or "eksik bildirilmemiş"))
    return R
