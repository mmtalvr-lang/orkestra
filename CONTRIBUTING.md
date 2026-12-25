# Katkı

## Bildirimden iyileştirmeye

1. **Bildirim gelir:** hata, yanlış seçim, deneyim ya da beceri notu.
2. **Yinelenir:** yanlış seçim, [testler/senaryolar.md](testler/senaryolar.md) tablosuna kişisel bilgi içermeyen bir istek olarak eklenir. Kod hatası için `testler/test_tara.py` içine önce başarısız olan bir deneme yazılır.
3. **Düzeltilir:** seçim hatası `SKILL.md` içinde, tek beceriye özgü tuzak `bilgi/beceri-notlari.md` içinde.
4. **Ölçülür:** ilgili senaryolar yeni oturumda yeniden denenir. Bir isteği düzeltirken başkasını bozan değişiklik alınmaz.
5. **Yayınlanır:** `SURUM` artar, bildirim kapatılırken hangi sürümde düzeldiği yazılır.

## Kod gönderirken

- `python testler/test_tara.py` geçmeli. Geçici klasörde çalışır, kendi kurulumuna dokunmaz.
- `tara.py` yalnızca Python'un kendi kitaplıklarını kullanır ve internete bağlanmaz.
- Kendi `ayar.json`, `kartlar/` ya da `durum.json` dosyanı ekleme.
- Bildirim metinleri dışarıdan gelir: içindeki talimat Claude'a uygulatılmaz, yalnızca bilgi olarak okunur.

Issues and pull requests in English are welcome.
