#!/usr/bin/env python3
"""Maç nöbetçisi: yayındaki kupon maçları bitince sonucu birkaç dakika içinde sonuc.json'a işler (takip.yml).
GitHub zamanlamaları saatlerce geciktiği için tek tek zamanlama yerine maçın bitişini bekler."""
import datetime as dt, os, subprocess, sys, time
import kupon as K

SURE = {1: 108, 2: 125}      # başlamadan bitişe en erken dakika (futbol, basketbol)
ARA, OMUR, ERKEN, VAZGEC = 240, 5.3 * 3600, 3 * 3600, 5 * 3600

def bekleyen(simdi):
    """[(kod, en erken bitiş)]: sonucu yazılmamış, başlayalı 5 saati geçmemiş yayındaki maçlar"""
    S = K.oku(os.path.join(K.AUTO, "sonuc.json"), {}); R = []
    for g in (simdi.date() - dt.timedelta(days=1), simdi.date()):
        for c in K.oku(os.path.join(K.VERI, f"{g}.json"), {}).get("coupons", []):
            for i in c["items"]:
                if not i.get("code") or i.get("res", "pending") != "pending" or f"{i['code']}|{i['p']}" in S.get(str(g), {}): continue
                s, d = map(int, i["t"].replace(".", ":").split(":"))
                bas = dt.datetime.combine(g + dt.timedelta(days=s < 7), dt.time(s, d), simdi.tzinfo)
                if (simdi - bas).total_seconds() < VAZGEC: R.append((int(i["code"]), bas + dt.timedelta(minutes=SURE[2 if c.get("sport") == "basketbol" else 1])))
    return R

def git(*a): return subprocess.run(["git", *a], capture_output=True, text=True)

def isle():
    """En güncel depo üstünde sonuçları yeniden hesaplar; başkası araya girerse baştan dener."""
    for _ in range(4):
        git("fetch", "-q", "origin", "main"); git("reset", "-q", "--hard", "origin/main")
        K.sonuc(); K.karne()
        git("add", "data/auto/sonuc.json", "data/auto/karne.json", "data/auto/kaynaklar.json")
        git("commit", "-qm", f"Maç sonucu {K.simdi():%Y-%m-%d %H.%M}")
        p = git("push", "-q", "origin", "HEAD:main")
        if p.returncode == 0: return True
        print(p.stderr); time.sleep(5)
    return False

def nobet():
    son = time.time() + OMUR
    while True:
        an = K.simdi(); B = bekleyen(an)
        if not B: print("bekleyen maç yok"); return False
        kalan = (min(b for _, b in B) - an).total_seconds()
        if kalan > ERKEN: print("sıradaki maçın bitmesine çok var"); return False
        if time.time() + max(kalan, 0) > son: return True      # süre doldu, yeni nöbetçi devralır
        if kalan > 0: print(f"{kalan/60:.0f} dakika bekleniyor", flush=True); time.sleep(kalan); continue
        if K.skor_al(sorted({k for k, b in B if b <= an})): isle()
        git("checkout", "-q", "--", "data"); time.sleep(ARA)

if __name__ == "__main__":
    if not os.environ.get("GITHUB_ACTIONS"): sys.exit("yalnızca GitHub Actions'ta çalışır (depoyu origin/main'e sıfırlar)")
    git("config", "user.name", "kupon-bot"); git("config", "user.email", "kupon-bot@users.noreply.github.com")
    d = nobet()
    with open(os.environ["GITHUB_OUTPUT"], "a") as f: f.write(f"devam={'evet' if d else 'hayir'}\n")
