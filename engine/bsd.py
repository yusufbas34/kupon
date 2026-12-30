"""BSD (sports.bzzoiro.com): sakat ve cezalılar, tahmini ve açıklanan ilk 11, hakem, son 10 maçın korner, kart ve xG ortalaması.

Bilgidir, güven yüzdesine girmez. Anahtar GitHub Secrets'ta (BSD_KEY); ücretsiz plan günde 7.500 istek.
Lisans: saklamak, yapay zekâyla işlemek ve göstermek serbest, ham veriyi toplu dağıtmak yasak; o yüzden yalnızca özet saklanır."""
import datetime as dt, json, os
from dis_gorus import esle

U = "https://sports.bzzoiro.com/api/v2"
DURUM = {"injured": "sakat", "suspended": "cezalı", "doubtful": "şüpheli", "questionable": "şüpheli"}
SAAT = 3      # kadro bilgisi bu kadar saatte bir, son 90 dakikada ilk 11 açıklanana kadar her turda yenilenir

def al(cek, yol):
    k = os.environ.get("BSD_KEY", "").strip()
    if not k: raise ValueError("anahtar bekliyor")
    b = cek("bsd", U + yol, {"Authorization": f"Token {k}"})
    return None if b is None else json.loads(b)

def bul(cek, maclar):
    """maclar: {kod: (ev, dep, başlama)} -> {kod: BSD maçı}; saat ve iki takım adı birlikte tutmalı. Ulaşılamazsa None."""
    if not maclar: return {}
    G = [t.astimezone(dt.timezone.utc).date() for *_, t in maclar.values()]; L = []; u = f"/events/?date_from={min(G)}&date_to={max(G)}&limit=200"
    for i in range(5):
        d = al(cek, f"{u}&offset={200 * i}")
        if d is None: return None
        L += d["results"]
        if not d.get("next"): break
    R = {}
    for kod, (h, a, t) in maclar.items():
        Y = [m for m in L if abs((dt.datetime.fromisoformat(m["event_date"].replace("Z", "+00:00")) - t).total_seconds()) <= 900]
        x, y = esle(h, {m["home_team"] for m in Y}), esle(a, {m["away_team"] for m in Y})
        if x and y and (m := next((m for m in Y if (m["home_team"], m["away_team"]) == (x, y)), None)): R[str(kod)] = m
    return R

def kadro(d):
    """/lineups/ yanıtı -> {eksik: {h, a}, durum, dizilis, on1}"""
    N = d.get("unavailable_players") or {}; L = d.get("lineups") or {}; T = (("h", "home"), ("a", "away"))
    return dict(eksik={k: [f"{x['name']} ({DURUM.get(x.get('status'), 'yok')})" for x in N.get(z) or []] for k, z in T},
                durum={"confirmed": "açıklandı", "predicted": "tahmini"}.get(d.get("lineup_status")),
                dizilis={k: (L.get(z) or {}).get("formation") for k, z in T}, on1={k: [x["short_name"] for x in (L.get(z) or {}).get("players") or []] for k, z in T})

def ortalama(d):
    """Takımın son 10 maçı -> {korner, sari, xg: [maç başı ortalama, maç sayısı]}"""
    s = ((d or {}).get("overall") or {}).get("stats") or {}
    return {k: [round(s[z]["average"], 1), s[z]["matches"]] for k, z in (("korner", "corner_kicks"), ("sari", "yellow_cards"), ("xg", "expected_goals")) if (s.get(z) or {}).get("matches")}

def guncelle(cek, m, e, t):
    """Maç dosyasındaki bsd bölümü; m: dosya.json maçı, e: BSD maçı."""
    import korner
    B = m.setdefault("bsd", {}); T = korner.oku().get("takim", {}); B["kt"] = {k: [round(g[1] + g[2], 1), g[0]] for k, z in (("h", "home_team_id"), ("a", "away_team_id")) if (g := (T.get(str(e.get(z))) or {}).get("g")) and g[0]}
    kalan = (dt.datetime.fromisoformat(m["bas"]) - t).total_seconds() / 60
    if B.get("gun") != str(t.date()):
        if (r := e.get("referee_id")) and (d := al(cek, f"/referees/{r}/")) and d.get("matches"):
            B["hakem"] = dict(ad=d["name"], mac=d["matches"], sari=d["avg_yellow_per_match"], kirmizi=d["avg_red_per_match"], gol=d["avg_goals_per_match"], faul=d["avg_fouls_per_match"])
        F = {k: ortalama(al(cek, f"/teams/{e[z]}/form/?last=10")) for k, z in (("h", "home_team_id"), ("a", "away_team_id"))}
        if any(F.values()): B["ort"] = F
        if (h := e.get("weather") or {}).get("description"): B["hava"] = dict(ne=h["description"], c=h.get("temperature_c"), ruzgar=h.get("wind_speed"))
        B["gun"] = str(t.date())
    if B.get("durum") == "açıklandı": return
    if B.get("zaman") and kalan > 90 and (t - dt.datetime.fromisoformat(B["zaman"])).total_seconds() < SAAT * 3600: return
    d = al(cek, f"/events/{e['id']}/lineups/")
    if not d: return
    y = kadro(d); eski = B.get("on1") if B.get("durum") == "tahmini" else None
    if y["durum"] == "açıklandı" and eski:      # tahminde olup ilk 11'e girmeyenler
        B["surpriz"] = {k: [x for x in eski[k] if x not in y["on1"][k]] for k in "ha" if y["on1"][k]}
    B.update(y, zaman=t.isoformat(timespec="minutes"))

def satir(m):
    """Ajanlar için tek satır."""
    B = m.get("bsd") or {}; P = []
    if B.get("zaman"): P += [f"{m[k]} eksik: {', '.join(B['eksik'][k][:8]) or 'bildirilen yok'}" for k in "ha"] + [f"ilk 11 {B['durum'] or 'yok'}"]
    if (h := B.get("hakem")): P.append(f"hakem {h['ad']} ({h['mac']} maç: {h['sari']} sarı, {h['faul']} faul, {h['gol']} gol)")
    for k in "ha":
        if (o := (B.get("ort") or {}).get(k)): P.append(f"{m[k]} son 10: " + ", ".join(f"{ad} {o[z][0]}" for z, ad in (("sari", "gördüğü sarı"), ("xg", "ürettiği xG")) if z in o))
    if (q := B.get("kt")): P.append("maç başına TOPLAM korner (iki takım birlikte; bunları birbiriyle toplama, beklenti ikisinin ortalamasına yakındır): " + ", ".join(f"{m[k]} maçlarında {q[k][0]} ({q[k][1]} maç)" for k in "ha" if k in q))
    return " | ".join(P)

def eksikler(cek, fut, gun):
    """dis_gorus kaynağı: {maç kodu: {"eksik": {takım: [oyuncu (durum)]}}}"""
    M = {e["C"]: (e["HN"], e["AN"], e["_t"]) for e in fut}; Y = bul(cek, M)
    if Y is None: return None
    O = {}
    for c, b in Y.items():
        d = al(cek, f"/events/{b['id']}/lineups/")
        if d is None: return None
        x = kadro(d)["eksik"]; O[c] = {"eksik": {M[int(c)][0]: x["h"], M[int(c)][1]: x["a"]}}
    return O
