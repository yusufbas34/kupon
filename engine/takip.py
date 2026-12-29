#!/usr/bin/env python3
"""Maç nöbetçisi: yayındaki kupon maçlarına kendi saatlerine göre bakar (takip.yml).
  maç önü      50 (gerekirse 20) dakika kala kadro ve oran -> onu.json (onu.py); yalnızca uyarı, kupon değişmez
  devre arası  ilk yarı skoru ve ilk yarı kornerleri -> devre.json; "İY" seçimleri burada sonuçlanır
  maç bitişi   sonuç -> sonuc.json
  oranlar      yarım saatte bir ve maçlardan 8 dakika önce bütün maçların oranı -> hareket.json, başlayanlar data/arsiv/kapanis-*.csv
Maç o an hâlâ sürüyorsa (uzatma, geç başlama) kısa aralıkla yeniden bakar; arada hiçbir siteye istek atmaz.
GitHub zamanlamaları saatlerce geciktiği için tek tek zamanlama yerine maçın saatini bekler."""
import datetime as dt, json, os, subprocess, sys, time, urllib.request
import hareket, kupon as K, onu

# Başlama saatinden sonra kaçıncı dakikada bakılacağı: (devre arası, bitiş)
SAAT = {"futbol": (50, 111), "basket": (52, 118), "nba": (68, 142)}
TEKRAR, OMUR, TAZELE, VAZGEC = 5, 5.3 * 3600, 1800, 5 * 3600      # dakika; saniye
DEVRE = os.path.join(K.AUTO, "devre.json")
U_CANLI = "https://sportsbookv2.iddaa.com/sportsbook/events?st=1&type=1&version=0"

def tur(c, i): return "futbol" if "basketbol" not in (c.get("sport"), i.get("sport")) else "nba" if "NBA" in i.get("l", "") else "basket"

def isler(simdi):
    """[(saat, "onu" | "devre" | "bitis", kod)]: yayındaki, sonucu yazılmamış maçların bakılacak saatleri"""
    S = K.oku(os.path.join(K.AUTO, "sonuc.json"), {}); DV = K.oku(DEVRE, {}); ON = K.oku(onu.YOL, {}); R = set()
    for g in (simdi.date() - dt.timedelta(days=1), simdi.date()):
        for c in K.oku(os.path.join(K.VERI, f"{g}.json"), {}).get("coupons", []):
            for i in c["items"]:
                if not i.get("code") or i.get("res", "pending") != "pending" or f"{i['code']}|{i['p']}" in S.get(str(g), {}): continue
                s, d = map(int, i["t"].replace(".", ":").split(":")); y, b = SAAT[tur(c, i)]
                bas = dt.datetime.combine(g + dt.timedelta(days=s < 7), dt.time(s, d), simdi.tzinfo); dk = lambda n: bas + dt.timedelta(minutes=n)
                if (simdi - bas).total_seconds() >= VAZGEC: continue
                if (o := onu.isler(i["code"], i["p"], g, bas, simdi, ON)): R.add((o, "onu", int(i["code"])))
                if str(i["code"]) not in DV and simdi < dk(b): R.add((dk(y), "devre", int(i["code"])))
                R.add((dk(b), "bitis", int(i["code"])))
    return sorted(R)

def devre_al(kodlar):
    """İlk yarısı biten maçlar: {kod: {"iy": [ev, dep], "korner": [ev, dep] ya da yok}}. Korneri Nesine yalnızca devre arasında ilk yarı sayısı olarak verir;
    ikinci yarı başladıysa iddaa.com'un ayrı tuttuğu ilk yarı korneri (hco) kullanılır. İkisi de yoksa boş kalır, tahmin edilmez."""
    b = K.cek("nesine_skor", K.U_SKOR, K.NESINE, kodlar); R = {}; canli = None
    for d in json.loads(b).get("d") or [] if b else []:
        E = {s["T"]: [s["H"], s["A"]] for s in d.get("ES") or []}
        if 2 not in E: continue      # ilk yarı sürüyor
        z = R[str(d["C"])] = dict(iy=E[2], zaman=K.simdi().isoformat(timespec="minutes"))
        if d.get("BTIP") == 2: continue
        k = next(([int(s["H"]), int(s["A"])] for s in d.get("SE") or [] if s["ET"] == 1), None)
        if not str(d.get("ST", "")).upper().startswith("D.A"):
            k = None
            if canli is None:
                x = K.cek("iddaa_canli", U_CANLI); x = (json.loads(x).get("data") or {}) if x else {}; canli = {e.get("bri"): (x.get("sc") or {}).get(str(e["i"])) for e in x.get("events") or []}
            # canlıda maç kodu değişir, Betradar numarası aynı kalır
            q = canli.get(d.get("LSBRID")) or {}; h, a = q.get("ht") or {}, q.get("at") or {}
            if None not in (h.get("hco"), a.get("hco")): k = [h["hco"], a["hco"]]
        if k: z["korner"] = k
    return R

def git(*a): return subprocess.run(["git", *a], capture_output=True, text=True)

def tazele(): git("fetch", "-q", "origin", "main"); git("reset", "-q", "--hard", "origin/main")

def isle(yeni):
    """En güncel depo üstünde sonuçları yeniden hesaplar; başkası araya girerse baştan dener."""
    for _ in range(4):
        tazele()
        if yeni: D = K.oku(DEVRE, {}) | yeni; K.yaz(DEVRE, {k: D[k] for k in list(D)[-60:]})
        K.sonuc(); K.karne()
        try: K.canli_isle()
        except Exception as x: print("canlı öneri:", x)
        git("add", "data/auto/sonuc.json", "data/auto/karne.json", "data/auto/hata.json", "data/auto/hafta.json", "data/auto/kaynaklar.json", "data/auto/devre.json", "data/auto/canli.json", "data/auto/kod.json")
        git("commit", "-qm", f"Maç sonucu {K.simdi():%Y-%m-%d %H.%M}")
        p = git("push", "-q", "origin", "HEAD:main")
        if p.returncode == 0: return True
        print(p.stderr); time.sleep(5)
    return False

def maconu():
    """Maç dosyasını (kadro, oran) ve maç önü kontrolünü yeniler. Gönderilemezse en güncel depo üstünde yeniden dener."""
    for _ in range(3):
        tazele()
        try: p = subprocess.run([sys.executable, "engine/dosya.py"], capture_output=True, text=True, timeout=240); print(p.stdout[-400:], p.stderr[-600:], flush=True)
        except subprocess.TimeoutExpired: print("maç önü: süre aşıldı"); return
        git("add", "data/auto/dosya.json", "data/auto/hareket.json", "data/auto/onu.json", "data/auto/nba.json", "data/auto/kaynaklar.json", "data/arsiv")
        if git("diff", "--cached", "--quiet").returncode == 0: return
        git("commit", "-qm", f"Maç önü kontrolü {K.simdi():%Y-%m-%d %H.%M}")
        if git("push", "-q", "origin", "HEAD:main").returncode == 0: return
        time.sleep(5)

def oranlar():
    """Yalnızca Nesine bülteni: tek istek. Gönderilemezse en güncel depo üstünde bir kez daha dener."""
    ev = K.bulten()
    if not ev: return
    for _ in range(2):
        tazele(); hareket.guncelle(ev, K.simdi()); git("add", "data/auto/hareket.json", "data/arsiv")
        if git("diff", "--cached", "--quiet").returncode == 0: return
        git("commit", "-qm", f"Güncel oranlar {K.simdi():%Y-%m-%d %H.%M}")
        if git("push", "-q", "origin", "HEAD:main").returncode == 0: return
        time.sleep(3)

def nobet():
    son = time.time() + OMUR; bak = None; ERT = {}      # ertelenen iş -> yeniden bakılacak saat
    while True:
        tazele(); an = K.simdi(); B = sorted((max(s, ERT.get((t, k), s)), t, k) for s, t, k in isler(an))
        if not B: print("bekleyen maç yok"); return False
        simdiki = [(t, k) for s, t, k in B if s <= an]
        if simdiki:
            dv = sorted({k for t, k in simdiki if t == "devre"}); bt = sorted({k for t, k in simdiki if t == "bitis"})
            yeni = devre_al(dv) if dv else {}; bitti = K.skor_al(bt) if bt else {}
            if any(t == "onu" for t, _ in simdiki): maconu()
            print(f"{an:%H.%M} devre arası: {len(yeni)}/{len(dv)}, bitiş: {len(bitti)}/{len(bt)}", flush=True)
            if yeni or bitti: isle(yeni)
            for t, k in simdiki: ERT[t, k] = K.simdi() + dt.timedelta(minutes=TEKRAR)
            continue
        o = hareket.bakis(K.oku(hareket.YOL, {}), an, bak)
        if o <= an:
            bak = an
            try: oranlar()
            except Exception as x: print("oranlar:", type(x).__name__, x)
            continue
        kalan = (min(B[0][0], o) - an).total_seconds(); omur = son - time.time()
        if omur <= 0: return True      # süre doldu, yeni nöbetçi devralır
        print(f"sıradaki bakış {B[0][0]:%d.%m %H.%M}, {dict(onu='maç önü', devre='devre arası', bitis='maç bitişi')[B[0][1]]}", flush=True)
        time.sleep(max(1, min(kalan, omur, TAZELE)))      # yarım saatte bir yalnızca depoyu tazeler: yeni kupon çıktıysa görür

if __name__ == "__main__":
    if not os.environ.get("GITHUB_ACTIONS"): sys.exit("yalnızca GitHub Actions'ta çalışır (depoyu origin/main'e sıfırlar)")
    git("config", "user.name", "kupon-bot"); git("config", "user.email", "kupon-bot@users.noreply.github.com")
    d = nobet()
    with open(os.environ["GITHUB_OUTPUT"], "a") as f: f.write(f"devam={'evet' if d else 'hayir'}\n")
