# Danışman

Sitedeki "Danışmana sor" düğmesi buraya maç kodunu yollar. Bu küçük program Claude API'ye sorar, cevabı saklar ve siteye geri verir. API anahtarı yalnızca Cloudflare'de durur, sayfaya ya da bu depoya yazılmaz.

## Bir kerelik kurulum
1. https://console.anthropic.com adresinde hesap aç, bakiye yükle, aylık harcama sınırı koy ve bir API anahtarı oluştur.
2. [Cloudflare'e kur](https://deploy.workers.cloudflare.com/?url=https://github.com/yusufbas34/kupon/tree/main/worker) bağlantısını aç, ücretsiz hesapla gir. `ANTHROPIC_API_KEY` alanına anahtarı yapıştır, kur.
3. Çıkan `https://kupon-danisman.….workers.dev` adresini (gizli değildir) `ayar.json` içindeki `danisman` alanına yaz.

## Sınırlar
- Yalnızca yayındaki kuponda olan ve başlamamış maçlar.
- Maç başına bir cevap; başarısız olursa en çok 2 deneme. Günde en çok 8 soru (`GUNLUK`).
- Güven sabahkinden yüksek olamaz; oranı karşılamıyorsa karar "pas" olur. Kupona dokunmaz.
- Site açık olduğu için düğmeye ziyaretçiler de basabilir. Harcamayı günlük sınır ve Anthropic'teki harcama sınırı tutar.

Yerelde denemek için `.dev.vars.example` dosyasını `.dev.vars` olarak kopyala, `npm install`, `npm run dev`.
