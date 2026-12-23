# Kupon sistemi

GitHub Actions veriyi toplar, kuralları uygular ve taslağı hazırlar; bu kısım yapay zekâ kullanmaz. Claude yalnızca kısa özeti okuyup yorum ekler.

| Dosya | İçerik |
|---|---|
| `data/auto/ozet.md` | Bugünün taslağı, tek ekranlık özet. **Claude'un okuyacağı tek dosya.** |
| `data/auto/<gün>.json` | Taslağın tamamı (analiz maddeleriyle) |
| `data/auto/sonuc.json` | Biten maçların skorları ve tuttu/yattı sonucu |
| `data/arsiv/<yıl-ay>.csv` | Bültendeki bütün futbol maçlarının skoru, hakemi, gol dakikaları ve ham istatistikleri (kodlar: `engine/kupon.py` içindeki `IST`). `istatistik.html` bunu gösterir |
| `data/auto/kaynaklar.json` | Kaynakların durumu (`kaynaklar.html` gösterir) |

Elle çalıştırma: `gh api -X POST repos/yusufbas34/kupon/actions/workflows/kupon.yml/dispatches -f ref=main -f 'inputs[is]=sabah'` (ya da `sonuc`).

## Claude'un günlük işi
1. `git pull`, `data/auto/ozet.md` oku. Tarih bugün değilse yukarıdaki komutla `sabah` çalıştır.
2. Yorumla. Özetteki `birleşik` satırı iki takımın son 5 genel + iç/dış saha ortalamalarını birleştirir (gol, korner, sarı kart).
   - Seçim bu tabloyla çelişiyorsa `alt` ya da `yedek` ile değiştir; destekliyorsa bunu `why` satırında sayılarla yaz.
   - Beklenen değer çizgiye yakınsa (ör. 9 korner beklentisinde 8,5 üst ≈ %54) güvenli sayma. En az %70 kuralı burada da geçerli.
   - Goller iddaa.com takım geçmişinden, korner ve kart kendi arşivimizden gelir. Birleşik satırı yoksa yeterli maç yok demektir; uydurma, "istatistik yetersiz" yaz.
   - Korner seçimi ancak Nesine'de pazar açıksa ve adı doğrulandıysa konur ("Tanınmayan yüksek çizgili pazarlar" bölümü ipucu verir).
   Şüpheli maçlarda kadro ve form kontrol et. Kararı `yorum.json` olarak yaz (hepsi isteğe bağlı):
   `{"not":"…","mac":{"<kod>":{"why":["Kadro: …"],"alt":"3,5 Alt","yedek":<yedek maç kodu>,"neden":"…"}}}`
   `alt`, o maçın özetteki alternatiflerinden biri; `yedek`, özetin Yedek bölümündeki bir maç olmalı.
3. `ladder/current` belgesini `db_get` + `as_file:true` ile dosyaya al (içeriğini okuma).
4. `python3 engine/kupon.py yayinla <ladder dosyası> yorum.json <geçici klasör>`
5. `<geçici klasör>/ladder.json` dosyasını `db_write_files` ile `update`, `ifVersion` = çıktıda yazan sürüm. Çakışırsa 3. adımdan yeniden başla.
6. `<geçici klasör>/snap.txt` satırını Kupon Takibi sayfasındaki SNAP satırının yerine koy.
7. `data/` değişikliklerini commit edip push et.

"Kupon kontrol": `sonuc.json` son günü oku, 3–7. adımları `yorum.json` olmadan çalıştır. `elle` yazan seçimi elle sonuçlandır.

## Değişmez kurallar
- Bahis oynanmaz, siteye giriş yapılmaz, para tutarı yazılmaz. `played` alanı ve oylar değiştirilmez.
- 403/429 veren sitenin etrafından dolanılmaz.
- 2 maçlık kupona MBS 3 maç konmaz. Seçim güveni en az %70. Yeterli maç yoksa kupon sayısı düşer, kural esnemez.

Test: `python3 engine/test_kupon.py`
