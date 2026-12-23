"""python3 engine/test_kupon.py : sonuç işleyiciyi arşivdeki gerçek kuponlarla karşılaştırır."""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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
sys.exit(bool(kotu))
