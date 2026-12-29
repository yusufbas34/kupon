# Danışman

Sitedeki "Danışmana sor" düğmesi buraya maç kodunu yollar. Bu küçük program Claude API'ye sorar, cevabı saklar ve siteye geri verir. API anahtarı yalnızca Cloudflare'de durur, sayfaya ya da bu depoya yazılmaz.

## Bir kerelik kurulum
1. https://console.anthropic.com adresinde hesap aç, bakiye yükle, aylık harcama sınırı koy ve bir API anahtarı oluştur.
2. Cloudflare'de Workers & Pages → Create → bu depoyu seç, ayarlara dokunmadan kur (kökteki `wrangler.jsonc` danışmanı kurar; her main güncellemesinde kendiliğinden yenilenir).
3. Kurulum bitince Settings → Variables and Secrets → Add: tür **Secret**, ad `ANTHROPIC_API_KEY`, değer anahtarın.
4. Çıkan `https://kupon.….workers.dev` adresini (gizli değildir) `ayar.json` içindeki `danisman` alanına yaz.

## Site şifresi
Settings → Variables and Secrets → Add: tür **Secret**, ad `SIFRE`, değer sitenin giriş şifresi. Kaydedilince site girişte şifre sorar, merdiven işaretleri cihazlar arasında eşlenir. Değiştirince bütün cihazlar yeniden sorar; silinince site açılır. Şifre depoya ya da sohbete yazılmaz. Kilit sayfanın önündedir: depo herkese açık olduğu için veri dosyalarını adresiyle bilen okuyabilir.

## Sınırlar
- Yalnızca yayındaki kuponda olan ve başlamamış maçlar.
- Maç ve kupon başına bir cevap; kupona 10 üzerinden puan da verir; başarısız olursa en çok 2 deneme. Günde en çok 16 soru (`GUNLUK`).
- Güven sabahkinden yüksek olamaz; oranı karşılamıyorsa karar "pas" olur. Kupona dokunmaz.
- Site açık olduğu için düğmeye ziyaretçiler de basabilir. Harcamayı günlük sınır ve Anthropic'teki harcama sınırı tutar.

Yerelde denemek için depo kökünde `.dev.vars` dosyasına anahtarı yaz, `npx wrangler dev` çalıştır.
