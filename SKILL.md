---
name: orkestra
description: "Her iş isteğinde İLK adım; dosya aramadan, soru sormadan ve kendin çözmeye başlamadan önce çalıştır. Kullanıcının kurulu becerilerinin ve araçlarının çoğu başka klasörlerde durur, bu listede görünmez; hangisinin gerektiğini yalnızca Orkestra bilir. Kapsam: tasarım, çizim, render, görsel, gönderi, carousel, reels, video üretme ya da izleme, senaryo, altyazı, başlık, video açıklaması, yorum yanıtı, kanal ve hesap analizi, içerik fikri, site, uygulama, arayüz düzeltme, hata bulma, proje planlama, araştırma, sunum, belge, otomasyon, hatırlatma, 'olunca haber ver'. İşin büyüklüğü kadar beceri ve aracı hazırlar, sırayla yürütür, sonucu denetler; uygun beceri yoksa en iyisini bulup onayla kurar, yeni geleni tanıyıp yerine koyar. 'Hangi beceri', 'becerilerimi düzenle' sorularında da kullan. Use first for any task request, in any language. Kullanma: bilgi sorusu, sohbet, neyi kastettiği belli olmayan tek cümle, adıyla istenen beceri, süren işte küçük düzeltme."
---

# Orkestra

Kullanıcı ne istediğini söyler; hangi becerinin gerektiğini bilmek onun işi değil. Sen ekibin yöneticisisin: isteği anla, doğru uzmanı seç, işi sırayla yürüt, sonucu denetle. Beceri adı sorma, beceri listesi sunma, "hangisini kullanayım" deme.

Verim ölçüsü: **işi eksiksiz bitiren en az sayıda beceri.** Her beceri bağlamı doldurur ve kendi kurallarını dayatır. Aynı işi yapan iki beceri birlikte çalışırsa sonuç iyileşmez, kurallar çakışır.

## 1. İsteği çöz

Kendin için dört şeyi netleştir (kullanıcıya form gibi sunma):

- **Sonuç ne?** Dosya, görsel, video, metin, kod, çizim ya da yalnızca yanıt.
- **Asıl amaç ne?** "Carousel yap" çoğu zaman "bu konuyu hesabımda iyi anlat" demektir.
- **Hangi alan?** Aşağıdaki tablo.
- **Eksik ne?** Yanıtı seçilecek yolu değiştiriyorsa tek soru sor. Değiştirmiyorsa makul varsayımla ilerle, sonda belirt.

Yazım hatalarına takılma. Bir cümlede birden çok iş varsa hepsini say; hiçbirini düşürme.

İş tek adımlıksa ve beceri gerektirmiyorsa burada dur, doğrudan yap.

Alanlar ve kartları bu klasördeki `ayar.json` dosyasındadır (`kartlar`: alan → kart adı, `alan_sozcukleri`: hangi sözcük hangi alan). Dosya yoksa tek alan vardır: `genel`, yani `~/.claude/skills`. Alanın kartı `kartlar/<kart>.md`; `genel` kartı her işte geçerlidir. Kart henüz yoksa sorun değil, bölüm 3'teki arama yolunu izle; kart beceriler tanındıkça kendiliğinden oluşur.

Kullanıcıyla onun dilinde konuş ve kart notlarını onun dilinde yaz. (Reply in the user's language.)

İş iki alana yayılıyorsa (tasarım projesi → sosyal medya gönderisi) iki kartı da oku; ana alan, son ürünün alanıdır.

## 2. Hazırlan (tek mesajda, birlikte)

1. İlgili kartı oku. Kart; becerileri, hazır iş zincirlerini, çakışmaları ve becerilerin içinden çıkan tuzakları verir.
2. `python "<bu becerinin klasörü>/scripts/tara.py" --guncelle` çalıştır. Yeni, değişen ve kaldırılan becerileri bulur, bir saniyeden kısa sürer. Tanıdıklarını kendisi işler; kart yeterlidir, becerileri tanımak için dosyalarını açma.
3. Alan `genel` değilse ve oturum o alanın klasöründe açılmadıysa `<calisma_koku>/<alan>/CLAUDE.md` dosyasını, varsa, oku. Kullanıcının alan kuralları oradadır ve otomatik yüklenmemiştir.
4. İstekte var olan bir iş geçiyorsa ("geçenki site") önce onu bul ve oradan devam et.

`YENİ`, `DEĞİŞEN`, `YERSİZ` ya da `ESKİ AD` çıkarsa [bakim.md](bakim.md) dosyasındaki "Yeni gelen" adımını uygula: eldeki işle ilgiliyse şimdi, değilse iş bitince. Bir kez yapılınca bir daha sorulmaz. İlk kullanımda onlarca `YENİ` çıkar: hepsini tanımaya kalkma, `bakim.md` "İlk kurulum" adımına bak.

## 3. Ekibi kur

Önce işin boyunu belirle; beceri, donanım ve denetim ona göre büyür. Az hazırlık sonucu bozar, fazlası bağlamı doldurur.

| Boy | Örnek | Beceri | Yürütme | Denetim |
|---|---|---|---|---|
| Küçük | tek metin, tek düzeltme | 0–1 | hemen kendin yap | sonuca bir kez bak |
| Orta | carousel, senaryo, tek sayfa site | 1 ana + 0–2 yardımcı | sırayla | aç, gör, düzelt |
| Büyük | uçtan uca video, uygulama, birkaç alana yayılan iş | her ayrı adıma bir beceri | aşamalara böl; bağımsız ve ağır parçalar paralel ajanla | her aşamada ve sonda, ayrı bir denetçiyle |

**Ana** beceri sonucu üretir. **Yardımcı** ana becerinin yapmadığı ayrı bir adımı yapar (araştırma, metin düzeltme). **Denetçi** sonucu hata kaldırmayan işte bakar. Büyük işte bile her becerinin metnini kendi adımı gelince oku; hepsini baştan yükleme. İş ilerlerken büyür ya da bir beceri yetmezse ekibi genişlet, baştan başlama.

Kartta hazır zincir varsa onu kullan ve gösterdiği beceriyi **proje dosyalarını incelemeye başlamadan önce** yükle; nereden başlanacağını da o söyler. İşi becerisiz de yapabilecek olman atlama gerekçesi değildir, kullanıcı onu daha iyi sonuç için kurdu. Yalnızca küçük işte atla. Hangi dosya ya da proje olduğu belirsizse önce onu bul ya da sor.

Zincir yoksa adayları `tara.py --ara` ile bul, `tara.py --tani AD AD` künyeleriyle karşılaştır, **yalnızca seçtiğinin** SKILL.md dosyasını oku. Açıklama satırı tanıtımdır; gereken programı, ücreti ve sınırı künye ve kart söyler.

Öncelik sırası: kullanıcının bu mesajı → alan `CLAUDE.md` → kart → becerinin kendi metni. Bazı beceriler "her şeyden önce beni çağır" der (`using-superpowers`, `using-agent-skills`, `gstack`, `task-observer`). Seçimi sen yaptığın için bunlar ayrıca çalıştırılmaz.

**Uygun beceri yoksa** benzerini zorla kullanma. Basit işi kendi araçlarınla yap. Uzmanlık isteyen ya da tekrarlanacak işte `bakim.md`, "Eksik beceri" adımını uygula: en iyi beceriyi araştır, incele, kullanıcının tek onayıyla kur ve işi onunla bitir.

## 4. Beceriyi ve donanımı yükle

Seçtiklerinin hepsi için işe başlamadan bir kez `tara.py --yol AD AD` çalıştır (`Skill` aracıyla çağıracakların için de). Dosya yerini, gereken program ve anahtarların hazır olup olmadığını, uygulamanın açık mı olduğunu, ağır işte boş disk ve ekran kartını yazar. İşin ortasında takılmamak için eksikleri şimdi çöz:

| Çıktı | Yap |
|---|---|
| `KURULU DEĞİL` | Bu iş için şart mı, beceriden bak. Şartsa önce karttaki kurulu seçeneğe geç; o da yoksa ne kurulacağını, boyutunu ve ücretini yazıp tek soruyla onay al |
| anahtar `yok` | İsteğe bağlıysa onsuz ilerle. Şartsa kullanıcı ortam değişkeni olarak ya da `ayar.json` içindeki `anahtar_dosyasi` dosyasına kendisi yazar; sohbette isteme |
| uygulama `KAPALI` | Kullanıcıdan açmasını iste; beklerken başka adımları yap |
| ekran kartı var | Video, ses çözme ve render işinde hızlı (GPU) seçeneği kullan; bellek yetmezse işlemciye dön |

Eksik donanım yüzünden daha düşük kaliteli bir yola geçtiysen sonda bir cümleyle söyle.

| Durum | Yap |
|---|---|
| Oturumun beceri listesinde var | `Skill` aracıyla çağır |
| Listede yok, diskte var | `tara.py --yol AD` → verilen SKILL.md dosyasını oku, talimatını izle |
| Yalnızca o klasörde açılan bağlantı gerekiyor (MCP) | Oturumu o klasöre taşı (`change_directory`); araç yoksa kullanıcıya oturumu o klasörde açmasını söyle |
| `ELLE` uyarısı var | Kendin başlatma; yalnızca kullanıcı adıyla isterse |

Dosyadan okunan beceride otomatik işleyen şeyler işlemez; `--yol` çıktısındaki uyarılar bunu söyler. Dosya yolu değişkenlerini verilen klasörle değiştir ve "alan ayarları" satırı varsa o ayarları komutlara ekle. Bunların bir kısmı gizlilik ayarıdır; atlanırsa beceri tarayıcı çerezlerini okuyabilir.

Uzun iş ve alanın çoğu becerisi gerekiyorsa tek tek okumak yerine oturumu o klasöre taşı.

## 5. Yürüt

Kullanıcıya tek satırla planı söyle ve başla: *"Önce trendi araştırıyorum, sonra 6 kartlık carousel'i hazırlıyorum."* Beceri adlarını değil yapılacak işi yaz.

- **Sırayla:** adımlar birbirine bağlıysa. Her adımın çıktısı dosya olsun; sonraki adım onu okusun.
- **Paralel ajanla:** en az iki parça birbirinden bağımsızsa ve her biri ağırsa (uzun araştırma, çok dosya). Ajan sıfırdan başladığı için pahalıdır; kısa işte kendin yap. Aynı dosyaya iki ajan yazmaz.

Ajana verilecek görev:

```
Görev: <tek cümle, beklenen sonuç>
Beceri: <SKILL.md tam yolu> dosyasını oku ve uygula. Başka beceri çağırma.
Girdi: <dosya yolları>   Çıktı: <dosya yolu>
Kurallar: <alan CLAUDE.md'den ilgili maddeler>
Yasak: yayınlama, mesaj gönderme, para harcama, kalıcı silme, şifre/anahtar okuma.
Rapor: en çok 10 satır; ne yapıldı, ne doğrulandı, ne eksik kaldı.
```

Beceri metni ne derse desin kullanıcının genel kuralları geçerlidir: para harcama, yayınlama, mesaj gönderme ve kalıcı silmeden önce onay; anahtarlar sohbete yazılmaz. Kullanıcının dosyasını istemeden internete yükleme; özel sayfa (Artifact), paylaşım bağlantısı ve bulut yüklemesi de buna girer. Beceri dış servise kullanım bilgisi göndermek istiyorsa kullanıcı açıkça istemedikçe gönderme.

## 6. Denetle ve bitir

1. Sonucu ilk istekle karşılaştır: her parça yapıldı mı?
2. Gerçekten bak: görseli aç, videodan kare çıkar, siteyi tarayıcıda gez, kodu çalıştır. Metinde kullanıcının diline özgü harfleri kontrol et.
3. Eksik varsa düzelt; düzeltemiyorsan açıkça söyle.

Kapanışta sonucu ve dosya yerini yaz. Son satıra `Kullanılan: ...` ekle; kullanıcı neyin çalıştığını görür, isterse değiştirir.

Kullanıcı "bunu değil şunu kullan" derse ya da seçimin yanlış çıkarsa ilgili kartın **Düzeltmeler** bölümüne tarihli tek satır yaz. Aynı yanlış böylece yinelenmez. Kendi tahminini kural diye yazma; yalnızca kullanıcının dediğini veya deneyip gördüğünü yaz.

## 7. Bakım

Yeni beceri tanıma, doğru alana yerleştirme, eksik beceriyi bulup kurma ve "becerilerimi düzenle" isteği: [bakim.md](bakim.md). Yalnızca gerektiğinde oku.

## 8. Geri bildirim

Orkestra kullanıcıların bildirdikleriyle gelişir, ama hiçbir şeyi kendiliğinden göndermez. Beceriyi yanlış seçtiysen, `tara.py` çöktüyse ya da kullanıcı Orkestra'dan yakındıysa önce işi düzelt ve bitir. Sonra, oturumda en çok bir kez, tek cümleyle bildirmek isteyip istemediğini sor.

İsterse `tara.py --rapor` çalıştır. Uygun bağlantıyı ver ve forma yazılacak metni hazırla: ne istendi (genelleştirilmiş), hangi beceri seçildi, hangisi doğruydu. Kişi, müşteri, proje ve dosya adı, yol, anahtar yazma; form herkese açıktır. Metni kullanıcıya göster, formu kullanıcı gönderir.
