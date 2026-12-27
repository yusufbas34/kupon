"""Oran takibi: Nesine'nin açtığı bütün gelecek maçlarda (yalnızca seçili ligler) ilk oran, son oran ve düşüş -> data/auto/hareket.json
dosya.py her turda (yarım saatte bir) çağırır. Kupona ve yüzdeye dokunmaz; site "Oranı düşenler" listesinde gösterir."""
import datetime as dt, os, re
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

def guncelle(ev, t): D = K.oku(YOL, {}); K.yaz(YOL, isle(ev, t, D) | {"kapanis": kapanis(ev, t, D)})

def satir(kod):
    """Özet için: bu maçta ilk açılıştan beri %4'ten fazla oynayan oranlar."""
    O = K.oku(YOL, {}).get("mac", {}).get(str(kod), {}).get("o", {}); R = sorted(((n[-1][1] / n[0][1] - 1, p, n) for p, n in O.items() if abs(n[-1][1] / n[0][1] - 1) >= .04), key=lambda x: x[0])[:4]
    return "oran hareketi: " + ", ".join(f"{p} {K.tr(n[0][1])}→{K.tr(n[-1][1])}" for _, p, n in R) if R else ""
