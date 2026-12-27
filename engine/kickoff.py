"""KickoffAPI (kickoffapi.com): yedek sakat ve cezalı listesi. Yalnızca BSD gelmediyse kullanılır; bilgidir, yüzdeye girmez.
Ücretsiz plan günde 100, dakikada 30 istek (anahtar: KICKOFF_KEY). Şart: sitede bağlantılı "Powered by KickoffAPI" yazısı dursun."""
import datetime as dt, json, os, time
from dis_gorus import esle

U = "https://api.kickoffapi.com/api/v2"; MAC = 25      # günde en çok bu kadar maç: 25 x 2 takım + maç listesi, 100 istek hakkının içinde

def al(cek, yol):
    k = os.environ.get("KICKOFF_KEY", "").strip()
    if not k: raise ValueError("anahtar bekliyor")
    b = cek("kickoff", U + yol, {"x-api-key": k}); return None if b is None else json.loads(b)["data"]

def bul(L, fut):
    """{Nesine kodu: KickoffAPI maçı}; saat ve iki takım adı birlikte tutmalı."""
    R = {}
    for e in fut:
        Y = [m for m in L if m.get("home") and m.get("away") and abs((dt.datetime.fromisoformat(m["date"].replace("Z", "+00:00")) - e["_t"]).total_seconds()) <= 900]
        x, y = esle(e["HN"], {m["home"]["name"] for m in Y}), esle(e["AN"], {m["away"]["name"] for m in Y})
        if x and y and (m := next((m for m in Y if (m["home"]["name"], m["away"]["name"]) == (x, y)), None)): R[str(e["C"])] = m
    return R

def oyuncular(L, mac):
    """Yalnızca bu maça bağlı kayıtlar: liste bütün sezonu kapsadığı için maçı yazmayan ya da başka maça ait satır eski sayılır."""
    return list(dict.fromkeys(f"{x['player']['name']} ({x.get('reason') or x.get('type') or 'yok'})" for x in L if (x.get("player") or {}).get("name") and (x.get("fixture") or {}).get("id") == mac))

def maclar(cek, fut):
    L = []
    for g in sorted({str(e["_t"].astimezone(dt.timezone.utc).date()) for e in fut}):
        d = al(cek, f"/fixtures?date={g}&limit=2000")
        if d is None: return None
        L += d
    return bul(L, fut)

def eksik(cek, fut, gun, bekle=2.1):
    fut = sorted(fut, key=lambda e: e["_t"])[:MAC]; M = maclar(cek, fut)
    if M is None: return None
    print(f"kickoff: {len(M)}/{len(fut)} maç eşleşti"); O = {}
    for e in fut:
        m = M.get(str(e["C"])); R = {}
        for k, z in (("HN", "home"), ("AN", "away")) if m else ():
            time.sleep(bekle); d = al(cek, f"/injuries?team={m[z]['id']}&season={m['league']['season']}")
            if d is None: return None
            I = [x["injury"] if isinstance(x.get("injury"), dict) else {} for x in d]; T = {str((x.get("team") or {}).get("id")) for x in d}
            Z = sorted({v[:10] for q in (*I, *d) for v in q.values() if isinstance(v, str) and v[:2] == "20" and v[4:5] == "-"})
            print(f"kickoff {e[k]}: {len(d)} kayıt, {len(T)} ayrı takım (istenen {'var' if m[z]['id'] in T else 'yok'}), {len({(x.get('player') or {}).get('id') for x in d})} oyuncu, tarihler {Z[:2]}..{Z[-3:]}, injury {json.dumps(d[0].get('injury'))[:200] if d else ''}")
            if (y := oyuncular(d, m["id"])): R[e[k]] = y      # boş liste "eksik yok" demek değildir, yazılmaz
        if R: O[str(e["C"])] = {"eksik": R}
    return O

def yokla(cek, fut):
    """Asıl kaynak çalışırken yedeğin hazır olduğunu denetler: maç listesi ve tek takımın sakat listesi. Günlükte yalnızca alan adları görünür."""
    M = maclar(cek, sorted(fut, key=lambda e: e["_t"])[:MAC])
    if M is None: return None
    if M:
        m = next(iter(M.values())); d = al(cek, f"/injuries?team={m['home']['id']}&season={m['league']['season']}")
        if d is None: return None
        print(f"kickoff yoklama: {len(M)} maç eşleşti, sakat listesinde {len(d)} kayıt, bu maça bağlı {len(oyuncular(d, m['id']))}, alanlar {sorted(d[0]) if d else []}")
    return len(M)
