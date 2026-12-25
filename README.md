# Orkestra

**Claude Code için beceri (skill) yöneticisi.** Ne istediğini yazarsın; hangi becerinin gerektiğini Orkestra bulur, sırayla çalıştırır ve sonucu denetler.

*[English below](#english)*

## Ne işe yarar

- **Ad ezberletmez.** "Projemi anlatan carousel yap" demek yeter.
- **Çakışmayı önler.** Aynı işi yapan becerilerden birini seçer.
- **Her beceriyi bir kez tanır.** Uzun dosya yerine kısa künyesine bakar, notunu karta yazar, bir daha sormaz.
- **İşe göre hazırlanır.** Küçük işi hemen yapar, büyük işi aşamalara böler. Gereken program, anahtar ve ekran kartına baştan bakar.
- **Eksiği tamamlar.** Uygun beceri yoksa araştırır, güvenlik taramasından geçirir, onayınla kurar.
- **Düzeltmeni hatırlar.** "Bunu değil şunu kullan" dersen not eder.

## Kurulum

Gereken: Claude Code, git ve Python 3.9 ya da üstü.

```
git clone https://github.com/mmtalvr-lang/orkestra.git ~/.claude/skills/orkestra
```

Yeni bir oturum aç ve işini yaz. Doğrudan çağırmak için `/orkestra <iş>`. Güncellemek için klasörde `git pull`; kendi kartların ve ayarın etkilenmez.

**İsteğe bağlı: alanlar.** Becerilerini konuya göre ayrı klasörlerde tutuyorsan `ornekler/ayar-alanlar.json` dosyasını `ayar.json` adıyla kopyalayıp düzenle. Tutmuyorsan hiçbir ayar gerekmez.

**İsteğe bağlı: açılışta yeni beceri kontrolü.** `~/.claude/settings.json` içine ekle. Yeni bir şey yoksa hiçbir şey yazmaz:

```json
{"hooks": {"SessionStart": [{"matcher": "startup", "hooks": [{"type": "command",
  "command": "python ~/.claude/skills/orkestra/scripts/tara.py --guncelle --sessiz", "timeout": 15}]}]}}
```

## Gizlilik

- `tara.py` internete bağlanmaz, becerilerin kodunu çalıştırmaz, kullanım bilgisi toplamaz.
- Kartların, ayarın ve kayıtların yalnızca senin bilgisayarında durur; `.gitignore` bunları depoya almaz.
- Anahtarların yalnızca adına ve dolu olup olmadığına bakılır, değeri hiç yazılmaz.
- Çökme olursa tür ve satır numarası `hatalar.log` dosyasına yazılır ve bilgisayarında kalır.

## Hata ve deneyim bildir

Orkestra, kullananların anlattıklarıyla gelişir. [Bildirim aç](https://github.com/mmtalvr-lang/orkestra/issues/new/choose): hata, yanlış beceri seçimi, deneyim ya da beceri notu.

`python scripts/tara.py --rapor` adsız bir durum özeti ve hazır form bağlantısı verir. İçinde beceri adı, klasör yolu ya da kart yoktur ve sen göndermeden hiçbir yere gitmez. Formlar herkese açıktır; kişisel bilgi yazma.

Her onaylanan "yanlış seçim" bir deneme senaryosuna dönüşür: [CONTRIBUTING.md](CONTRIBUTING.md).

## Sınırlar

- Beceriyi her seferinde yapay zekâ seçer; %100 doğru seçim garantisi yoktur.
- Yönergeler Türkçe yazıldı ve Türkçe isteklerle denendi. Başka dilde yanıt vermesi istenir ama ölçülmedi.
- Güvenlik taraması yardımcıdır, kanıt değildir.
- Windows ve Linux'ta otomatik testlerden geçti. Mac'te henüz denenmedi.

## English

**A skill manager for Claude Code.** Say what you want; Orkestra picks the right installed skill, runs the steps in order and checks the result. It learns each skill once, avoids running two skills that do the same job, checks required programs up front, and looks for a skill (installing only with your approval) when none fits.

```
git clone https://github.com/mmtalvr-lang/orkestra.git ~/.claude/skills/orkestra
```

Requires Claude Code and Python 3.9+. Start a new session and just ask, or use `/orkestra <task>`.

**Privacy:** no telemetry, no network access from the script. Your cards, settings and records stay on your computer and are git-ignored. `python scripts/tara.py --rapor` prints an anonymous summary; nothing is sent unless you submit it yourself.

**Platforms:** automated tests pass on Windows and Linux. Not yet tested on macOS.

**Language:** the instructions are in Turkish and were tested with Turkish requests. It is told to reply in your language, but other languages have not been measured. [Feedback](https://github.com/mmtalvr-lang/orkestra/issues/new/choose) in English is welcome.

## Lisans

[MIT](LICENSE)
