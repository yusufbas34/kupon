"""Maç dosyası: kupondaki her maç için Araştırmacı'nın masasındaki ham veri ve gün içi Nesine oranları -> data/auto/dosya.json

Kullanım: python3 engine/dosya.py          (oran.yml yarım saatte bir, kupon.yml taslaktan sonra çalıştırır)
Site bu dosyayı "Ajanlar tartışsın" için okur; ziyaretçinin tarayıcısı iddaa.com'a ulaşamazsa güncel oran da buradan gelir.
Takım verisi maç başına günde bir kez çekilir, oran her seferinde yenilenir. Kuponu ve yüzdeyi değiştirmez."""
import datetime as dt, json, os, re, sys, time
import bsd, hareket, kupon as K, nba, onu

YOL = os.path.join(K.AUTO, "dosya.json"); S = "https://statisticsv2.iddaa.com/statistics/"
K.kaynak = lambda *a, **k: None      # kaynaklar.json yalnızca kupon.yml işine ait: iki iş aynı dosyaya yazmasın

def al(u):
    b = K.cek("iddaa_gecmis", S + u); time.sleep(.3)
    if b is None: raise ConnectionError(u)
    d = json.loads(b); return d.get("data") if d.get("isSuccess") else None

def maclar(d, ad):
    """Takımın kendi gözünden: [tarih, iç saha mı, rakip, attı, yedi, iy attı, iy yedi, lig], yeniden eskiye."""
    R = []
    for m in (d or {}).get("m") or []:
        h, a = m["h"], m["a"]
        if None in (h.get("rs"), a.get("rs")) or ad not in (h["n"], a["n"]) or m["l"].get("a") == "NYL": continue      # NYL: NBA yaz ligi
        ic = h["n"] == ad; b, r = (h, a) if ic else (a, h)
        R.append([str(dt.datetime.fromtimestamp(m["t"], K.TSI).date()), int(ic), r["n"], b["rs"], r["rs"], b.get("fhs"), r.get("fhs"), m["l"].get("a") or m["l"]["n"]])
    return sorted(R, key=lambda r: r[0], reverse=True)[:20]

def tablo(d, h, a):
    """İki takımın puan durumu; adı tabloda birebir yoksa boş."""
    for g in (d or {}).get("g") or []:
        T = {x["n"]: x for x in g["t"]}
        if h in T and a in T:
            f = lambda x: {k: x.get(k) for k in ("r", "p", "w", "d", "l", "gf", "ga", "pf", "pa", "pt", "f") if x.get(k) is not None}
            return dict(lig=d["ss"]["n"], n=len(g["t"]), h=f(T[h]), a=f(T[a]))
    return None

def takim_verisi(kod, spor):
    tur = "soccer" if spor == 1 else "basketball"
    D = [al(f"{tur}/recent-matches/{kod}?matchHistoryType={t}&isOnlyCurrentTournament=false") for t in (0, 1, 2)]
    h, a = next(((d["h"]["n"], d["a"]["n"]) for d in D if d), (None, None))
    if not h: return dict(gec=dict(h=[], a=[], ara=[]), tablo=None)
    return dict(gec=dict(h=maclar(D[0], h), a=maclar(D[1], a), ara=maclar(D[2], h)), tablo=tablo(al(f"{tur}/standings/{kod}"), h, a))

def kadro(kod):
    """Açıklanmış ilk 11; henüz yoksa None."""
    d = al(f"soccer/lineup/{kod}")
    return d or None

def oranlar(e):
    """{seçim adı: [oran, payı ayıklanmış %]}"""
    if e["GT"] == 1: return {s["p"]: [s["o"], s["pm"]] for s in K.secenekler(e, None, kor=K.KOR_ORAN)}
    O = {}
    for m in e["MA"]:
        if m["MTID"] in (142, 144, 149, 150, 151) and len(m["OCA"]) == 2:
            for n, o, p in K.pay_ayikla(m): O[K.basket_adi(e, m, n)] = [o, round(p, 1)]
    return O

def kuponlar(gun):
    """Bugün ve dünün yayınlanan, bugünün taslak seçimleri: {kod: {seçim adları}}"""
    R = {}
    for y in (os.path.join(K.VERI, f"{gun}.json"), os.path.join(K.VERI, f"{gun - dt.timedelta(days=1)}.json"), os.path.join(K.AUTO, f"{gun}.json")):
        d = K.oku(y, {})
        for c in d.get("coupons", []) + d.get("basket", []):
            for i in c["items"]:
                if i.get("code"): R.setdefault(str(i["code"]), set()).add(i["p"])
    return R

def ozet_satirlari(D):
    """Araştırmacı ve Analizci için maç başına tek satır."""
    s = lambda t: f"{t['r']}. ({t['p']} maç, {t['w']}G {t['d']}B {t['l']}M, {t['gf']}-{t['ga']})" if "gf" in t else f"{t['r']}. ({t['w']}-{t['l']})"
    bek = lambda G: f"son maç {G[0][0]}, son 14 günde {sum((dt.date.today() - dt.date.fromisoformat(m[0])).days <= 14 for m in G)} maç" if G else "geçmiş yok"
    return [f"{k} | {m['h']} – {m['a']} | " + (f"tablo ({m['tablo']['n']} takım): {s(m['tablo']['h'])} / {s(m['tablo']['a'])} | " if m.get("tablo") else "") + f"{bek(m['gec']['h'])} / {bek(m['gec']['a'])}" for k, m in D.items()]

def kornerler(A, ad):
    """Son 20 kornerli maç: [tarih, iç saha mı, rakip, korner, rakip korner, iy korner, iy rakip], yeniden eskiye."""
    R = []
    for r in reversed(A):
        if ad not in (r["ev"], r["dep"]) or not (v := K.ist(r, "korner")): continue
        ic = r["ev"] == ad; y = K.ist(r, "iykorner"); c = lambda q: [int(z) for z in (q if ic else q[::-1])] if q else [None, None]
        R.append([r["tarih"], int(ic), r["dep"] if ic else r["ev"], *c(v), *c(y)])
        if len(R) == 20: break
    return R

def son_maclar(D, P, t):
    """Ajanların yorum yazarken dayanacağı ham liste: seçimin geçmişte tutma sayısı ve son 10 maç."""
    R = []
    for k, m in D.items():
        if dt.datetime.fromisoformat(m["bas"]) <= t: continue
        G = m["gec"]; ad = f"{m['h']} – {m['a']}"; R.append(f"### {k} {ad}")
        for p in sorted(P[k]):
            if "Korner" in p:
                Z = K.tutma(dict(HN=m["h"], AN=m["a"]), [], p, K.arsiv_oku()); R.append(f"{p}: " + (", ".join(f"{a} {x}/{n}" for a, x, n in Z) or "geçmişi yok") + " maçta tutardı"); continue
            def say(M, ev):
                V = [K.sonucla(p, ad, *((x[3], x[4]) if ev else (x[4], x[3]),) , ((x[5], x[6]) if ev else (x[6], x[5])) if None not in x[5:7] else None) for x in M]
                V = [v for v in V if v is not None]; return f"{sum(V)}/{len(V)}"
            R.append(f"{p}: {m['h']} {say(G['h'], 1)} (evinde {say([x for x in G['h'] if x[1]], 1)}), {m['a']} {say(G['a'], 0)} (deplasmanda {say([x for x in G['a'] if not x[1]], 0)}), aralarında {say(G['ara'], 1)}")
        if any("Korner" in p for p in P[k]):
            for t_, L in ((m["h"], (m.get("krn") or {}).get("h", [])[:10]), (m["a"], (m.get("krn") or {}).get("a", [])[:10])):
                R.append(f"{t_} korner (kendi-rakip): " + " · ".join(f"{x[0][5:]} {'İ' if x[1] else 'D'} {x[2]} {x[3]}-{x[4]}" + (f" (İY {x[5]}-{x[6]})" if x[5] is not None else "") for x in L))
        for t_, L in ((m["h"], G["h"][:10]), (m["a"], G["a"][:10]), ("Aralarında", G["ara"][:5])):
            R.append(f"{t_}: " + " · ".join(f"{x[0][5:]} {'İ' if x[1] else 'D'} {x[2]} {x[3]}-{x[4]} {x[7]}" for x in L))
    return R

def main():
    t = K.simdi(); P = kuponlar(t.date())
    ev = K.bulten() or []
    if ev: hareket.guncelle(ev, t)
    NE = [e for e in ev if e["GT"] == 2 and e["_l"].strip() == "NBA"]; N = [(e["HN"], e["AN"], e["_t"]) for e in NE if str(e["C"]) in P]
    try: NB = nba.guncelle(N, t, NE)
    except (KeyError, TypeError, ValueError) as h: NB = {}; print("nba:", type(h).__name__, h)
    if not P: print("kupon yok"); return
    E = {str(e["C"]): e for e in ev}; O = K.oku(YOL, {}); D = O.get("mac", {}); D = {k: v for k, v in D.items() if k in P}
    for k in P:
        e = E.get(k)
        if e and e["_t"] > t:
            m = D.setdefault(k, {}); m.update(h=e["HN"], a=e["AN"], sp=e["GT"], bas=e["_t"].isoformat(timespec="minutes"), oran=oranlar(e), zaman=t.isoformat(timespec="minutes"))
            for p in P[k]:      # kupondaki seçimin gün içi izi: yalnızca oran değişince yeni nokta
                o = m["oran"].get(p); z = m.setdefault("iz", {}).setdefault(p, [])
                if o and (not z or z[-1][1] != o[0]): z.append([m["zaman"], *o])
        m = D.get(k)
        if not m: continue
        kalan = (dt.datetime.fromisoformat(m["bas"]) - t).total_seconds() / 60
        try:
            if m.get("gun") != str(t.date()) and kalan > 0: m.update(takim_verisi(k, m["sp"]), gun=str(t.date()))
            if m["sp"] == 1 and not m.get("kadro") and -30 < kalan < 90: m["kadro"] = kadro(k)
        except (ConnectionError, KeyError, TypeError, ValueError) as h: print(k, type(h).__name__, h)
        m.setdefault("gec", dict(h=[], a=[], ara=[]))
    try:
        F = {k: (m["h"], m["a"], dt.datetime.fromisoformat(m["bas"])) for k, m in D.items() if m["sp"] == 1 and dt.datetime.fromisoformat(m["bas"]) > t}
        for k, e in (bsd.bul(K.cek, F) or {}).items(): bsd.guncelle(K.cek, D[k], e, t)
    except (KeyError, TypeError, ValueError) as h: print("bsd:", type(h).__name__, h)
    for k, m in D.items():
        if m["sp"] == 2 and NB.get("takim") and "NBA" in (E.get(k) or {}).get("_l", ""): m["nba"] = dict(h=nba.gelmez(NB, m["h"]), a=nba.gelmez(NB, m["a"]))
    A = K.arsiv_oku()
    for k, m in D.items():
        if any("Korner" in p for p in P.get(k, ())) and m.get("h"): m["krn"] = dict(h=kornerler(A, m["h"]), a=kornerler(A, m["a"]))
    K.yaz(YOL, dict(zaman=t.isoformat(timespec="minutes"), mac=D))
    try: onu.guncelle(D, t)
    except (KeyError, TypeError, ValueError) as h: print("maç önü:", type(h).__name__, h)
    y = os.path.join(K.AUTO, "ozet.md")
    if sys.argv[1:] == ["ozet"] and D and os.path.exists(y):
        with open(y, encoding="utf8") as f: s = f.read()
        with open(y, "w", encoding="utf8") as f: f.write(s.split("\n## Puan durumu")[0].rstrip() + "\n\n## Puan durumu ve maç sıklığı\n" + "\n".join(ozet_satirlari(D)) + "\n\n## Kadro, hakem ve son 10 maç ortalaması (BSD)\n" + ("\n".join(f"{k} | {x}" for k, m in D.items() if dt.datetime.fromisoformat(m["bas"]) > t and (x := bsd.satir(m))) or "gelmedi") + ("\n\n## NBA eksik oyuncular (Realtime Sports)\n" + "\n".join(NS) if (NS := nba.satirlar(NB, N)) else "") + "\n\n## Son maçlar (İ iç saha, D deplasman, sonda lig kısaltması; skor takımın gözünden)\n" + "\n".join(son_maclar(D, P, t)) + "\n")
    print(f"{len(D)} maç dosyası, {sum(bool(m.get('tablo')) for m in D.values())} puan durumu, {sum(m.get('zaman') == t.isoformat(timespec='minutes') for m in D.values())} güncel oran")

if __name__ == "__main__": main()
