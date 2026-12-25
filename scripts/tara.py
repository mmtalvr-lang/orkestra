#!/usr/bin/env python3
"""Kurulu becerileri tanır, kartlarla eşler, nasıl çağrılacağını söyler.

Her iş başında
  tara.py --guncelle          yeniyi/değişeni bulur; tanıdığını okumadan karta işler
  tara.py --guncelle --sessiz yalnızca yeni ya da değişen varsa tek satır yazar

Tanıma (her beceri için bir kez)
  tara.py --tani [AD..]       kısa künye; ad verilmezse tanınmayanların hepsi
  tara.py --isle "AD [AD..]" "Ne yapar" "Ne zaman / tuzak"   karta satır yazar, tanındı sayar
  tara.py --kaydet AD [AD..]  karttaki satır hâlâ doğruysa yalnızca tanındı sayar

Yerleştirme ve kurma
  tara.py --yerlestir AD|KLASOR ALAN          beceriyi doğru alana taşır
  tara.py --incele KLASOR                     kurmadan önce künye + güvenlik taraması
  tara.py --kur KLASOR ALAN [KAYNAK]          incelenen klasörü alana kopyalar
  tara.py --aranan "ihtiyaç" "sonuç"          arama sonucunu not eder

Bakma
  tara.py                     özet (hiçbir şey yazmaz)
  tara.py --alan genel        bir alanın becerileri
  tara.py --yol AD [AD..]     dosya yolu, çağırma biçimi ve uyarılar
  tara.py --ara KELIME..      ad ve açıklamada, eski arama notlarında arar

Geri bildirim
  tara.py --rapor             adsız durum özeti ve hazır bildirim bağlantısı; kendisi hiçbir şey göndermez

AD, birden çok alanda varsa "alan|ad" biçiminde yazılabilir.
Becerilerin kodunu çalıştırmaz, internete bağlanmaz.
"""
import contextlib
import datetime
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import traceback
import urllib.parse
from pathlib import Path

import kunye

if os.name == "nt":
    import msvcrt
else:
    import fcntl

KOK = Path(__file__).resolve().parent.parent
EV = Path.home()
CLAUDE = EV / ".claude"
DURUM = KOK / "durum.json"
ARANAN = KOK / "kartlar" / "arananlar.md"
HATALAR = KOK / "hatalar.log"
DEPO = "https://github.com/mmtalvr-lang/orkestra"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


# --- dosya yardımcıları ---------------------------------------------------------

def json_oku(yol, varsayilan):
    try:
        veri = json.loads(Path(yol).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return varsayilan
    return veri if isinstance(veri, type(varsayilan)) else varsayilan


def metin_oku(yol):
    """Not Defteri'nde ANSI olarak kaydedilmiş kartı da okur."""
    veri = Path(yol).read_bytes()
    try:
        return veri.decode("utf-8-sig")
    except UnicodeDecodeError:
        return veri.decode("cp1254", errors="replace")


def yaz(yol, metin):
    """Yarım dosya kalmasın diye önce geçiciye yazar, sonra yerine koyar."""
    gecici = Path(f"{yol}.{os.getpid()}.tmp")
    with open(gecici, "w", encoding="utf-8", newline="\n") as f:
        f.write(metin)
    for kalan in range(20, -1, -1):  # Windows, dosyayı o an okuyan biri varsa değiştirmeye izin vermez
        try:
            return os.replace(gecici, yol)
        except PermissionError:
            if not kalan:
                gecici.unlink(missing_ok=True)
                raise
            time.sleep(0.05)


@contextlib.contextmanager
def kilit(bekle=10):
    """Aynı anda açılan oturumlar birbirinin kaydını ezmesin. Betik yarıda ölürse kilidi işletim sistemi bırakır."""
    with open(KOK / "durum.kilit", "a+b") as f:
        son = time.monotonic() + bekle
        while True:
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1) if os.name == "nt" else fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() > son:
                    raise TimeoutError from None
                time.sleep(0.03)
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1) if os.name == "nt" else fcntl.flock(f, fcntl.LOCK_UN)


AYAR = json_oku(KOK / "ayar.json", {})
STUDYO = Path(AYAR.get("calisma_koku", "~")).expanduser()
KARTLAR = AYAR.get("kartlar", {"genel": "genel"})
SOZCUKLER = AYAR.get("alan_sozcukleri", {})


def alan_klasoru(alan):
    return CLAUDE if alan == "genel" else STUDYO / alan / ".claude"


def alan_bul(ad):
    return next((a for a, k in KARTLAR.items() if ad.lower() in (a.lower(), k)), None)


def kisalt(yol):
    try:
        return "~/" + Path(yol).relative_to(EV).as_posix()
    except ValueError:
        return Path(yol).as_posix()


# --- tarama ---------------------------------------------------------------------

def alan_oku(baslik, ad):
    """Ön bilgi (frontmatter) içinden tek alanı okur; çok satırlı değerleri birleştirir."""
    m = re.search(rf"^{ad}:[ \t]*(.*(?:\r?\n[ \t]+.*)*)", baslik, re.M)
    if not m:
        return ""
    metin = re.sub(r"\s+", " ", m.group(1)).strip()
    return re.sub(r"^[>|][+-]?\s*", "", metin).strip("\"' ")


def beceri_oku(dosya, alan, onek="", parca=""):
    ham = dosya.read_bytes()
    metin = ham.decode("utf-8", errors="replace")
    baslik = kunye.govde_ayir(metin)[0]
    klasor = dosya.parent.name
    ad = alan_oku(baslik, "name") or klasor
    uyari = []
    if re.search(r"^disable-model-invocation:\s*true", baslik, re.M):
        uyari.append("ELLE")
    if re.search(r"^!`", metin, re.M):
        uyari.append("ONKOMUT")
    if re.search(r"^hooks:", baslik, re.M):
        uyari.append("KANCA")
    if "CLAUDE_SKILL_DIR" in metin or "CLAUDE_PLUGIN_ROOT" in metin:
        uyari.append("DEGISKEN")
    return {"id": onek + (ad if onek else klasor), "ad": ad, "alan": alan, "tur": "beceri", "yol": dosya,
            "aciklama": alan_oku(baslik, "description"), "metin": metin, "parca": parca,
            "ozet": hashlib.sha256(ham).hexdigest()[:16], "uyari": uyari}


def becerileri_oku(dosyalar, alan, onek="", parca=""):
    """Okunamayan tek dosya (klasör, kilitli, kopuk bağlantı) bütün taramayı durdurmasın."""
    for d in dosyalar:
        try:
            if d.is_file() and d.parent.resolve() != KOK:
                yield beceri_oku(d, alan, onek, parca)
        except OSError:
            continue


def diger_oku(kimlik, alan, tur, yol, aciklama, imza, parca=""):
    """Beceri içermeyen eklenti ve MCP bağlantısı."""
    return {"id": kimlik, "ad": kimlik, "alan": alan, "tur": tur, "yol": yol, "aciklama": aciklama,
            "metin": aciklama + "\n" + parca, "parca": parca,
            "ozet": hashlib.sha256(imza.encode("utf-8")).hexdigest()[:16], "uyari": []}


def eklenti_oku(kurulum, alan, eklenti):
    bilgi = json_oku(kurulum / ".claude-plugin" / "plugin.json", {})
    ad = eklenti.split("@")[0]
    say = lambda k: len(list((kurulum / k).glob("*.md")))
    parca = [f"{say(k)} {t}" for k, t in (("commands", "komut"), ("agents", "ajan")) if say(k)]
    if bilgi.get("hooks") or (kurulum / "hooks" / "hooks.json").is_file():
        parca.append("kanca (kendiliğinden çalışır)")
    if bilgi.get("mcpServers") or (kurulum / ".mcp.json").is_file():
        parca.append("MCP bağlantısı")
    parca = ", ".join(parca)
    ozel = bilgi.get("skills")
    ozel = [ozel] if isinstance(ozel, str) else ozel
    bulunan = []
    for k in [kurulum / k for k in (ozel or ["skills"]) if isinstance(k, str)]:
        dosyalar = [k / "SKILL.md"] if (k / "SKILL.md").is_file() else sorted(k.glob("*/SKILL.md"))
        bulunan += becerileri_oku(dosyalar, alan, ad + ":", parca)
    if not bulunan:
        aciklama = str(bilgi.get("description", ""))
        bulunan = [diger_oku(ad, alan, "eklenti", kurulum / ".claude-plugin" / "plugin.json",
                             aciklama, aciklama + parca, parca)]
    return bulunan


def baglantilar(alan, claude_json):
    """O alanda açılan MCP bağlantıları. Yalnızca ad ve program adı alınır; anahtarlar okunmaz."""
    kaynak = {}
    if alan == "genel":
        kaynak.update(claude_json.get("mcpServers") or {})
    else:
        kaynak.update(json_oku(STUDYO / alan / ".mcp.json", {}).get("mcpServers") or {})
        for yol, proje in (claude_json.get("projects") or {}).items():
            if Path(yol) == STUDYO / alan:
                kaynak.update(proje.get("mcpServers") or {})
    for ad, m in kaynak.items():
        program = Path(str(m.get("command") or "")).name
        site = re.sub(r"^\w+://([^/?#@]+@)?([^/?#]+).*", r"\2", str(m.get("url") or ""))
        imza = json.dumps([m.get("command"), m.get("args"), m.get("url")])
        yield diger_oku(f"mcp:{ad}", alan, "bağlantı", STUDYO / alan, f"MCP bağlantısı {ad} ({program or site})", imza)


def tara():
    """Her alan için o alanda açılan oturumun göreceği her şeyi toplar."""
    kurulu = json_oku(CLAUDE / "plugins" / "installed_plugins.json", {}).get("plugins", {})
    claude_json = json_oku(EV / ".claude.json", {})
    bulunan = []
    for alan in KARTLAR:
        klasor = alan_klasoru(alan)
        bulunan += becerileri_oku(sorted((klasor / "skills").glob("*/SKILL.md")), alan)
        acik = {}
        for f in ("settings.json", "settings.local.json"):
            acik.update(json_oku(klasor / f, {}).get("enabledPlugins", {}))
        for eklenti, durum in acik.items():
            kayitlar = kurulu.get(eklenti) or []
            if durum is not True or not kayitlar:
                continue
            uygun = [k for k in kayitlar if Path(k.get("projectPath", "")) == klasor.parent]
            kurulum = Path((uygun or kayitlar)[0].get("installPath", ""))
            if kurulum.is_dir():
                bulunan += eklenti_oku(kurulum, alan, eklenti)
        bulunan += baglantilar(alan, claude_json)
    return bulunan


def yersizler(beceriler):
    """Hiçbir alana ait olmayan yere kurulmuşlar: bu klasördeki beceriler, başka projeye bağlı eklentiler.

    Git deposunun kendi becerileri o projenin parçasıdır; taşımak projeyi bozar, bu yüzden sayılmaz."""
    if set(KARTLAR) <= {"genel"}:
        return []  # alan tanımlanmamış: proje klasöründeki beceri zaten yerindedir
    alanlar = {alan_klasoru(a).resolve() for a in KARTLAR}
    sonuc = []
    burasi = Path.cwd()
    ustler = [burasi, *burasi.parents]
    ustler = ustler[:next((i for i, k in enumerate(ustler) if k in (EV, STUDYO)), len(ustler))]
    depo = next((i for i, k in enumerate(ustler) if (k / ".git").exists()), -1)
    for k in ustler[depo + 1:]:
        if (k / ".claude").resolve() not in alanlar:
            sonuc += [(kisalt(d.parent), "beceri") for d in sorted((k / ".claude" / "skills").glob("*/SKILL.md")) if d.is_file()]
    bilinen = {b["id"].split(":")[0] for b in beceriler}
    for eklenti, kayitlar in json_oku(CLAUDE / "plugins" / "installed_plugins.json", {}).get("plugins", {}).items():
        yollar = [Path(k["projectPath"]) for k in kayitlar if k.get("projectPath")]
        if eklenti.split("@")[0] not in bilinen and yollar and not any((y / ".claude").resolve() in alanlar for y in yollar):
            sonuc.append((eklenti, "eklenti"))
    return sonuc


# --- durum ve kart ----------------------------------------------------------------

def anahtar(b):
    return f"{b['alan']}|{b['id']}"


def durum_oku():
    try:
        d = json.loads(DURUM.read_text(encoding="utf-8-sig"))
    except (FileNotFoundError, ValueError):  # okunamayan (kilitli) dosya boş sayılmaz; yoksa arşiv silinirdi
        d = {}
    if d.get("surum") != 2:  # ilk sürüm: {"alan|ad": "özet"}
        d = {"surum": 2, "beceriler": {k: {"ham": v} for k, v in d.items() if isinstance(v, str)}}
    for k in ("beceriler", "arsiv", "kaynaklar"):
        d.setdefault(k, {})
    return d


def durum_yaz(d):
    yaz(DURUM, json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True))


def kayit(b):
    return {"ham": b["ozet"], "bolum": kunye.bolum_ozetleri(b["metin"])}


def kart_yolu(alan):
    return KOK / "kartlar" / f"{KARTLAR.get(alan, 'genel')}.md"


def kart_oku(alan):
    try:
        return metin_oku(kart_yolu(alan)).splitlines()
    except FileNotFoundError:
        return None


def hucre(satir):
    """Kart satırının ilk hücresindeki ters tırnaklı adlar."""
    return re.findall(r"`([^`]+)`", satir.split("|")[1]) if satir.startswith("| `") else []


def kart_adlari(alan):
    satirlar = kart_oku(alan)
    return None if satirlar is None else {a for s in satirlar for a in hucre(s)}


def uyar(kimlik, ad):
    return ad == kimlik or (ad.endswith("*") and kimlik.startswith(ad[:-1]))


def kartta(kimlik, adlar):
    return any(uyar(kimlik, a) for a in adlar)


def kart_kalan(alan, kimlik):
    """Becerinin karttaki satırının ilk hücreden sonrası."""
    for s in kart_oku(alan) or []:
        if kartta(kimlik, hucre(s)):
            return s.split("|", 2)[2].strip()
    return None


def kart_cikar(alan, kimlik):
    satirlar, yeni, yer = kart_oku(alan) or [], [], None
    for s in satirlar:
        adlar = hucre(s)
        if kimlik in adlar:
            yer = len(yeni) if yer is None else yer
            adlar.remove(kimlik)
            if not adlar:
                continue
            s = "| " + " ".join(f"`{a}`" for a in adlar) + " |" + s.split("|", 2)[2]
        yeni.append(s)
    if yer is not None:
        yaz(kart_yolu(alan), "\n".join(yeni) + "\n")
    return yer


def kart_ekle(alan, kimlikler, kalan, yer=None):
    """Satırı 'Beceri' tablosuna ekler; tablo yoksa kurar."""
    satirlar = kart_oku(alan)
    if satirlar is None:
        satirlar = [f"# {alan} kartı", "", "## Düzeltmeler"]
    satir = "| " + " ".join(f"`{k}`" for k in kimlikler) + " | " + kalan.strip()
    baslar = [i for i, s in enumerate(satirlar) if s.startswith("| Beceri |")]
    if yer is None and baslar:
        yer = baslar[-1]
        while yer < len(satirlar) and satirlar[yer].startswith("|"):
            yer += 1
    if yer is None:
        yer = next((i for i, s in enumerate(satirlar) if s.startswith("## Düzeltmeler")), len(satirlar))
        satirlar[yer:yer] = ["## Beceriler", "", "| Beceri | Ne yapar | Kullan / kullanma |", "|---|---|---|", ""]
        yer += 4
    satirlar.insert(yer, satir)
    yaz(kart_yolu(alan), "\n".join(satirlar) + "\n")


def zincirde(alan, kimlik):
    """Kaldırılan becerinin adı kartın başka yerinde geçiyor mu (satır numaraları)."""
    kisa = kimlik.split(":")[-1]
    return [i for i, s in enumerate(kart_oku(alan) or [], 1)
            if kisa != "*" and re.search(rf"`(?:{re.escape(kimlik)}|{re.escape(kisa)})`", s)]


# --- karşılaştırma ------------------------------------------------------------------

def karsilastir(beceriler, d):
    """Tanınmayanlar: (yeni, değişen)."""
    bilinen = d["beceriler"]
    yeni = [b for b in beceriler if anahtar(b) not in bilinen]
    degisen = [b for b in beceriler if anahtar(b) in bilinen and bilinen[anahtar(b)]["ham"] != b["ozet"]]
    return yeni, degisen


def guncelle(beceriler, sessiz=False):
    d = durum_oku()
    ilk = json.dumps(d, sort_keys=True)
    bilinen, arsiv = d["beceriler"], d["arsiv"]
    simdi = {anahtar(b): b for b in beceriler}
    notlar = []

    # 0) Kayıt dosyası yok ya da bozuk: kartta notu olan her şey tanınmış sayılır, baştan okunmaz.
    if not bilinen:
        adlar = {alan: kart_adlari(alan) or () for alan in KARTLAR}
        bilinen.update({k: kayit(b) for k, b in simdi.items() if kartta(b["id"], adlar[b["alan"]])})
        if bilinen:
            notlar.append(f"Kayıt kartlardan yeniden kuruldu ({len(bilinen)}).")

    # 1) Kaldırılanlar: bilgi silinmez, arşive alınır; geri gelirse yeniden okunmaz.
    for alan in KARTLAR:
        if not alan_klasoru(alan).parent.is_dir():
            continue  # klasör o an erişilemiyor; kaldırılmış sayma
        kimlikler = [b["id"] for b in beceriler if b["alan"] == alan]
        gecmis = [k.split("|", 1)[1] for k in bilinen if k.startswith(alan + "|")]
        for ad in sorted(kart_adlari(alan) or []):
            if any(uyar(k, ad) for k in kimlikler) or not any(uyar(k, ad) for k in gecmis):
                continue  # hiç tanınmamış adı (elle yazılmış, başka bilgisayardan gelmiş) silme
            arsiv.setdefault(f"{alan}|{ad}", {})["satir"] = kart_kalan(alan, ad)
            durum_yaz(d)  # not önce arşive yazılır; arada kesilirse kaybolmaz
            kart_cikar(alan, ad)
            notlar.append(f"KALDIRILMIŞ: {alan}|{ad} (kart satırı arşivlendi)")
        for k in [k for k in bilinen if k.startswith(alan + "|") and k not in simdi]:
            arsiv.setdefault(k, {}).update(bilinen.pop(k))

    # 2) Tanınanlar: geri gelen, taşınan, kopyalanan ya da önemsiz değişen beceri okunmadan işlenir.
    for k, b in simdi.items():
        if k not in bilinen:
            eski = arsiv.get(k)
            if eski and eski.get("ham"):
                bilinen[k] = {x: eski[x] for x in ("ham", "bolum") if x in eski}
                for ak in [ak for ak in arsiv if ak.startswith(b["alan"] + "|") and uyar(b["id"], ak.split("|", 1)[1])]:
                    kalan = arsiv.pop(ak).get("satir")
                    if kalan and not kartta(b["id"], kart_adlari(b["alan"]) or ()):
                        kart_ekle(b["alan"], [ak.split("|", 1)[1]], kalan)
                notlar.append(f"GERİ GELDİ: {k} (eski notu geri kondu)")
            else:
                ayni = next((x for x, v in list(bilinen.items()) + list(arsiv.items()) if v.get("ham") == b["ozet"]), None)
                if ayni:
                    ealan, eid = ayni.split("|", 1)
                    kalan = kart_kalan(ealan, eid) or arsiv.get(ayni, {}).get("satir")
                    if kalan and not kartta(b["id"], kart_adlari(b["alan"]) or ()):
                        kart_ekle(b["alan"], [b["id"]], kalan)
                    bilinen[k] = kayit(b)
                    if ayni in arsiv:
                        arsiv.pop(ayni)
                        d["kaynaklar"].update({k: d["kaynaklar"].pop(ayni)} if ayni in d["kaynaklar"] else {})
                    notlar.append(f"TANINDI: {k}, {ayni} ile aynı (notu taşındı)")
        if k in bilinen:
            v = bilinen[k]
            if v["ham"] == b["ozet"]:
                v.setdefault("bolum", kunye.bolum_ozetleri(b["metin"]))
            elif v.get("bolum") == kunye.bolum_ozetleri(b["metin"]):
                v["ham"] = b["ozet"]  # yalnız boşluk ya da sürüm numarası değişmiş

    if json.dumps(d, sort_keys=True) != ilk:
        durum_yaz(d)

    yeni, degisen = karsilastir(beceriler, d)
    yersiz = yersizler(beceriler)
    # Artık hiçbir yerde kurulu olmayan becerinin adı iş zincirinde kaldıysa düzeltilene dek bildirilir.
    kisalar = {b["id"].split(":")[-1] for b in beceriler}
    eski_ad = [f"{k} (kart satırı {', '.join(map(str, yer))})" for k in arsiv
               if k.split("|", 1)[1].split(":")[-1] not in kisalar and (yer := zincirde(*k.split("|", 1)))]
    if sessiz:
        if yeni or degisen or yersiz or eski_ad:
            print(f"Orkestra: {len(yeni)} yeni, {len(degisen)} değişen, {len(yersiz)} yersiz, {len(eski_ad)} eski adlı beceri var. "
                  f"Sıradaki işin sonunda {(KOK / 'bakim.md').as_posix()} dosyasındaki 'Yeni gelen' adımını uygula.")
        return
    for n in notlar:
        print(n)
    grup = {}
    for b in yeni:
        ad = b["id"].split(":")[0] + ":*" if ":" in b["id"] and b["tur"] == "beceri" else b["id"]
        grup[f"{b['alan']}|{ad}"] = grup.get(f"{b['alan']}|{ad}", 0) + 1
    liste_kisa("YENİ", [k + (f" ({n} beceri)" if n > 1 else "") for k, n in grup.items()])
    liste_kisa("DEĞİŞEN", [anahtar(b) for b in degisen])
    liste_kisa("YERSİZ (alan klasöründe değil)", [f"{a} [{t}]" for a, t in yersiz])
    liste_kisa("ESKİ AD (kurulu değil, zincirden çıkar)", eski_ad)
    if yeni or degisen or yersiz or eski_ad:
        print("Ne yapılacağı: bakim.md, 'Yeni gelen'.")
    else:
        print(f"{len(beceriler)} kayıt tanınıyor, kartlar güncel.")


def liste_kisa(baslik, liste, sinir=15):
    if liste:
        fazla = f" ... {len(liste) - sinir} tane daha" if len(liste) > sinir else ""
        print(f"{baslik} ({len(liste)}): " + ", ".join(liste[:sinir]) + fazla)


def ozet(beceriler):
    d = durum_oku()
    yeni, degisen = karsilastir(beceriler, d)
    simdi = {anahtar(b) for b in beceriler}
    sayim = {}
    for b in beceriler:
        sayim[b["alan"]] = sayim.get(b["alan"], 0) + 1
    print(f"{len(beceriler)} kayıt: " + ", ".join(f"{a} {n}" for a, n in sayim.items()))
    kartsiz, bos = [], []
    for alan in KARTLAR:
        adlar = kart_adlari(alan)
        kimlikler = {b["id"] for b in beceriler if b["alan"] == alan}
        if adlar is None:
            bos.append(f"{alan}: kart dosyası yok")
            continue
        kartsiz += [f"{alan}|{k}" for k in sorted(kimlikler) if not kartta(k, adlar)]
        bos += [f"{alan}|{a}" for a in sorted(adlar) if not any(uyar(k, a) for k in kimlikler)]
    listeler = (("YENİ", [anahtar(b) for b in yeni]), ("DEĞİŞEN", [anahtar(b) for b in degisen]),
                ("KALDIRILMIŞ", [k for k in d["beceriler"] if k not in simdi]), ("KARTI YOK", kartsiz),
                ("KARTTA VAR, KURULU DEĞİL", bos), ("YERSİZ", [a for a, _ in yersizler(beceriler)]))
    for baslik, liste in listeler:
        liste_kisa(baslik, liste, 25)
    if not any(l for _, l in listeler):
        print("Kartlar güncel.")


# --- komutlar -----------------------------------------------------------------------

def bul(beceriler, ad):
    alan = None
    if "|" in ad:
        alan, ad = ad.split("|", 1)
        alan = alan_bul(alan) or alan
    aday = [b for b in beceriler if alan in (None, b["alan"])]
    if ad.endswith("*"):
        return [b for b in aday if uyar(b["id"], ad)]
    return ([b for b in aday if ad.lower() in (b["id"].lower(), b["ad"].lower())]
            or [b for b in aday if b["id"].split(":")[-1].lower() == ad.lower()])


def tani(beceriler, adlar):
    d = durum_oku()
    yeni, degisen = karsilastir(beceriler, d)
    if adlar:
        secili = [b for a in adlar for b in bul(beceriler, a)]
        for a in adlar:
            if not bul(beceriler, a):
                print(f"{a}: kurulu değil")
    else:
        secili = yeni + degisen
        yersiz = yersizler(beceriler)
        for yer, tur in yersiz:
            if tur == "beceri":
                b = beceri_oku(Path(yer).expanduser() / "SKILL.md", "YERSİZ")
                b["id"] = b["ad"]
                kunye.kunye_yaz(b, beceriler, SOZCUKLER)
                print(f'  yerine koy: tara.py --yerlestir "{yer}" ALAN, sonra --isle')
            else:
                print(f"YERSİZ eklenti {yer}: bakim.md, 'Yerleştir' tablosu")
        if not secili and not yersiz:
            print("Tanınmayan beceri yok.")
    gorulen = set()
    tekil = [b for b in secili if not (b["ozet"] in gorulen or gorulen.add(b["ozet"]))]
    for b in tekil:
        eski = d["beceriler"].get(anahtar(b), {})
        if b in degisen and eski.get("bolum"):
            print(f"  karttaki satır: {kart_kalan(b['alan'], b['id']) or '(yok)'}")
            kunye.fark_yaz(b, eski["bolum"])
        else:
            kunye.kunye_yaz(b, beceriler, SOZCUKLER, kisa=not adlar and len(tekil) > 6)


def isle(beceriler, adlar, ne, zaman):
    adlar = [adlar] if bul(beceriler, adlar) else [a for a in re.split(r"[\s,]+", adlar) if a]
    secili = [(a, bul(beceriler, a)) for a in adlar]
    yok = [a for a, b in secili if not b]
    if yok:
        print("Kurulu değil: " + ", ".join(yok))
        return 2
    d = durum_oku()
    hucreler = " | ".join(re.sub(r"\s+", " ", x).replace("|", "/").strip() for x in (ne, zaman)) + " |"
    for alan in dict.fromkeys(b["alan"] for _, l in secili for b in l):
        kimlikler, yerler = [], []
        for a, liste in secili:
            buradaki = [b for b in liste if b["alan"] == alan]
            if buradaki:
                kimlikler.append(a.split("|")[-1] if a.endswith("*") else buradaki[0]["id"])
                for b in buradaki:
                    d["beceriler"][anahtar(b)] = kayit(b)
        for k in kimlikler:
            onceki = len(kart_oku(alan) or [])
            yer = kart_cikar(alan, k)
            if yer is not None:
                # satır yerinde kaldıysa (başka adlar da vardı) yenisi hemen altına gelir
                yerler.append(yer + (len(kart_oku(alan)) == onceki))
        kart_ekle(alan, kimlikler, hucreler, min(yerler) if yerler else None)
        print(f"{KARTLAR[alan]} kartına yazıldı: {', '.join(kimlikler)}")
    durum_yaz(d)
    return 0


UYGULAMALAR = {"autocad": "acad.exe", "sketchup-masaustu": "sketchup.exe", "photoshop": "photoshop.exe"}


def komut_al(*komut):
    try:
        return subprocess.run(komut, capture_output=True, timeout=6, text=True, encoding="utf-8", errors="replace").stdout or ""
    except (OSError, subprocess.SubprocessError):
        return ""


def dolu_anahtarlar():
    """Dolu anahtarların yalnızca ADLARI. Değerler saklanmaz, yazılmaz."""
    dolu = {a for a, d in os.environ.items() if d}
    try:
        for s in metin_oku(STUDYO / AYAR.get("anahtar_dosyasi", "anahtarlar.env")).splitlines():
            ad, esit, deger = s.partition("=")
            if esit and deger.strip().strip("\"'") and not ad.lstrip().startswith("#"):
                dolu.add(ad.strip())
    except OSError:
        pass
    return dolu


def donanim_yaz(b, dolu):
    """Becerinin istediği program ve anahtar hazır mı. Ağır iş ise True döner."""
    var, yok, anahtar = kunye.donanim(b["metin"])
    if var:
        print("  hazır program: " + ", ".join(var))
    if yok:
        print("  KURULU DEĞİL: " + ", ".join(yok) + "  (metinde geçiyor; bu iş için şart mı, beceriden bak)")
    if anahtar:
        eksik = [a for a in anahtar if a not in dolu]
        print("  anahtar: " + "; ".join(filter(None, [
            ", ".join(a for a in anahtar if a in dolu) + " dolu" if len(eksik) < len(anahtar) else "",
            ", ".join(eksik[:4]) + (f" ve {len(eksik) - 4} tane daha" if len(eksik) > 4 else "") + " yok (çoğu isteğe bağlıdır)" if eksik else ""])))
    return bool({"ffmpeg", "whisper", "blender", "ollama"} & set(var + yok)) or bool(re.search(r"remotion|hyperframes", b["id"]))


def bilgisayar_yaz():
    bos = shutil.disk_usage(Path.home()).free // 10**9
    kart = komut_al("nvidia-smi", "--query-gpu=name,memory.free", "--format=csv,noheader").strip().splitlines()
    print(f"bilgisayar: boş disk {bos} GB" + (", ekran kartı " + kart[0].replace(", ", ", boş belleği ") if kart else ", NVIDIA ekran kartı yok"))


def yol_yaz(beceriler, adlar):
    dolu, agir, acik = dolu_anahtarlar(), False, None
    for ad in adlar:
        eslesen = bul(beceriler, ad)
        if not eslesen:
            print(f"{ad}: kurulu değil")
        for b in eslesen:
            print(f"{b['id']}  (alan: {b['alan']}, {len(b['metin']) // 1000 + 1} bin karakter)")
            if b["tur"] == "bağlantı":
                print(f"  bağlantı: yalnızca oturum {kisalt(b['yol'])} klasöründeyken açılır")
                exe = UYGULAMALAR.get(b["id"].split(":")[-1])
                if exe and os.name == "nt":
                    acik = komut_al("tasklist", "/fo", "csv", "/nh").lower() if acik is None else acik
                    print(f"  uygulama: {'açık' if exe in acik else 'KAPALI; önce açılmalı'}")
                continue
            print(f"  dosya: {b['yol'].as_posix()}")
            for u in b["uyari"]:
                print("  uyarı: " + {
                    "ELLE": "yalnızca kullanıcı adıyla isterse çalışır; kendin başlatma",
                    "ONKOMUT": "!`...` satırları dosyadan okununca çalışmaz; ne yaptığını anlayıp gerekirse elle çalıştır",
                    "KANCA": "kancaları dosyadan okununca devreye girmez",
                    "DEGISKEN": f"${{CLAUDE_SKILL_DIR}} = {b['yol'].parent.as_posix()}"
                                + (f" ; ${{CLAUDE_PLUGIN_ROOT}} = {b['yol'].parent.parent.parent.as_posix()}" if ":" in b["id"] else ""),
                }[u])
            env = {}
            for f in ("settings.json", "settings.local.json"):
                env.update(json_oku(alan_klasoru(b["alan"]) / f, {}).get("env", {}))
            if env and b["alan"] != "genel":
                print("  alan ayarları (başka klasördeyken komutlara ekle): " + ", ".join(sorted(env))
                      + f"  -> {kisalt(alan_klasoru(b['alan']) / 'settings.json')}")
            agir = donanim_yaz(b, dolu) or agir
    if agir:
        bilgisayar_yaz()


def hedef_hazirla(klasor, alan_adi, ad=None):
    """(hedef klasör, hata)."""
    alan = alan_bul(alan_adi)
    if not alan:
        return None, "Alan bulunamadı. Alanlar: " + ", ".join(KARTLAR.values())
    if not (klasor / "SKILL.md").is_file():
        return None, f"{kisalt(klasor)} içinde SKILL.md yok"
    # Yalnız klasörün kendisi bağlantı mı: üst yol kısaltılmış (RUNNER~1) ya da bağlantılı (/var) olabilir.
    if os.path.normcase(os.path.realpath(klasor)) != os.path.normcase(os.path.join(os.path.realpath(klasor.parent), klasor.name)):
        return None, f"{kisalt(klasor)} bir bağlantı (symlink); asıl yeri {kisalt(klasor.resolve())}. Taşımak yerine asıl klasörü --kur ile kopyala"
    hedef = alan_klasoru(alan) / "skills" / (ad or klasor.name)
    if hedef.exists():
        return None, f"{kisalt(hedef)} zaten var; üstüne yazılmadı"
    return hedef, None


def yerlestir(beceriler, ad, alan_adi):
    klasor = Path(ad).expanduser()
    if not (klasor / "SKILL.md").is_file():
        eslesen = bul(beceriler, ad)
        if len(eslesen) != 1:
            print(f"{ad}: " + ("kurulu değil" if not eslesen else "birden çok yerde var, alan|ad yaz: "
                                + ", ".join(anahtar(b) for b in eslesen)))
            return 2
        if ":" in eslesen[0]["id"] or eslesen[0]["tur"] != "beceri":
            print("Bu bir eklentinin ya da bağlantının parçası; klasörü taşınmaz. bakim.md, 'Yerleştir' bölümüne bak.")
            return 2
        klasor = eslesen[0]["yol"].parent
    klasor = Path(os.path.abspath(klasor))
    if klasor.resolve() == KOK:
        print("Orkestra taşınmaz.")
        return 2
    hedef, hata = hedef_hazirla(klasor, alan_adi)
    if hata:
        print(hata)
        return 2
    hedef.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(klasor), str(hedef))
    print(f"Taşındı: {kisalt(klasor)} -> {kisalt(hedef)}")
    guncelle(tara())
    return 0


def risk_yaz(klasor):
    bulgu = kunye.risk_tara(klasor)
    if not bulgu:
        print("  güvenlik taraması: işaret yok (kanıt değildir)")
    for baslik, yerler in bulgu:
        print(f"  DİKKAT {baslik} ({len(yerler)}): " + " ; ".join(yerler[:2]))


def incele(beceriler, klasor):
    klasor = Path(klasor).expanduser().resolve()
    dosyalar = [klasor / "SKILL.md"] if (klasor / "SKILL.md").is_file() else \
        [d for d in sorted(klasor.rglob("SKILL.md")) if not kunye.ATLA & set(d.relative_to(klasor).parts)]
    if not dosyalar:
        print("SKILL.md bulunamadı.")
        return 2
    if len(dosyalar) > 1:
        print(f"{len(dosyalar)} beceri var; birini seçip klasörünü incele:")
        for f in dosyalar[:40]:
            b = beceri_oku(f, "aday")
            print(f"  {f.parent.relative_to(klasor).as_posix()}: {kunye.temiz(b['aciklama'], 130)}")
        return 0
    b = beceri_oku(dosyalar[0], "aday")
    b["id"] = b["ad"]
    boyut = sum(d.stat().st_size for d in kunye.dosyalar(b["yol"].parent) if not d.is_symlink())
    print(f"klasör: {b['yol'].parent.as_posix()} ({boyut // 1024 + 1} KB)")
    ayni = [anahtar(x) for x in beceriler if x["ozet"] == b["ozet"]]
    if ayni:
        print("  ZATEN KURULU: " + ", ".join(ayni))
    kunye.kunye_yaz(b, beceriler, SOZCUKLER)
    risk_yaz(b["yol"].parent)
    return 0


def kur(klasor, alan_adi, kaynak=""):
    klasor = Path(os.path.abspath(Path(klasor).expanduser()))
    # indirilen klasörün adı rastgele olabilir; becerinin kendi adı kullanılır
    ad = beceri_oku(klasor / "SKILL.md", "aday")["ad"] if (klasor / "SKILL.md").is_file() else ""
    hedef, hata = hedef_hazirla(klasor, alan_adi, ad if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", ad) else None)
    if hata:
        print(hata)
        return 2
    hedef.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(klasor, hedef, ignore=shutil.ignore_patterns(*kunye.ATLA), symlinks=True)
    if kaynak:
        d = durum_oku()
        d["kaynaklar"][f"{alan_bul(alan_adi)}|{hedef.name}"] = kaynak
        durum_yaz(d)
    print(f"Kuruldu: {kisalt(hedef)}")
    return 0


def aranan_yaz(ihtiyac, sonuc):
    satirlar = metin_oku(ARANAN).splitlines() if ARANAN.is_file() else [
        "# Arananlar", "", "Kurulu olmayan işler için yapılmış aramalar. Aynı arama üç ay içinde yinelenmez.", "",
        "| Tarih | İhtiyaç | Sonuç |", "|---|---|---|"]
    hucreler = [re.sub(r"\s+", " ", x).replace("|", "/").strip() for x in (ihtiyac, sonuc)]
    satirlar.append(f"| {datetime.date.today():%d.%m.%Y} | {hucreler[0]} | {hucreler[1]} |")
    yaz(ARANAN, "\n".join(satirlar) + "\n")
    print("Not edildi.")


def liste_yaz(beceriler, genislik=150):
    for b in beceriler:
        isaret = " [ELLE]" if "ELLE" in b["uyari"] else ""
        print(f"{b['alan']} | {b['id']}{isaret}: {b['aciklama'][:genislik]}")


def ara(beceriler, kelimeler):
    k = [re.compile(r"(?<!\w)" + re.escape(a), re.I) for a in re.split(r"[\s,]+", " ".join(kelimeler)) if a]
    puan = [(sum(bool(w.search(b["id"] + " " + b["aciklama"])) for w in k), b) for b in beceriler]
    esik = max((p for p, _ in puan), default=0) / 2
    puan = sorted((p for p in puan if p[0] and p[0] > esik), key=lambda p: -p[0])
    liste_yaz([b for _, b in puan[:15]])
    if not puan:
        print("Kurulu eşleşme yok.")
    if ARANAN.is_file():
        for s in metin_oku(ARANAN).splitlines():
            if re.match(r"\| \d", s) and any(w.search(s) for w in k):
                print("daha önce arandı: " + s.strip("| "))


def hata_yaz(e, komut):
    """Yalnızca bu bilgisayara yazar. Hata metni dosya yolu içerebileceği için alınmaz; tür ve satır yeter."""
    yer = " < ".join(f"{Path(s.filename).name}:{s.lineno}" for s in reversed(traceback.extract_tb(e.__traceback__))
                     if Path(s.filename).name in ("tara.py", "kunye.py"))
    komut = komut if komut in KOMUTLAR else "?"
    try:
        onceki = metin_oku(HATALAR).splitlines()[-19:] if HATALAR.is_file() else []
        yaz(HATALAR, "\n".join(onceki + [f"{datetime.date.today()} {komut} {type(e).__name__} {yer}"]) + "\n")
    except OSError:
        pass


def rapor():
    """Beceri adı, klasör yolu, kullanıcı adı ve kart içeriği yazılmaz; yalnızca sayılar ve sürümler."""
    try:
        surum = metin_oku(KOK / "SURUM").strip()
    except OSError:
        surum = "?"
    satirlar = [f"Orkestra {surum}, {platform.system()} {platform.release()}, Python {platform.python_version()}"]
    try:
        beceriler = tara()
        yeni, degisen = karsilastir(beceriler, durum_oku())
        tur = lambda t: sum(b["tur"] == t for b in beceriler)
        satirlar.append(f"{tur('beceri')} beceri, {tur('eklenti')} eklenti, {tur('bağlantı')} bağlantı, {len(KARTLAR)} alan, "
                        f"{len(yeni)} yeni, {len(degisen)} değişen")
    except Exception as e:  # bozuk kurulumda da rapor alınabilsin
        satirlar.append(f"tarama çalışmadı: {type(e).__name__}")
    if HATALAR.is_file():
        satirlar += ["son hatalar:"] + metin_oku(HATALAR).splitlines()[-5:]
    metin = "\n".join(satirlar)
    print(metin)
    print("\nHiçbir şey gönderilmedi. Bildirmek istersen aç, oku, kendin gönder:")
    for ad, sablon in (("Hata", "hata.yml"), ("Yanlış beceri seçti", "yanlis-secim.yml"), ("Deneyim / öneri", "deneyim.yml")):
        print(f"  {ad}: {DEPO}/issues/new?" + urllib.parse.urlencode({"template": sablon, "rapor": metin}))


KOMUTLAR = ("--guncelle", "--tani", "--isle", "--kaydet", "--yerlestir", "--incele", "--kur", "--aranan",
            "--alan", "--yol", "--ara", "--rapor")
YAZANLAR = ("--guncelle", "--isle", "--kaydet", "--yerlestir", "--kur", "--aranan")


def main(argv):
    if argv[:1] and argv[0] in YAZANLAR:
        try:
            with kilit():
                return calistir(argv)
        except TimeoutError:
            if "--sessiz" in argv:
                return 0  # öbür oturum aynı kontrolü zaten yapıyor
            print("Kayıtlar şu an başka bir oturumda kullanılıyor; birkaç saniye sonra yeniden dene.")
            return 2
    return calistir(argv)


def calistir(argv):
    komut, *a = argv or [""]
    if komut in ("-h", "--help"):
        print(__doc__)
        return 0
    if komut == "--kur" and len(a) in (2, 3):
        return kur(*a)
    if komut == "--aranan" and len(a) == 2:
        aranan_yaz(*a)
        return 0
    if komut == "--rapor" and not a:
        rapor()
        return 0
    beceriler = tara()
    if not komut:
        ozet(beceriler)
    elif komut == "--guncelle" and a in ([], ["--sessiz"]):
        guncelle(beceriler, bool(a))
    elif komut == "--tani":
        tani(beceriler, a)
    elif komut == "--isle" and len(a) == 3:
        return isle(beceriler, *a)
    elif komut == "--yerlestir" and len(a) == 2:
        return yerlestir(beceriler, *a)
    elif komut == "--incele" and len(a) == 1:
        return incele(beceriler, a[0])
    elif komut == "--alan" and len(a) == 1:
        alan = alan_bul(a[0])
        if not alan:
            print("Alanlar: " + ", ".join(KARTLAR.values()))
            return 2
        liste_yaz([b for b in beceriler if b["alan"] == alan])
    elif komut == "--yol" and a:
        yol_yaz(beceriler, a)
    elif komut == "--ara" and a:
        ara(beceriler, a)
    elif komut == "--kaydet" and a:
        d = durum_oku()
        secili = [b for x in a for b in bul(beceriler, x)]
        for b in secili:
            d["beceriler"][anahtar(b)] = kayit(b)
        durum_yaz(d)
        print(f"{len(secili)} beceri tanındı sayıldı.")
        return 0 if secili else 2
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as hata:
        hata_yaz(hata, (sys.argv[1:] or [""])[0])
        raise
