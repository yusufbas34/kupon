"""Oran takibi: Nesine'nin açtığı bütün gelecek maçlarda (yalnızca seçili ligler) ilk oran, son oran ve düşüş -> data/auto/hareket.json
dosya.py her turda (yarım saatte bir) çağırır. Kupona ve yüzdeye dokunmaz; site "Oranı düşenler" listesinde gösterir."""
import csv, datetime as dt, glob, os, re
import kupon as K

YOL = os.path.join(K.AUTO, "hareket.json"); ESIK, NOKTA = 7, 10      # yüzde düşüş; seçim başına saklanan nokta
IZLE = re.compile(r"MS |ÇŞ |[1-4],5 |KG |İY 0,5|(İY )?Korner |(Ev|Dep) (Korner|[01],5)")

def isle(ev, t, D):
    z = t.isoformat(timespec="minutes"); E = {str(e["C"]): e for e in ev if e["GT"] == 1 and e["_t"] > t and K.lig_uygun(e)}
    M = {k: v for k, v in D.get("mac", {}).items() if k in E}; L = []
    for k, e in E.items():
        m = M.setdefault(k, {}); m.update(m=f"{e['HN']} – {e['AN']}", l=e["_l"], bas=e["_t"].isoformat(timespec="minutes")); O = m.setdefault("o", {})
        for s in K.secenekler(e, None, kor=K.KOR_ORAN):
            if not IZLE.match(s["p"]): continue
            n = O.setdefault(s["p"], [])
            if not n or n[-1][1] != s["o"]: n.append([z, s["o"]])
            if len(n) > NOKTA: del n[1]      # ilk oran hep kalır
        for p, n in O.items():
            d = 100 * (1 - n[-1][1] / n[0][1])
            if d >= ESIK: L.append(dict(kod=int(k), m=m["m"], l=m["l"], bas=m["bas"], p=p, ilk=n[0][1], son=n[-1][1], dus=round(d, 1), zaman=n[-1][0]))
    L.sort(key=lambda x: -x["dus"]); G = []
    for x in L:      # aynı maçın birbirini tekrarlayan pazarlarından en çok ikisi
        if sum(g["kod"] == x["kod"] for g in G) < 2: G.append(x)
    return dict(zaman=z, esik=ESIK, izlenen=len(M), dusen=G[:15], mac=M)

def kapanis(ev, t, D):
    """Yayındaki seçimlerin maçtan önce son görülen oranı: {gün: {kod|seçim: [oran, zaman]}}. Maç başlayınca yazılmaz, son değer kapanış kalır."""
    E = {str(e["C"]): e for e in ev if e["GT"] == 1 and e["_t"] > t}; O = D.get("kapanis", {}); z = t.isoformat(timespec="minutes")
    for g in {str(t.date()), str(t.date() - dt.timedelta(days=1))}:
        for i in [i for c in K.oku(os.path.join(K.VERI, g + ".json"), {}).get("coupons", []) for i in c["items"] if str(i.get("code")) in E]:
            if (o := next((s["o"] for s in K.secenekler(E[str(i["code"])], None, kor=K.KOR_ORAN) if s["p"] == i["p"] and not s["dn"]), None)): O.setdefault(g, {})[f"{i['code']}|{i['p']}"] = [o, z]
    return {g: O[g] for g in sorted(O)[-90:]}

def arsivle(t, D, yol=None):
    """Başlayan maçın bütün pazarlarında ilk ve son oran -> data/arsiv/kapanis-<yıl-ay>.csv. dk: son bakış maçtan kaç dakika önceydi (kapanışa ne kadar yakın olduğunu gösterir)."""
    yol = yol or K.ARSIV; V = set(); n = 0
    for f in glob.glob(yol + "/kapanis-*.csv"):
        with open(f, encoding="utf8", newline="") as h: V |= {r["kod"] for r in csv.DictReader(h)}
    for k, m in D.get("mac", {}).items():
        b = dt.datetime.fromisoformat(m["bas"])
        if b > t or k in V or not m.get("o"): continue
        f = os.path.join(yol, f"kapanis-{m['bas'][:7]}.csv"); var = os.path.exists(f)
        with open(f, "a", encoding="utf8", newline="") as h:
            w = csv.writer(h, lineterminator="\n")
            if not var: w.writerow(["kod", "tarih", "dk", "secim", "ilk", "son"])
            w.writerows([k, m["bas"][:10], int((b - dt.datetime.fromisoformat(D["zaman"])).total_seconds() // 60), p, x[0][1], x[-1][1]] for p, x in m["o"].items()); n += 1
    return n

def bakis(D, an, son=None):
    """Oranlara bir sonraki bakış saati: yarım saatte bir, ayrıca her maçtan 8 dakika önce (son 12 dakikada bakıldıysa atlanır)."""
    son = max(filter(None, (son, dt.datetime.fromisoformat(D["zaman"]) if D.get("zaman") else None)), default=an - dt.timedelta(hours=1))
    B = [b - dt.timedelta(minutes=8) for m in D.get("mac", {}).values() if (b := dt.datetime.fromisoformat(m["bas"])) > an]
    return min([son + dt.timedelta(minutes=30)] + [b for b in B if b - son >= dt.timedelta(minutes=12)])

def guncelle(ev, t):
    D = K.oku(YOL, {}); arsivle(t, D); K.yaz(YOL, isle(ev, t, D) | {"kapanis": kapanis(ev, t, D)})

def satir(kod):
    """Özet için: bu maçta ilk açılıştan beri %4'ten fazla oynayan oranlar."""
    O = K.oku(YOL, {}).get("mac", {}).get(str(kod), {}).get("o", {}); R = sorted(((n[-1][1] / n[0][1] - 1, p, n) for p, n in O.items() if abs(n[-1][1] / n[0][1] - 1) >= .04), key=lambda x: x[0])[:4]
    return "oran hareketi: " + ", ".join(f"{p} {K.tr(n[0][1])}→{K.tr(n[-1][1])}" for _, p, n in R) if R else ""
