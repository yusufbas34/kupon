# Kupon sistemi

GitHub Actions veriyi toplar, kuralları uygular ve taslağı hazırlar; bu kısım yapay zekâ kullanmaz. Claude yalnızca kısa özeti okuyup yorum ekler.

| Dosya | İçerik |
|---|---|
| `data/auto/ozet.md` | Bugünün taslağı, tek ekranlık özet. **Claude'un okuyacağı tek dosya.** |
| `data/auto/<gün>.json` | Taslağın tamamı (analiz maddeleriyle) |
| `data/auto/ajan.json` | Üç ajanın son işi. `yayinla`, `yorum.json` ile aynı klasördeki `arastirma.md` dosyasından üretir; `index.html` gösterir |
| `data/auto/durum.json` | O an çalışan ajan (`engine/durum.sh` yazar) |
| `data/auto/karne.json` | Tür, lig ve oran aralığına göre tutan/beklenen/dönüş (`kupon.py karne`) |
| `data/auto/oran.json` | Kupondaki seçimlerin ilk ve maç öncesi son oranı (kapanış karşılaştırması için) |
| `data/auto/sonuc.json` | Biten maçların skorları ve tuttu/yattı sonucu |
| `data/arsiv/<yıl-ay>.csv` | Bültendeki bütün futbol maçlarının skoru, hakemi, gol dakikaları ve ham istatistikleri (kodlar: `engine/kupon.py` içindeki `IST`). `istatistik.html` bunu gösterir |
| `data/arsiv/sezon-2627.csv` | Bu sezonun maçları (`engine/sezon.py`): iddaa.com geçmişi, Sportmonks (korner, ilk yarı korneri), OpenLigaDB. `adlar.json` takım adı eşleşmeleri, sonuçlardan öğrenilir |
| `data/auto/hareket.json` | Seçili liglerdeki bütün gelecek maçların ilk ve son oranı, %7 ve üstü düşenler (`engine/hareket.py`). GitHub zamanlaması günde 4-5 kez çalıştığı için asıl turu maç nöbetçisi yapar: yarım saatte bir ve maçlardan 8 dakika önce |
| `data/arsiv/kapanis-*.csv` | Başlayan her maçın bütün pazarlarında ilk ve son oran; `dk` son bakışın maçtan kaç dakika önce olduğu. Kapanışa yakın saymak için `dk` ≤ 45 süz |
| `data/auto/nba.json` | NBA eksik oyuncu listesi (`engine/nba.py`, `RSA_KEY`; ayda 125 istek, yalnızca kuponda NBA varken) |
| `data/kaynak_listesi.json` | Yusuf'un verdiği bütün siteler, durumu ve nedeni. Sayfada yalnızca `ihtiyac` alanı olanlar görünür; ötekiler ajanlar yeniden denemesin diye burada durur. `deneme` adresi olanlar her sabah yoklanır (`data/auto/deneme.json`). Yeni site önerilirse buraya eklenir |
| `data/auto/kaynaklar.json` | Kaynakların durumu (`kaynaklar.html` gösterir) |

Elle çalıştırma: `gh api -X POST repos/yusufbas34/kupon/actions/workflows/kupon.yml/dispatches -f ref=main -f 'inputs[is]=sabah'` (ya da `sonuc`).

`tema.css` ya da `tartisma.js` değişince dört sayfadaki `?v=` sayısını artır (telefon eski dosyayı saklıyor). Ortak renk ve sekmeler `tema.css`, ofis resmi `img/ofis.webp` (928x1063; oda sınırları ve yazı yerleri `index.html` içindeki `YER`), yüzler `img/yuz.webp`.
Sayfalar: `index.html` ajan ofisi (ilk sayfa; Kuponlar içinde Canlı sekmesi, alt menüde ayrı Merdiven sayfası `#merdiven`. Merdiven, cihazda "Bunu oynadım" denen kuponları localStorage'dan hesaplar. Maç kartındaki Analiz ile tartışma aynı ölçüleri kullanır: `tartisma.js` `olculer`), `kuponlar.html` kuponlar ve oylar, `istatistik.html`, `kaynaklar.html`.

## Dış görüşler (`engine/dis_gorus.py`)
Football Analytics (açık veri, CC BY 4.0) ve The Odds API (GitHub Secrets: `ODDS_API_KEY`). BSD (`BSD_KEY`, `engine/bsd.py`, 27.12.2026) sakat ve cezalıyı, tahmini ve açıklanan ilk 11'i, hakemi ve son 10 maçın korner, kart, xG ortalamasını verir; `dosya.json` içinde `bsd` alanında durur, 3 saatte bir, son 90 dakikada her turda yenilenir, yüzdeye girmez. Günde bir kez okunur, `data/auto/dis.json` içinde durur. Güveni düşürebilir, yükseltemez.
Sportmonks (`SPORTMONKS_TOKEN`) planı İngiltere Premier Lig, Bundesliga, İskoçya Premiership ve Danimarka'yı kapsar; gol, takım golü, ilk yarı ve korner oranları The Odds API'nin eksiklerini tamamlar.
İzin vermeyenler: istatistik.nesine.com (robots.txt), football-data.co.uk (Claude'u adıyla engelliyor). Kullanma.

## Ligler
Yalnızca `engine/kupon.py` içindeki `LIG` listesi: Türkiye Süper Lig ve 1. Lig; İngiltere Premier Lig ve Championship; La Liga, Serie A, Bundesliga, 2. Bundesliga, Ligue 1, Ligue 2; Portekiz, Belçika, Hollanda, İskoçya Premiership, Danimarka, İsveç, Suudi Arabistan; Brezilya Serie A, Arjantin, MLS; UEFA'nın üç kupası. Basket: NBA, WNBA, EuroLeague, EuroCup, FIBA kupaları (BCL), Türkiye, İspanya, İtalya, Fransa, Yunanistan, Almanya, ABA, Litvanya, İsrail, Avustralya NBL, Çin CBA, Japonya B.Lig. Brezilya, Arjantin, MLS, WNBA, Litvanya ve İsrail'in Nesine'deki yazılışı henüz görülmedi; uymayan ad `sabah` kaydında "listeye uymayan lig adları" diye çıkar. Uygun maç yoksa o gün kupon olmaz; başka ligden doldurulmaz.

## Üç ajan (`.claude/agents/`)
| Sıra | Ajan | Girdi → çıktı |
|---|---|---|
| 1 | `arastirmaci` | ozet.md → `arastirma.md` (kadro, motivasyon) |
| 2 | `analizci` | ozet.md + arastirma.md → `yorum.json` |
| 3 | `risk-uzmani` | hepsi + `kasa` satırı → yorum.json'a risk ve veto |

Ajanlar sırayla, birer kez çalışır; dosyaların tam yolu istemde verilir. Ajan türü listede yoksa genel ajana ilgili `.claude/agents/*.md` dosyasını okutup uygulat.

**Canlı maç ajanı** (`index.html`): yapay zekâ değil, tarayıcıda çalışan program. Yalnızca ofiste dokununca iddaa.com canlı verisini okur; önerisi kupona ve karneye yazılmaz.

**Kupon takibi ve tartışma** (`index.html`): başlamış maçların skoru iddaa.com'dan iki dakikada bir okunur. "Ajanlar tartışsın" düğmesi güncel oranı çeker, konuşmayı `why` notlarından kurallarla kurar; yapay zekâ çalışmaz, kupon değişmez. `xo` alanı dış piyasanın ortalama oranıdır (The Odds API).

**Danışman**: tartışma bitince aynı pencerede "Danışmana sor" düğmesi çıkar. Sayfa, adresi `ayar.json` içindeki `danisman` alanından alıp `worker/` aracısına yalnızca maç kodunu yollar; aracı Claude API'ye web aramasıyla bir kez sorar, cevabı saklar. Anahtar yalnızca Cloudflare'de durur, depoya ya da sayfaya yazma. Güven yalnızca düşebilir, kupon değişmez. Kupon Takibi sayfasındaki eski değerlendirme bölümü durur ama siteden artık açılmaz; `ai` koleksiyonuna ve `sample` iznine dokunma.

**Gol saati** (`SAAT`, `kalan`, 27.12.2026): canlı model golleri dakikalara eşit dağıtıyordu, arşivde ise %55'i ikinci yarıda; kalan gol eksik sayılıyor, öneri alta kayıyordu. İlk yarısı 0-0 biten maçta ajan önerinin yanına alternatif olarak 0,5 Üst yazar ve onu da kaydeder; ayrı bölüm yoktur (`altern`; arşivde 364 maçın 285'i, %78).

**Sonuçları kontrol et** (Kuponlar sekmesi, `sonucBak`): tarayıcı canlı skoru ve biten maçı iddaa.com'dan okur, seçimi `tutKural` ile "ön sonuç" olarak gösterir. Hiçbir yere yazmaz; `sonuc.json` kaydı gelince o geçerlidir. Kupa maçında uzatma ihtimali yüzünden kaydı bekler.

**Canlı öneri takibi** (`canli_isle`): canlı ajan öneri verince site onu aracıya (`POST /canli`, Durable Object) yazar: günde en çok 60, 30 gün. `oran.yml`, `sonuc` işi ve maç nöbetçisi defteri okuyup `data/auto/canli.json` dosyasına alır, biten maçı Nesine skoruyla sonuçlar. Ekibin karnesine karışmaz, para tutarı yoktur.

**Kod eşlemesi**: iddaa.com canlıya geçen maça yeni kod verir. Nesine koduyla ortak anahtar Betradar numarasıdır (`BRID` / `LSBRID` / `bri`); `data/auto/kod.json` son 5 günün eşlemesini tutar.

**Maç nöbetçisi** (`engine/takip.py`, `takip.yml`): yayındaki her maça kendi saatine göre iki kez bakar. Devre arasında (futbol +50 dk, NBA +68, diğer basket +52) ilk yarı skorunu ve korneri `devre.json`'a yazar, "İY" seçimlerini hemen sonuçlar. Bitişte (futbol +111, NBA +142, diğer basket +118) sonucu `sonuc.json`'a yazar. Maç sürüyorsa 5 dakika arayla yeniden bakar. Bekleyen maç varken uyur, yarım saatte bir yalnızca depoyu tazeler. Nesine korneri yalnızca toplam verir, o yüzden ilk yarı korneri devre arasında ("D.A.") okunur; kaçarsa iddaa.com'un `hco` alanına bakılır, o da yoksa seçim `elle` kalır. iddaa.com maç geçmişi sonucu 45 dakikadan geç yazabildiği için asıl kaynak budur. Saatler `index.html` içindeki `bakis` ile aynı olmalı.

**Kupon türleri** (Yusuf, 26.12.2026; `TUR`): günde en çok 2 tane 1,5 Üst, 2 tane korner, 2 tane maç sonucu/çifte şans kuponu (2'şer maç) ve 1 basket kuponu. Aynı maç **farklı bahisle** birden çok kupona girebilir (Yusuf, 30.12.2026), aynı bahis tekrarlanmaz; her tür kendi en güçlü maçlarını alır. Tekrar eden maçın anahtarı (`k`) harfle başlar: `u` 1,5 üst, `r` korner, `s` sonuç, `t` tek, `g` genel (`anahtarla`). Uygun maç yoksa kupon sayısı düşer. Yedek ve alternatif aynı türden olmalıdır.

**Günün Tek Maçı** (Yusuf, 28.12.2026; `TEK`, `tek_olur`, `tur: "tek"`): öteki kuponlarda kullanılmayan bahislerden `sira` ile en güçlü tek seçim. MBS 1, güven en az %70, oran 1,06–1,80; uyan maç yoksa çıkmaz. Öteki kuponları değiştirmez, güven hesabı aynıdır. `coupons` içinde yayınlanır (merdivene ve ortak karara girer), kimliği `d<gün>t1`. Yedeği herhangi bir futbol türünden olabilir, aynı şartları taşımalıdır. Karnede kupon olarak ayrı ("Günün Tek Maçı"), seçim olarak kendi türünde sayılır. Neden: Nesine payı (~%19,7) her maçta yeniden kesilir; ölçümde 1,20–1,45 oranlı 565 tek seçim %64,4 tuttu, 1,08–1,22 oranlı seçimlerden kurulan iki maçlık kuponun hesabı %46,5 (28.12.2026, iki kaynak: 612 + 352 maç).

**Kendi verimiz** (Yusuf, 27.12.2026; `verimiz`, `siralama`): her seçim için iki takımın son 20'şer maçında o seçimin tutma oranı hesaplanır (piyasa yüzdesi 20 maç sayılıp karıştırılır; en az 5'er maç gerekir). **Yalnızca kornerde kullanılır** (`vt_say`): adaylar güven ile bu oranın ortalamasına göre sıralanır; oran güveni düşürebilir, yükseltemez; özette "bizim veri" diye yazar. Gol ve maç sonucunda 27.12.2026'da çıkarıldı: 14 lig, 2.678 seçimde piyasadan 4+ puan yüksek olduğu seçimler %76,1 yerine %71,0 tuttu. Yeniden açmadan önce aynı ölçümü tekrarla. Düzeltilen yanlışlar `hata.DUZELTME` içinde, İstatistik sayfasında görünür. Oyuncu ve basket seçimlerinde yoktur.

**Genel Kupon** (Yusuf, 26.12.2026, yenilendi 29.12.2026: "8-15 arası olsun, detaylı performans incele, taraftan kaçın"; `genel_kur`): her gün 1 tane **sürpriz** kupon: 3 ayrı maç, 3 farklı pazar grubu (gol, karşılıklı gol, ilk yarı golü, korner, ilk yarı korneri), seçim başına oran 1,55–3,20, toplam oran 8–15, güven sınırı yok. Adaylar `G_GUC`: 2,5/3,5 Üst, KG Var, İY 1,5 Üst, Korner 9,5/10,5 Üst, İY Korner 4,5 Üst. Taraf seçimi ve oyuncu seçimi (verisi yok) kaldırıldı. Sıra: `g_perf`, yani piyasa ile kendi gol/korner beklentimizin ortası o seçeneğin olağan yüzdesinin ne kadar üstünde; toplamı en yüksek üçlü alınır, en zayıf seçim iki kez sayılır. Böylece 3,5 Üst golü bol beklenen maçtan, Korner 10,5 Üst kornerli maçtan gelir. Ölçüm (29.12.2026, arşivde her maç yalnızca öncesindeki maçlarla tahmin edildi; gol 495, korner 325 maç), en zayıf → en güçlü çeyreğin tutması: 2,5 Üst %53→62, 3,5 Üst %33→41, KG Var %48→62, İY 1,5 Üst %28→41, Korner 9,5 Üst %49→58, Korner 10,5 Üst %38→53, İY Korner 4,5 Üst %48→54. Tek tek farklar küçük örnekte (z 0,8–2,2); piyasayı yendiğini göstermez, yalnızca maçı ayırır. Aynı maç başka kuponda da olabilir, bu yüzden genel kuponun yorum.json anahtarları `g` ile başlar (`g3407307`): mac, puan, risk, tartisma, cikar, yedek. `alt` adını özetteki gibi aynen yaz. Puan, tutma ihtimalinin yüksekliğine değil "bu orana değer mi, performans destekliyor mu" sorusuna verilir. Merdiven önerisine girmez. `extra` alanında, basketle birlikte yayınlanır.

**Karne** 25.12.2026'dan sayılır (`KARNE_BAS`): ajanların işe başladığı gün. Eski kuponlar `data/` içinde durur, karneye girmez.

**Korner hesabı**: MST 48 maç, 49 ilk yarı, 822/823 takım korneri. Beklenti lig ortalaması artı iki takımın son 20 maçtaki sapmasının %70'i (1.358 maçta sınandı: son 5 maç hesabı düz lig ortalamasından bile kötü). İki takımın 5 kornerli maçı yoksa yalnızca piyasaya bakılır ve uyarı yazılır. Aynı ölçümde piyasa oranı, geçmiş gol ve xG'den daha isabetliydi; bu yüzden geçmiş güveni yalnızca düşürür. Nesine'de ilk yarı takım korneri pazarı yok. Yusuf'un kararı (26.12.2026): kornerde güven önce gelir; Nesine'de olmayan ama %75 ve üstü olan seçim dış oranla yazılır, Nesine'de var diye %70–71'lik seçime inilmez.

**Korner ortalamaları** (`engine/korner.py` → `data/auto/korner.json`, 27.12.2026): `sabah` her çalıştığında BSD'den bizim liglerin yeni biten maçlarını işler; UTC gününde en çok 700, tek çalışmada 350 istek (BSD'nin ücretsiz hakkı 7.500, dolunca o gün kadro bilgisi de gelmez: elle toplu çekme yapma). Lisans gereği maç kaydı saklanmaz, yalnızca takım ve lig ortalaması. İki takım için BSD'de arşivden çok maç varsa beklenti buradan. Ölçüm (10 lig, 1.154 maç): kayan ortalama ile son 20 maç aynı hata (11,39), lig ortalaması 11,54; 7,5 Üst beklenen %72,8 tutan %73,3; 9,5 Üst 50,5/50,6; 12,5 Alt 78,7/77,4; 13,5 Alt 85,2/83,0. UEFA kupa maçları işlenmez.

**Ofis resmi** (`img/ofis.webp`, 1212x1298, 9 oda; resmin içindeki örnek yazıları canlı kartlar tam örter): oda köşeleri, tabela ve yazı yerleri `index.html` içindeki `YER` tablosunda; yüzler `img/yuz.webp` (9 kare, `ODA` sırasıyla). Resim değişirse `?v=` sayısını artır.

**Akış** (Yusuf, 27.12.2026): Veri toplayıcı maçları ve varsa taslak kuponları Analizci'ye verir, kararı Analizci verir, gün içinde kendiliğinden yeni kupon üretilmez. `taslak_sabit`: yayından sonra ya da saat 06.00'dan sonra `sabah` yalnızca verileri yeniler. Sitede taslak kupon gösterilmez.

**Maç sonucu hesabı** (Yusuf, 27.12.2026: "çifte şanslar yatıyor, 1,5 üst oynayabilirdik"). Dört düzeltme, openfootball'dan 45.857 maçta ölçüldü (Temmuz 2025 sonrası 2.268 maç ayrı tutuldu):
   - `guc.py`: takım gücü puanı, golü rakibin gücüne göre değerlendirir; yalnızca MS ve ÇŞ. Maç listesi BSD'den günde bir kez, `data/auto/guc.json` içinde yalnızca puanlar.
   - `BERABERE`: Poisson beraberliği eksik sayıyordu (%24,3 / olan %26,1), ÇŞ 1-2 bu yüzden 2 puan yüksek görünüyordu.
   - `ust_guclu`: aynı maçta 1,5 Üst en az o kadar güvenliyse ÇŞ 1-2 aday olmaz (12.166 maçta %76,2 yerine %79,6).
   - `sira`: güven x oran yerine güven. Nesine'de çarpım her güven düzeyinde 0,83; sıralamaya bilgi katmıyordu.

**Maç önü kontrolü** (`engine/onu.py` → `data/auto/onu.json`, Yusuf 28.12.2026): yayındaki seçime maçtan 50 dakika önce, kadro çıkmadıysa 20 dakika önce bir daha bakılır (`takip.py`; ayrıca `dosya.py` her turda). Dikkat: tahmini 11'den 4+ oyuncu yok (1-3 olağan), kupondan sonra eksik listesine giren var ya da oran, ihtimali 3+ puan düşürecek kadar yükseldi. Yalnızca uyarır; kupon ve yüzde değişmez, yeni kupon üretilmez.

**Geçmiş oranlar** (`engine/gecmis_oran.py` → `data/auto/gecmis_oran.json`, `gecmis_oran.yml`; BSD hakkı önce kuponun: günün kuponu yayınlanınca başlar, yedek 09.47 ve 13.17): BSD'den bu ve geçen sezonun biten maçlarının maç öncesi oranı, sonuçla karşılaştırılır; günde en çok 3.000 istek. Lisans gereği oran saklanmaz, yalnızca 5 puanlık kovaların sayısı. `once`: son güncelleme maçtan önce; `sonra`: maç başladıktan sonra, canlı oran karışmış olabilir, güven ayarında kullanma. Güven yüzdesine henüz bağlı değil: ölçüm birikince kendi verisiyle sınanıp bağlanır.

**Eksik kalan veriler** (`kaynaklar.html`, Yusuf 27.12.2026: "sürekli sormayayım"): açıklamalar `data/eksik_veri.json`, güncel sayılar `eksik_olc` → `data/auto/eksik.json`. Yeni bir eksik bulunca ya da biri çözülünce bu dosyayı güncelle.

**Taslak karnesi** (Yusuf, 27.12.2026: "tekrarlı iş olmasın, taslak tutarsa daha fazla dikkate alalım"): `yayinla` ajanlardan önceki taslağı `data/auto/taslak.json` içine saklar; kuponlar yayına girdikten sonra `sabah` yeniden çalışsa da taslak değişmez, yalnızca veriler yenilenir. `karne.json` → `taslak`: ajanların taslaktan çıkardığı, koyduğu ve ortak kalan seçimlerin tutması (Genel Kupon hariç). Çıkarılan 20 seçim sonuçlanınca bunlar beklenen kadar tutuyorsa özet "TASLAK ÖNDE" yazar ve analizci taslağı yalnızca somut nedenle değiştirir. Bu karşılaştırma sitede gösterilmez (Yusuf: "yayınlama, kendi içinde karşılaştır").

**Editör yorumları** (`engine/editor.py`, Yusuf 27.12.2026: "yayınlama, kendi içinde karşılaştır"): iddaa.com'un herkese açık editör yorumlarını analizci, Danışman da kendi sorusunda okur. Metin, editör adı ve isabet sayısı siteye, depoya, commit'e ya da artifact'a yazılmaz; araç depo içine yazmayı, `yayinla` da içinde "editör" geçen yorumu reddeder. Editörlerin isabeti her çalışmada kendi skor arşivimizle yeniden ölçülür. Nesine'nin yorum sunucusu giriş istiyor, Oley otomatik okumayı reddediyor (403): deneme.

**Hata analisti** (`engine/hata.py` → `data/auto/hata.json`, 27.12.2026, yapay zekâsız; `karne` her çalıştığında yenilenir): yatan seçimin nedenini maç istatistiğinden yazar (şanssızlık / yanlış okuma / ortada / veri yetersiz). Maçtan önce bilinen hata işaretlerini tutanlarla birlikte sayar; en az 20 seçimde beklenenin 2 standart sapma altına inen işaret kural olur, o işareti taşıyan seçim 30 gün kupona alınmaz. 8 seçim ve 1 sapmada "şüpheli": geriye düşer, ajanlar uyarılır. **Ek kontrol** (Yusuf: "tür durmasın, puan düşürme olmasın, hatayı düzeltsin"): bir seçim çeşidinin son 10 seçiminde 2 "yanlış okuma" olunca `hata.DERS` içindeki kontrol devreye girer (ör. 1,5 Üst: beklenen gol iki kaynakta da en az 2,9). Geçmeyen aday geriye düşer, güven yüzdesi ve çalışan puanı değişmez, tür durmaz. Yanlış okuma 2'nin altına inince kendiliğinden kalkar. Yusuf'la 6 Ocak 2027'de değerlendirilecek. **Kapanış oranı**: `hareket.json` `kapanis` alanı yarım saatte bir yazılır; maçtan en çok 3 saat önce görülen son oran kapanış sayılır. 1,5 Üst'te az gol atan takım, ÇŞ 1-2'de sık berabere kalan takım ve denk güçler 14 ligde ölçüldü, beklenen kadar tutuyor: ders sayılmaz.

**xG ve hakem testi** (27.12.2026, BSD verisi, yalnızca bilgi): 14 ligde 1.261 maçta xG, geçmiş golden daha isabetli (2,5 Üst'te fark belirgin; 1,5 Üst'te aynı yönde ama kesinleşmedi; ÇŞ 1-2'de fark yok). Piyasa oranına eklenince hiçbir pazarda isabeti artırmıyor. Hakemin gol (2.441 maç) ve korner (908 maç) sayısına etkisi bulunamadı; sarı kartta var: en çok kart gösteren üçte birlik hakem grubunda 4,5 Üst %47, en az gösterende %30 (kart oranı olmadığından piyasaya karşı sınanmadı). Bu yüzden xG ve hakem güven yüzdesine girmez.

**Çalışan puanı** (`puanla`): her kuponda 10 üzerinden puan. Araştırmacı, analizci, risk uzmanı ve koordinatör `yorum.json` içindeki `puan` alanıyla verir; yazmazlarsa analizci ve risk için hesapla bulunan puan kullanılır. Veri toplayıcı (dış oranla kıyas) ve Veri girişi uzmanı (karne; koddaki anahtarı `skor`) her zaman hesaplıdır. Danışman, sitede dokununca `/kupon/<ilk maç kodu>` üzerinden puanlar ve ortalamaya girer. Ortak karar yazılmadıysa en yüksek ortalama "günün önerisi" olur.

**Ortak karar** (Yusuf, 27.12.2026; `danis`, `ortak`): ekip her gün tek kuponda birleşir, sitede "Öneri" odur (`data/ortak.json`). Kuponlar yayına girdikten sonra:
1. `python3 engine/kupon.py danis`: yayındaki bütün kuponları Danışman'a puanlatır (Yusuf, 28.12.2026: "her kuponda danışmandan da puan alacaktık"; günde 16 hak, kendi anahtarının kredisini harcar), en yüksek puanlı 3 oynanabilir kuponu aday gösterir, adayları ve Danışman'ın bulduklarını yazar. Genel Kupon aday olmaz; Nesine'de oranı olmayan kupon aday olur (Yusuf, 27.12.2026: güven yüksekse dış oran yeter). Kuponlar siteye çıkmadan (push sonrası 1–2 dk) çalışmaz.
2. Bu çıktıyı üç ajana aynen ver ve aynı anda son oylarını iste: `<kod> | + ya da 0 (çekinceyle) | en çok 2 cümle`. Dosya okumasınlar, yeni arama yapmasınlar. Fikir değiştirebilirler; ikna olmayan uyum olsun diye oy vermesin, çekincesini `0` ile yazsın. Üçü de oy verir, çekimserlik yok (29.12.2026: Araştırmacı "seçim yapmam" diye oy vermemişti; görev tanımı düzeltildi). Oy hakkı 5 kişidedir: koordinatör, araştırmacı, analizci, risk, Danışman; öteki üç çalışan koddur, oy vermez.
3. Kendi oyunu ekleyip `{"sef":["<kod>","0","neden"],"arastirmaci":[…],"analizci":[…],"risk":[…]}` dosyasını yaz, `python3 engine/kupon.py ortak <dosya>` çalıştır, `data/ortak.json` ile `data/auto/danisman.json` dosyalarını gönder. En çok oy alan kazanır, eşitlikte puan ortalaması. Karşı oy sitede görünür; Danışman "pas" derse oyu sayılmaz.

**Danışman + Risk seçimi** (Yusuf, 30.12.2026: "danışman ve risk analizi bir olup bir kupon seçsin"; `ikili`): `ortak` komutu kendiliğinden hesaplar, `data/ortak.json` içinde `ikili`. İkisinin de puanladığı kuponlardan puan ortalaması en yüksek olan; ek yapay zekâ harcaması yok. Ekibin ortak kararının yerine geçmez, yanında rozetle durur. Danışman pas dediyse bu açıkça yazılır. Sabah özetinde ayrı satır olarak söyle. Karnesi `karne.json` içinde `ikili`.

**Ajan karnesi** (`ajan_karne`, `karne.json` içinde `ajan` ve `oneri`; sitede İstatistik > Ajanlar): aynı günün tutan ve yatan kuponları eşlenir, ajan tutana daha yüksek puan verdiyse haklı sayılır. %50 yazı turadır; 20 kupondan önce sonuç çıkarma. Danışman puanlarını `sonuc` işi `data/auto/danisman.json` dosyasına alır.

**Merdiven**: `kasa` komutu basamağı ve bugünkü kuponlarla ulaşma ihtimallerini yazar (tutar yok). Üç ajana da ver. Sitedeki merdiven hesabında başlangıç parası yalnızca ziyaretçinin tarayıcısında durur.

**Dış oran** (`xo`): kaynağı The Odds API, anahtarı (`ODDS_API_KEY`) GitHub Secrets'ta durur; anahtar yokken alan boş kalır. Şirketlerin yazmadığı çizgi (`xf`, sitede ~) maç sonucu ve toplam gol oranlarından çözülen gol beklentisiyle hesaplanır (`gol_coz`), payı olmayan adil orandır. Yayındaki kuponun dış oranları `data/auto/<gün>.json` içindeki `disOran` alanındadır. Nesine'nin oran vermediği ama Avrupa'nın verdiği seçim `dn: true` ile adaya girer, Nesine'de olan seçenek varken öne geçmez; kuponda "Nesine'de yok" yazar.

**BSD oranları** (`dis_gorus.bsd_piyasa`, 30.12.2026): The Odds API gol için tek ana çizgi verir; maç sonucu, 1,5 / 2,5 / 3,5 gol ve KG'de eksik kalanlar bütün liglerimizde BSD ortalamasından gelir (iki kaynakta da olan değer: The Odds API, sonra Sportmonks, sonra BSD). Güven formülü değişmedi, aday havuzu genişledi. Ajan özetinde korner artık takımın maçlarındaki toplamdır.

**Boş kalan dış oranlar** (Yusuf, 29.12.2026; `engine/bosluk.py`, `data/auto/bosluk.json`): günlük ve haftalık kuponda dış oranı bulunmayan her seçim önce BSD'den (gol, KG, maç sonucu, çifte şans), sonra The Odds API'nin maç başı pazarlarından (korner, ilk yarı, takım golü, handikap) tamamlanır. Korner maça 2 gün kala sorulur (öncesinde şirketler tek çizgi yazıyor). Boş yanıt haktan düşmez; önce günlük kuponlar, artan hak haftalığa. Yalnızca `xo` ve `disOran` dolar, güven hesabı ve seçim değişmez. Oyuncu seçimleri ve ilk yarı korneri kapsam dışıdır.

**Maç dosyası** (`engine/dosya.py` → `data/auto/dosya.json`, `oran.yml` yarım saatte bir): kupondaki maçların son 20 maçı, aralarındaki maçlar, puan durumu, açıklanan ilk 11 ve gün içi Nesine oranları. Tartışmayı `tartisma.js` bu dosyadan kurar: seçimi geçmiş maçlarda tek tek dener, eksik veriyi açıkça söyler. Ziyaretçinin tarayıcısı iddaa.com'a ulaşamazsa oran bu dosyadan, saatiyle gelir. iddaa.com yanıtındaki `wodd` alanı Nesine oranıyla aynıdır. Kupona ve yayındaki yüzdeye dokunmaz.

## Claude'un günlük işi
1. `git pull`, `data/auto/ozet.md` oku. Tarih bugün değilse yukarıdaki komutla `sabah` çalıştır. Özetin başında "BUGÜNÜN KUPONLARI YAYINDA" yazıyorsa ajanları çalıştırma (`data/ortak.json` içinde bugün yoksa yalnızca ortak karar turunu yap), yalnızca sonuçları işle (3–7; yeni basamak ekleme). Kupon ve basket yoksa ajanları çalıştırma: sonuçları işle (3–7), "bugün pas" de.
2. `ladder/current` dosyasıyla `python3 engine/kupon.py kasa <ladder dosyası>` çalıştır, sonra üç ajanı sırayla çalıştır. Analizciden önce `python3 engine/editor.py <scratchpad>/editor.md` çalıştır ve dosyanın yolunu yalnızca analizciye ver; hata verirse dosyasız devam et. Her ajandan hemen önce `sh engine/durum.sh arastirmaci` (sonra `analizci`, `risk`), 3. adımdan önce `sh engine/durum.sh sef`, 7. adımın commit'inden önce `sh engine/durum.sh bitti` çalıştır: ofis sayfası kimin çalıştığını buradan gösterir; hata verirse işe devam et. `yorum.json` biçimi (hepsi isteğe bağlı):
   `{"not":"…","cikar":["<kod>"],"risk":{"<kod>":"…"},"mac":{"<kod>":{"why":["Kadro: …"],"alt":"3,5 Alt","yedek":<yedek maç kodu>,"neden":"…"}}}`
   - `puan`: yukarıdaki çalışan puanı. Risk uzmanından sonra her kupona sen de `"sef":[puan,"neden"]` ekle; risk ve analizci puanlarını değiştirme. "PUAN EKSİK" yazarsa ilgili ajana tamamlat.
   - `tartisma`: ajanların maç yorumu, "Ajanlar tartışsın" bunu gösterir (biçimi `analizci.md` içinde). Risk satırından sonra her maça sen `{"k":"sef","t":"…"}` satırı ekle: tarafları dinleyip maçı en çok 3 cümlede bağla, neye bakılacağını söyle. "TARTIŞMA EKSİK" yazarsa analizciye tamamlat.
   - `alt`, o maçın özetteki alternatiflerinden biri; `yedek`, özetin Yedek bölümündeki bir maç olmalı. `cikar`, o maçın bulunduğu kuponu tümden kaldırır.
   - Goller iddaa.com takım geçmişinden, korner ve kart kendi arşivimizden gelir.
   - "Geçmiş görüşü" (25.12.2026'da ölçüldü): golde son 20 maç kullanılır, toplam gol %60 lig ortalamasına çekilir, takımlar arası farka dokunulmaz. openfootball verisiyle ayar Temmuz 2025 öncesi 10.250 maçta yapıldı, sonraki 4.194 maçta sınandı: eski "son 5 maç" hesabına göre log kaybı MS 1,042→1,024, KG 0,700→0,686, 2,5 üst 0,704→0,685 (hepsinde fark, hata payından büyük). Eski hesap gol sayısı ve KG'de düz lig ortalamasından da kötüydü. Dixon-Coles düşük skor düzeltmesi aynı ölçümde fark etmedi, eklenmedi.
   - `karne.json` içindeki `pay`: bültendeki her maçın sabah oranı `data/arsiv/oran-<ay>.csv` dosyasında birikir ve üç pay ayıklama yöntemi (oransal, üs, shin) gerçek sonuçlarla ölçülür. Kullanımdaki yöntem oransal. En az 1.000 maçta biri hata payından büyük farkla daha iyi çıkmadan değiştirme: diğer ikisi favorinin yüzdesini 3–9 puan yükseltir.
   - Canlı ajanın maç öncesi gol beklentisi (`bek`): model yoksa Nesine'nin MS ve 2,5 oranından çözülür (`piyasa_beklenti`), o da yoksa geçmişten. Bu yeni bir görüş değil, oranın başka dille yazılmışıdır; kupon yüzdesine girmez.
   - `karne.json` içindeki `yaris`: aynı seçimlerde piyasa ile modelin log kaybı. Fark `pay`dan büyük olana kadar ağırlık değiştirme. Birleşik satırı yoksa "istatistik yetersiz".
   - Risk notunu motor yazar (çeyrek Kelly, tavan %1); ajan yalnızca gerekçe ekler, tavanı düşürür ya da kuponu çıkarır.
3. `ladder/current` belgesini `db_get` + `as_file:true` ile dosyaya al (içeriğini okuma).
4. `python3 engine/kupon.py yayinla <ladder dosyası> yorum.json <geçici klasör>`. "ANALİZ EKSİK" yazarsa analizciye yalnızca o maçları tamamlat, komutu yeniden çalıştır; yorumu kendin uydurma.
5. `<geçici klasör>/ladder.json` dosyasını `db_write_files` ile `update`, `ifVersion` = çıktıda yazan sürüm. Çakışırsa 3. adımdan yeniden başla.
6. `<geçici klasör>/snap.txt` satırını Kupon Takibi sayfasındaki SNAP satırının yerine koy.
7. `data/` değişikliklerini commit edip push et.
8. Kuponlar siteye çıkınca "Ortak karar" turunu yap, `data/ortak.json` ile `data/auto/danisman.json` dosyalarını da push et.

**Elle ekleme** (Yusuf, 28.12.2026: "Porto'yu da ekleyebilirsin, bu tarz hamleler yapabil"): Yusuf konuşurken güçlü bir tek maç ya da basket seçimi çıkarsa `python3 engine/kupon.py ekle <ladder dosyası> <istek.json> <geçici klasör>` ile yayındaki güne eklenir, sonra 5–7. adımlar yapılır, kupon siteye çıkınca `danis` çalıştırılıp `data/auto/danisman.json` gönderilir. Kupon `extra` içine girer, merdivene ve öteki kuponlara dokunmaz; `elle: true` taşır. Güven hesap ne diyorsa o yazılır, %70 altındaysa notta söylenir. İstekte dört ajanın puanı da zorunludur (Yusuf, 28.12.2026: "bundan sonra hepsi puan versin"): eklemeden önce araştırmacı, analizci ve risk uzmanı yalnızca eklenecek maç için çalıştırılır, koordinatör kendi puanını yazar; hiçbir ajan adına puan uydurulmaz. Haber gerekçesi `why` içine "Yorum: " diye yazılır. Otomatik çalışmalar bu komutu kullanmaz, gün içinde kendiliğinden kupon üretilmez.

**Kayıt boyutu** (28.12.2026): `ladder/current` en çok 256 KB olabilir. `yayinla` 215 KB üstünde en eski biten günlerin uzun analizini oradan çıkarır (`sigdir`); tam hâli `data/<gün>.json` içinde kalır (`tamamla`).

**Haftalık kuponlar** (Yusuf, 29.12.2026; `haftalik.html`, `engine/haftalik.py`, `data/auto/haftalik.json`): pazarı pazartesiye bağlayan gece "Kupon motoru" haftanın bütün maçlarından üç sürpriz kupon kurar: Korner 8,5 Üst (takım maçı ortalaması 10 üstü), 1,5 Üst ve İY 0,5 Üst (tutma %85, 10 maç çıkmazsa %80 üstü). Rakip hesaba girer, kupon başına en çok 20 maç. Seçim sonra değişmez; iç değer yalnızca Nesine, dış değer yalnızca dış bahis oranlarının (1,5 Üst BSD, korner ve ilk yarı Sportmonks, orada olmayanlar The Odds API) çarpımıdır, oranı olmayan ya da 1,00 olan maç 1 sayılır; oran Nesine açtıkça, sonuç BSD'den dolar. Karneye ve günün kuponlarına karışmaz, ajan işi değildir. Ölçüm dosyanın başında; 66 haftada 20 maçlık 1,5 Üst 54 haftanın 2'sinde, en güçlü 8 maç 17'sinde tuttu.

**Giriş şifresi ve merdiven eşlemesi** (Yusuf, 29.12.2026; `giris.js`, `worker/`): şifre Cloudflare'de `SIFRE` gizli değişkenidir; sorma, yazma, depoya koyma. Kurulu değilse site açıktır. "Oynadım" işaretleri girişten sonra araçtaki defterde birleşir, gün başına son değişiklik geçerlidir; para gönderilmez.

**Haftalık değerlendirme** (Yusuf, 29.12.2026: "her pazartesi bir önceki hafta özetini yapalım"; `hatalar.html`, üst menüde Hatalar): `hata.haftalar` her sonuçta `data/auto/hafta.json` dosyasını yeniler: baştan beri ve pazartesi–pazar haftaları; kupon, seçim, tür, yatma nedeni, düzeltme. Sürpriz kupon ayrı satırdır, toplama girmez. Pazartesi sabahı özetin sonunda "PAZARTESİ" bölümü çıkar; koordinatör o gün şunu yapar: `data/degerlendirme.json` → `yorum` içine oradaki anahtarla 2–4 cümle yazar (ne iyi gitti, ne yattı ve neden, ne düzeltildi; sayı uydurma, tutar yazma), `python3 engine/kupon.py karne` çalıştırır, dosyaları 5. adımdaki gibi gönderir ve sonuç mesajına "Geçen hafta" diye iki üç satır ekler. **Düzeltme defteri** aynı dosyada `duzeltme`: seçim ya da hesap kuralında bir hata düzeltilince o gün `gun`, `sorun`, `yapilan` ile sade Türkçe satır eklenir; görünüm değişikliği yazılmaz.

**İtiraz yok etiketi** (Yusuf, 28.12.2026: "herkesin pas geç demediği bir kupon olsun"; `index.html` `itirazsiz`): bütün çalışanlar ve Danışman puanlamış, hiçbiri 5'in altında vermemiş, Danışman "pas" dememiş ve güven en az %70 ise en yüksek ortalamalı tek kupon etiketlenir. Uyan yoksa etiket çıkmaz. Ajanlara bu etiketten söz edilmez, puan yükseltmeleri istenmez; oranın riski karşılamadığı etiketin yanında yazılır.

**NBA akşam kontrolü** (Yusuf, 28.12.2026; `nba.gece`): gece NBA maçı varsa akşam 20.00'den sonra eksik listesi yenilenir, sitede "Bu gece NBA'de kimler yok?" kutusunda ve kupondaki NBA maçının altında görünür. Kupon üretmez, yüzdeyi değiştirmez; kupondan sonra listeye yeni oyuncu girerse maç önü kontrolü "dikkat" yazar.

"Kupon kontrol": `sonuc.json` son günü oku, 3–7. adımları `yorum.json` olmadan çalıştır. `elle` yazan seçimi elle sonuçlandır.

## Değişmez kurallar
- Bahis oynanmaz, siteye giriş yapılmaz, para tutarı yazılmaz. `played` alanı ve oylar değiştirilmez.
- 403/429 veren sitenin etrafından dolanılmaz.
- 2 maçlık kupona MBS 3 maç konmaz. Seçim güveni hedefi %75, zorlanınca en az %70 (Yusuf, 26.12.2026); kupon oranı 1,10–1,80. Yeterli maç yoksa kupon sayısı düşer, kural esnemez.

Test: `python3 engine/test_kupon.py`
