// Danışman aracısı: sitedeki düğme buraya yalnızca maç kodu yollar, Claude API anahtarı burada gizli kalır.
import { DurableObject } from "cloudflare:workers";
import Anthropic from "@anthropic-ai/sdk";
import { anahtarUret, anahtarGecerli, ayni, ozetle, isaretDenetle, isaretBirlestir, canliDenetle, macIst, macBul, kuponBul, soru, denetle, bugun, SEMA, SISTEM, editorMetni, editorSoru } from "./hesap.js";

let IST = {};
const TAKILDI = 8 * 6e4, DENEME = 2;

export default {
  async fetch(req, env) {
    const kok = req.headers.get("Origin"), izin = kok === env.IZINLI;
    const bas = { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", Vary: "Origin", ...(izin ? { "Access-Control-Allow-Origin": kok } : {}) };
    const ver = (d, s = 200) => new Response(JSON.stringify(d), { status: s, headers: bas });
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: { ...bas, "Access-Control-Allow-Methods": "GET, POST", "Access-Control-Allow-Headers": "Authorization, Content-Type", "Access-Control-Max-Age": "86400" } });
    if (!izin) return ver({ durum: "hata", neden: "izin" }, 403);
    const yer = new URL(req.url).pathname, SIFRE = String(env.SIFRE || "").trim();
    if (yer === "/giris" || yer === "/merdiven") {      // site girişi ve merdiven işaretleri: şifre yalnızca Cloudflare'de gizli değişken olarak durur
      const d = env.DEFTER.get(env.DEFTER.idFromName("ana")), a = (req.headers.get("Authorization") || "").replace(/^Bearer /, ""), var_ = SIFRE && (await anahtarGecerli(a, SIFRE));
      const govde = async n => { try { const t = await req.text(); return t.length > n ? null : JSON.parse(t); } catch { return null; } };
      if (yer === "/giris" && req.method === "GET") return a && SIFRE && !var_ ? ver({ durum: "hata", neden: "anahtar" }, 401) : ver({ sifre: !!SIFRE });
      if (yer === "/giris" && req.method === "POST") {
        if (!SIFRE) return ver({ sifre: false });
        const kim = (await ozetle("ip:" + (req.headers.get("CF-Connecting-IP") || "?") + SIFRE)).slice(0, 16), b = await govde(1000);
        if (!(await d.denemeHakki(kim))) return ver({ durum: "hata", neden: "bekle" }, 429);
        if (!(await ayni(String(b?.sifre ?? "").trim(), SIFRE))) return ver({ durum: "hata", neden: "yanlis" }, 401);
        await d.denemeSil(kim); return ver({ anahtar: await anahtarUret(SIFRE) });
      }
      if (yer === "/merdiven" && req.method === "POST") {
        if (!var_) return ver({ durum: "hata", neden: "anahtar" }, 401);
        const g = isaretDenetle(await govde(300000));
        return g ? ver({ gun: await d.isaretler(g) }) : ver({ durum: "hata", neden: "veri" }, 400);
      }
      return ver({ durum: "hata", neden: "adres" }, 404);
    }
    if (new URL(req.url).pathname === "/canli-ist") {      // canlı maçların şut, isabet, xG, korner sayıları: Nesine'nin açık maç kaydı, tarayıcı doğrudan okuyamıyor
      const L = [...new Set((new URL(req.url).searchParams.get("k") || "").split(",").filter(x => /^\d{5,9}$/.test(x)))].slice(0, 20).map(Number), k = L.join();
      if (req.method !== "GET" || !L.length) return ver({ durum: "hata", neden: "adres" }, 404);
      if (IST.k !== k || Date.now() - IST.t > 2e4) {
        const d = await fetch("https://ls.nesine.com/api/v2/LiveScore/GetMatchDetailByCodeList", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(L), signal: AbortSignal.timeout(6000) }).then(r => (r.ok ? r.json() : null)).catch(() => null);
        if (!d) return ver({ durum: "hata", neden: "kaynak" }, 502);
        IST = { k, t: Date.now(), mac: macIst(d) };
      }
      return ver({ mac: IST.mac });
    }
    if (new URL(req.url).pathname === "/canli") {      // canlı ajanın önerileri: saklanır, sonucunu depodaki sistem bulur
      const d = env.DEFTER.get(env.DEFTER.idFromName("ana"));
      if (req.method === "GET") return ver({ liste: await d.canliListe() });
      if (req.method !== "POST") return ver({ durum: "hata", neden: "adres" }, 404);
      const g = (await req.text()).slice(0, 4000); let L; try { L = JSON.parse(g); } catch { L = null; }
      return ver({ eklenen: await d.canliEkle(canliDenetle(L)) });
    }
    const [, tip, no] = /^\/(mac|kupon)\/([grstu]?\d{1,12})$/.exec(new URL(req.url).pathname) || [], kod = no && (tip === "kupon" ? "k" : "") + no;
    if (!kod || !["GET", "POST"].includes(req.method)) return ver({ durum: "hata", neden: "adres" }, 404);
    const defter = env.DEFTER.get(env.DEFTER.idFromName("ana"));
    return ver(req.method === "GET" ? await defter.bak(kod) : await defter.sor(kod));
  },
};

/** Tek defter: aynı maç iki kez sorulmaz, günlük sınır aşılmaz */
export class Defter extends DurableObject {
  /** Yanlış şifre freni: 15 dakikada kişi başına 8, saatte toplam 100 deneme. Hak, şifre denenmeden düşülür */
  async denemeHakki(kim) {
    return this.ctx.blockConcurrencyWhile(async () => {
      const t = Date.now(), L = ((await this.ctx.storage.get("giris")) || []).filter(([, z]) => t - z < 36e5);
      if (L.length >= 100 || L.filter(([k, z]) => k === kim && t - z < 9e5).length >= 8) return false;
      await this.ctx.storage.put("giris", [...L, [kim, t]]); return true;
    });
  }
  async denemeSil(kim) { await this.ctx.storage.put("giris", ((await this.ctx.storage.get("giris")) || []).filter(([k]) => k !== kim)); }

  /** Merdiven işaretleri: gün başına en son değişiklik geçerli; silinen gün de (null) saklanır ki öteki cihazda geri gelmesin */
  async isaretler(gelen) {
    return this.ctx.blockConcurrencyWhile(async () => {
      const R = isaretBirlestir((await this.ctx.storage.get("merdiven")) || {}, gelen);
      await this.ctx.storage.put("merdiven", R); return R;
    });
  }

  async canliListe() { return [...(await this.ctx.storage.list({ prefix: "c:", reverse: true, limit: 300 })).values()]; }

  /** Aynı maçta aynı seçim günde bir kez yazılır, ilk oranı kalır; günde en çok 60 öneri, 30 gün saklanır */
  async canliEkle(L) {
    return this.ctx.blockConcurrencyWhile(async () => {
      const gun = bugun(), var_ = [...(await this.ctx.storage.list({ prefix: "c:" })).entries()], bu = var_.filter(([, x]) => x.g === gun); let n = 0;
      for (const x of L) {
        if (bu.length + n >= 60 || bu.some(([, y]) => y.kod === x.kod && y.p === x.p)) continue;
        await this.ctx.storage.put(`c:${Date.now()}:${x.kod}:${n++}`, { ...x, g: gun, z: Date.now() });
      }
      const eski = var_.filter(([, x]) => Date.now() - x.z > 30 * 864e5).map(([k]) => k).slice(0, 100);
      if (eski.length) await this.ctx.storage.delete(eski);
      return n;
    });
  }

  async bak(kod) {
    const k = await this.ctx.storage.get("m:" + kod);
    if (!k) return { durum: "yok" };
    if (k.durum === "calisiyor" && Date.now() - k.z > TAKILDI) return { durum: "hata", neden: "sure" };
    return k.durum === "tamam" ? { durum: "tamam", sonuc: k.sonuc } : { durum: k.durum, neden: k.neden };
  }

  async sor(kod) {
    if (!this.env.ANTHROPIC_API_KEY) return { durum: "hata", neden: "anahtar" };
    const al = u => fetch(this.env.SITE + u, { cf: { cacheTtl: 0 } }).then(r => (r.ok ? r.json() : null)).catch(() => null);
    const son = ((await al("data/index.json"))?.dates || []).slice().sort().filter(g => g <= bugun()).pop();
    const [gun, dosya, ajan] = await Promise.all([son && al(`data/${son}.json`), al("data/auto/dosya.json"), al("data/auto/ajan.json")]);
    const m = kod[0] === "k" ? kuponBul(gun, dosya, ajan, kod.slice(1)) : macBul(gun, dosya, ajan, kod);
    // Ağ beklemesi sırasında başka istek gelmiş olabilir: kilit burada, bölünmeden alınır
    return this.ctx.blockConcurrencyWhile(async () => {
      const once = await this.bak(kod), eski = await this.ctx.storage.get("m:" + kod);
      if (once.durum === "tamam" || once.durum === "calisiyor") return once;
      if (!gun) return { durum: "hata", neden: "site" };
      if (!m) return { durum: "hata", neden: "mac" };
      if (Date.now() >= m.bas) return { durum: "hata", neden: "basladi" };
      if ((eski?.deneme || 0) >= DENEME) return { durum: "hata", neden: "deneme" };
      const g = "g:" + bugun(), n = (await this.ctx.storage.get(g)) || 0;
      if (n >= Number(this.env.GUNLUK || 16)) return { durum: "hata", neden: "gunluk" };
      await this.ctx.storage.put({ [g]: n + 1, ["m:" + kod]: { durum: "calisiyor", z: Date.now(), deneme: (eski?.deneme || 0) + 1, m } });
      await this.ctx.storage.setAlarm(Date.now());
      return { durum: "calisiyor" };
    });
  }

  // Telefon bağlantısı kopsa da iş burada sürer
  async alarm() {
    for (const [ad, k] of await this.ctx.storage.list({ prefix: "m:" })) {
      if (k.durum !== "calisiyor") continue;
      if (k.basladi) { // önceki çalışma yarıda kesilmiş: kendiliğinden ikinci kez para harcama
        await this.ctx.storage.put(ad, { durum: "hata", neden: "sure", z: Date.now(), deneme: k.deneme });
        continue;
      }
      await this.ctx.storage.put(ad, { ...k, basladi: Date.now() });
      let son;
      try { son = { durum: "tamam", sonuc: await danis(this.env, k.m) }; }
      catch (e) {
        console.error("danışman", e?.status || "", e?.message);
        son = { durum: "hata", neden: e instanceof Anthropic.AuthenticationError || e instanceof Anthropic.PermissionDeniedError ? "anahtar" : e instanceof Anthropic.RateLimitError ? "yogun" : /credit|billing|spend/i.test(e?.message || "") ? "bakiye" : "cevap" };
      }
      // Anahtar, bakiye ya da yoğunluk sorunu ne maçın ne günün hakkını yer
      const geri = ["anahtar", "bakiye", "yogun"].includes(son.neden) ? 1 : 0, g = "g:" + bugun(k.z);
      if (geri) await this.ctx.storage.put(g, Math.max(0, ((await this.ctx.storage.get(g)) || 0) - 1));
      await this.ctx.storage.put(ad, { ...son, z: Date.now(), deneme: k.deneme - geri });
    }
    // Alarm çalışırken sıraya giren maç kaldıysa yeniden uyan
    if ([...(await this.ctx.storage.list({ prefix: "m:" })).values()].some(k => k.durum === "calisiyor" && !k.basladi)) await this.ctx.storage.setAlarm(Date.now());
  }
}

async function danis(env, m) {
  const c = new Anthropic({ apiKey: env.ANTHROPIC_API_KEY, maxRetries: 1, timeout: 4 * 6e4, ...(env.API_ADRES ? { baseURL: env.API_ADRES } : {}) });
  const E = (await Promise.all((m.maclar || [m]).map(async x => {
    const kod = String(x.i?.code || ""); if (!/^\d{5,9}$/.test(kod)) return [];
    const d = await fetch(`https://contentv2.iddaa.com/statistics/eventcommentary/${kod}`, { signal: AbortSignal.timeout(6000) }).then(r => (r.ok ? r.json() : null)).catch(() => null);
    return editorMetni(d).map(y => ({ mac: x.i.m, ...y }));
  }))).flat();
  console.log("editör yorumu", E.length);
  const messages = [{ role: "user", content: soru(m) + editorSoru(E) }], hepsi = [];
  for (let tur = 0; tur < 3; tur++) {
    const y = await c.beta.messages.stream({
      model: "claude-opus-5-6", max_tokens: 16000, system: SISTEM, messages,
      thinking: { type: "adaptive" },
      output_config: { effort: "medium", format: { type: "json_schema", schema: SEMA } },
      tools: [{ type: "web_search_20260318", name: "web_search", max_uses: 4 }],
      betas: ["server-side-fallback-2026-07-01"], fallbacks: "default",
    }).finalMessage();
    console.log("kullanım", JSON.stringify(y.usage));
    hepsi.push(...y.content);
    if (y.stop_reason === "pause_turn") { messages.push({ role: "assistant", content: y.content }); continue; }
    if (y.stop_reason !== "end_turn") throw new Error("durdu: " + y.stop_reason);
    // Arama öncesi ara notlar olabilir; cevap son metin bloğudur
    const t = y.content.filter(b => b.type === "text").map(b => b.text), oku = s => { try { return JSON.parse(s); } catch { return null; } };
    return denetle(oku(t.join("")) || oku(t.at(-1) || ""), m, hepsi);
  }
  throw new Error("çok uzun sürdü");
}
