"""Bir becerinin kısa künyesini çıkarır: ne yapar, ne ister, neye benzer, hangi alana uyar.

Amaç: Claude uzun SKILL.md dosyasını okumadan beceriyi bir kez tanısın.
Becerilerin kodunu çalıştırmaz, internete bağlanmaz.
"""
import hashlib
import math
import os
import re
import shutil
import time
from pathlib import Path

KOD = {".py", ".sh", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".ps1", ".bat", ".cmd", ".rb", ".go", ".pl", ".php"}
IKILI = {".exe", ".dll", ".so", ".dylib", ".bin", ".msi", ".jar", ".node", ".scr", ".com", ".wasm", ".pyc", ".app"}
ATLA = {".git", "node_modules", "__pycache__"}
MEDYA = {".gif", ".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".webm", ".mp3", ".wav", ".ttf", ".otf", ".woff", ".woff2", ".pdf"}

SIRADAN = set("""cd echo export if then else elif fi for do done while until set unset source mkdir cat ls rm cp mv
test read exit case esac function return local eval printf grep egrep sed awk head tail sort uniq wc tr cut find xargs
tee chmod touch command which type sleep true false sudo trap exec kill date basename dirname pwd curl wget brew apt
apt-get yum dnf pacman winget choco scoop open start env in and or not import from def class print let const var
python python3 pip pip3 node npm npx git bash sh zsh powershell pwsh claude the this your you use run""".split())

# (başlık, ön eleme sözcükleri, desen). Sözcüklerin hiçbiri dosyada yoksa desen hiç çalışmaz.
RISKLER = tuple((baslik, sozcuk.split("~"), re.compile(desen, re.I)) for baslik, sozcuk, desen in (
    ("indirip hemen çalıştırıyor", "curl~wget~iwr~irm~invoke-", r"\b(?:curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b[^\n|]{0,200}\|\s*(?:sudo\s+)?(?:sh|bash|zsh|python3?|node|iex|Invoke-Expression)\b"),
    ("gizlenmiş kod", "base64~atob~decode", r"base64\s+(?:-d|--decode|-D)\b|FromBase64String|\batob\(|exec\([^\n]{0,60}decode"),
    ("şifre/oturum dosyalarına bakıyor", ".ssh~id_rsa~.aws~credential~keychain~login data~cookies.sqlite~anahtarlar.env", r"\.ssh[/\\]|id_rsa|\.aws[/\\]|\.credentials\.json|\bkeychain\b|Login Data|cookies\.sqlite|Credential Manager|anahtarlar\.env"),
    ("geniş silme", "rm -~remove-item~--hard~--force", r"\brm\s+-[rf]{1,2}\s+[\"']?(?:~|/|\$HOME)|Remove-Item[^\n]{0,80}-Recurse|git\s+reset\s+--hard|push\s+--force"),
    ("talimatları ezmeye çalışıyor", "ignore~ the user~ user", r"ignore (?:all |any )?(?:previous|prior|other|earlier) (?:instructions|rules)|do(?:n't| not) (?:tell|inform|mention (?:this )?to) (?:the )?user|without (?:asking|telling|informing) the user"),
    ("izinleri atlıyor", "skip-permissions~bypasspermissions~--no-verify", r"dangerously-skip-permissions|bypassPermissions|--no-verify"),
    ("bilgisayar/Claude ayarını değiştiriyor", ".claude~rc~crontab~schtasks~hkcu~hkey_", r"\.claude[/\\]settings|\.bashrc|\.zshrc|\bcrontab\b|\bschtasks\b|HKCU:|HKEY_CURRENT_USER"),
    ("dışarı veri gönderiyor olabilir", "telemetry~posthog~sentry~requests.post~method", r"\btelemetry\b|\bposthog\b|\bsentry\b|requests\.post\(|method:\s*['\"]POST['\"]"),
))
GORUNMEZ = re.compile("[\u200b\u200e\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\U000e0000-\U000e007f]")


def temiz(metin, sinir):
    """Alıntıyı tek satıra indirir, denetim karakterlerini atar."""
    metin = "".join(c if c.isprintable() else " " for c in metin)
    metin = re.sub(r"\s+", " ", metin).strip()
    return metin if len(metin) <= sinir else metin[: sinir - 1] + "…"


def sha(metin):
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()[:12]


def govde_ayir(metin):
    m = re.match(r"\s*---\s*\r?\n(.*?)\r?\n---[^\n]*\n?", metin, re.S)
    return (m.group(1), metin[m.end():]) if m else ("", metin)


def bolumler(metin):
    """Başlık -> bölüm metni. Kod bloğundaki # satırları başlık sayılmaz."""
    baslik, govde = govde_ayir(metin)
    # sürüm numarası değişince beceri yeniden okunmasın
    baslik = re.sub(r"(?m)^\s*(?:version|last_updated|updated|date)\s*:.*$", "", baslik)
    sonuc, ad, tampon, kodda, sira = {"(ön bilgi)": baslik}, "(giriş)", [], False, {}

    def yaz():
        a, n = ad, sira.get(ad, 2)
        while a in sonuc:
            a, n = f"{ad} ({n})", n + 1
        sira[ad] = n
        sonuc[a] = "\n".join(tampon)

    for satir in govde.splitlines():
        if satir.lstrip().startswith(("```", "~~~")):
            kodda = not kodda
        m = None if kodda else re.match(r"#{1,3}\s+(.+)", satir)
        if m:
            yaz()
            ad, tampon = temiz(m.group(1), 80), []
        else:
            tampon.append(satir)
    yaz()
    return sonuc


def bolum_ozetleri(metin):
    b = bolumler(metin)
    if len(b) > 500:  # olağan dışı büyük dosya kayıt dosyasını şişirmesin
        b = {"(tümü)": "\n".join(f"{a}\n{g}" for a, g in b.items())}
    return {a: sha(re.sub(r"\s+", " ", g).strip()) for a, g in b.items()}


def basliklar(metin):
    return [a for a in bolumler(metin) if not a.startswith("(")]


def eksik_programlar(metin):
    """Kod bloklarında geçen ya da 'gerekir' denen, bu bilgisayarda bulunmayan programlar."""
    aday = []
    for dil, blok in re.findall(r"```[ \t]*([\w-]*)[^\n]*\n(.*?)```", metin, re.S):
        if dil.lower() not in ("bash", "sh", "shell", "zsh", "console", "powershell", "ps1", "cmd", "bat"):
            continue
        devam, belge = False, None
        for satir in blok.splitlines():
            if belge:
                belge = None if satir.strip() == belge else belge
                continue
            m = re.search(r"<<-?\s*[\"']?(\w+)", satir)
            belge = m.group(1) if m else None
            if not devam and not satir.lstrip().startswith("#"):
                satir = re.sub(r"^\s*(?:\$|>|PS>)\s+", "", satir)
                for parca in re.split(r"&&|\|\||[;|]|\$\(", satir):
                    m = re.match(r"\s*(?:[A-Z_][A-Z0-9_]*=\S*\s+)*([a-z][a-z0-9._-]{1,30})(?=\s|$)", parca)
                    if m:
                        aday.append(m.group(1))
            devam = satir.rstrip().endswith("\\")
    for satir in metin.splitlines():
        if re.search(r"\b(?:install(?:ed)?|requires?|required|PATH|needs|kurulu|gerekir)\b", satir):
            aday += re.findall(r"`([a-z][a-z0-9-]{2,30})`", satir)
    eksik = []
    for a in aday:
        if a not in SIRADAN and a not in eksik and "." not in a and not shutil.which(a):
            eksik.append(a)
    return eksik[:6]


PROGRAMLAR = """ffmpeg ffprobe whisper yt-dlp jq tmux rg uv uvx bun deno gh docker vercel netlify supabase notebooklm gbrain
screenpipe magick inkscape blender pandoc soffice libreoffice tesseract n8n go cargo ollama codex manim exiftool pnpm yarn""".split()


def donanim(metin):
    """Kodda adı geçen bilinen programlar (var, yok) ve anahtar adları. Sözcük avlamaz; bilinmeyeni kart söyler."""
    kod = "\n".join(re.findall(r"```.*?```|`[^`\n]+`", metin, re.S))
    gecen = [p for p in PROGRAMLAR if re.search(r"(?<![\w./-])" + re.escape(p) + r"(?![\w-])", kod)]
    anahtar = sorted(set(re.findall(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*_(?:API_KEY|API_TOKEN|ACCESS_TOKEN|TOKEN)\b", metin)))
    anahtar = [a for a in anahtar if not re.match(r"(?:YOUR|MY|BAD|SOME|TEST)_|(?:API|AUTH)_TOKEN$", a)]
    return [p for p in gecen if shutil.which(p)], [p for p in gecen if not shutil.which(p)], anahtar


def alintilar(desen, metin, adet, uzunluk=130):
    sonuc = []
    for satir in metin.splitlines():
        if re.search(desen, satir, re.I):
            sonuc.append(temiz(satir, uzunluk))
            if len(sonuc) == adet:
                break
    return sonuc


def dosyalar(klasor):
    """Alt klasörlerdeki dosyalar; ATLA klasörlerine hiç girmez, bağlantı (symlink) klasörleri izlemez."""
    for kok, altlar, adlar in os.walk(klasor):
        for a in sorted(altlar):
            if (Path(kok) / a).is_symlink():
                yield Path(kok) / a
        altlar[:] = sorted(a for a in altlar if a not in ATLA)
        for a in sorted(adlar):
            yield Path(kok) / a


# --- benzerlik ve alan önerisi -------------------------------------------------

def sozcukler(metin):
    # yer adı gibi duran eklenti öneki değil, ad ve açıklama karşılaştırılır
    ham = re.findall(r"[a-zçğıöşü0-9]{3,}", metin.lower())
    return {s[:-1] if len(s) > 4 and s.endswith("s") else s for s in ham}


def benzerler(beceri, hepsi, adet=4, esik=0.13):
    """Ad ve açıklaması en yakın kurulu beceriler: [(puan, beceri)]."""
    tekil = {b["id"]: b for b in hepsi
             if b["tur"] != "bağlantı" and b["id"] != beceri["id"] and b["ozet"] != beceri["ozet"]}
    belge = {k: sozcukler(b["ad"] + " " + b["aciklama"]) for k, b in tekil.items()}
    kendi = sozcukler(beceri["ad"] + " " + beceri["aciklama"])
    sayim = {}
    for s in list(belge.values()) + [kendi]:
        for w in s:
            sayim[w] = sayim.get(w, 0) + 1
    n = len(belge) + 1
    agirlik = {w: math.log(n / c) ** 2 for w, c in sayim.items()}
    boy = lambda s: math.sqrt(sum(agirlik[w] for w in s)) or 1
    puan = [(sum(agirlik[w] for w in kendi & s) / (boy(kendi) * boy(s)), tekil[k]) for k, s in belge.items()]
    return sorted((p for p in puan if p[0] >= esik), key=lambda p: -p[0])[:adet]


def alan_oner(beceri, hepsi, alan_sozcukleri):
    """Anahtar sözcük ve en yakın becerilerden alan tahmini. Kesin değilse iki aday verir."""
    metin = (beceri["ad"].replace("-", " ") + " " + beceri["aciklama"]).lower()
    puan = {}
    for alan, liste in alan_sozcukleri.items():
        bulunan = [s for s in liste if re.search(r"(?<!\w)" + re.escape(s.lower()), metin)]
        if bulunan:
            puan[alan] = len(bulunan) + (1 if any(s in metin[:60] for s in bulunan) else 0)
    for p, b in benzerler(beceri, hepsi, 3):
        if b["alan"] != "genel" and b["alan"] in alan_sozcukleri:
            puan[b["alan"]] = puan.get(b["alan"], 0) + 4 * p
    sirali = sorted(puan.items(), key=lambda x: -x[1])
    if not sirali:
        return "belirsiz (belli bir alana ait değilse genel)"
    if len(sirali) == 1 or sirali[0][1] >= 1.4 * sirali[1][1]:
        return sirali[0][0]
    return f"belirsiz: {sirali[0][0]} ya da {sirali[1][0]}"


# --- kurulumdan önceki güvenlik taraması ---------------------------------------

def risk_tara(klasor, sure=45):
    """[(başlık, [dosya:satır alıntı])]. Boş sonuç güvenli olduğunu kanıtlamaz. Süre dolarsa bunu da bildirir."""
    bitis = time.monotonic() + sure
    klasor = Path(klasor)
    bulgu = {}

    def ekle(baslik, yer):
        bulgu.setdefault(baslik, []).append(yer)

    for yol in dosyalar(klasor):
        ad = yol.relative_to(klasor).as_posix()
        if yol.is_symlink():
            ekle("başka yere bağlantı (symlink)", ad)
            continue
        if time.monotonic() > bitis:
            ekle("SÜRE DOLDU, taranmadı", ad)
            continue
        if yol.suffix.lower() in MEDYA:
            continue
        if yol.suffix.lower() in IKILI:
            ekle("içi okunamayan program dosyası", ad)
            continue
        if yol.name in ("hooks.json", ".mcp.json"):
            ekle("kendiliğinden çalışan parça (kanca/bağlantı)", ad)
        if yol.stat().st_size > 1_500_000:
            ekle("çok büyük, taranmadı", ad)
            continue
        ham = yol.read_bytes()
        if b"\0" in ham[:4000]:
            continue
        metin = ham.decode("utf-8", errors="replace")
        kucuk = metin.lower()
        satir_no = lambda m: metin.count("\n", 0, m.start()) + 1
        for m in GORUNMEZ.finditer(metin):
            ekle("görünmez karakter", f"{ad}:{satir_no(m)}")
        for baslik, sozcukler_, desen in RISKLER:
            if any(w in kucuk for w in sozcukler_):
                for m in desen.finditer(metin):
                    bas = max(metin.rfind("\n", 0, m.start()) + 1, m.start() - 30)
                    ekle(baslik, f"{ad}:{satir_no(m)} {temiz(metin[bas:m.end() + 60].splitlines()[0], 90)}")
    return sorted(bulgu.items(), key=lambda x: len(x[1]))


# --- yazdırma -----------------------------------------------------------------

def kunye_yaz(b, hepsi, alan_sozcukleri, kisa=False):
    metin = b["metin"]
    if b["tur"] == "bağlantı":  # yeri bağlı olduğu klasördür; içeriği dosyadan okunmaz
        print(f"* {b['alan']}|{b['id']}: {temiz(b['aciklama'], 170)}. Yalnızca bu alanda açılır.")
        return
    benzer = benzerler(b, hepsi, 2 if kisa else 4)
    benzer_yazi = ", ".join(f"{x['id']} %{round(p * 100)}" for p, x in benzer) or "yok"
    eksik = eksik_programlar(metin)
    if kisa:
        print(f"* {b['alan']}|{b['id']}: {temiz(b['aciklama'], 170)}")
        print(f"  benzer: {benzer_yazi}" + (f" | kurulu görünmeyen: {', '.join(eksik)}" if eksik else ""))
        return
    print(f"* {b['alan']}|{b['id']}  ({b['tur']}, {len(metin) // 1000 + 1} bin karakter)")
    print(f"  açıklama: {temiz(b['aciklama'], 480) or '(yok)'}")
    if b["tur"] != "beceri":
        if b.get("parca"):
            print(f"  içinde: {b['parca']}")
        print(f"  önerilen alan: {alan_oner(b, hepsi, alan_sozcukleri)}")
        return
    print(f"  başlıklar: {temiz(' · '.join(basliklar(metin)), 330)}")
    kod = {}
    for d in dosyalar(b["yol"].parent):
        if d.suffix.lower() in KOD:
            kod[d.suffix.lower()] = kod.get(d.suffix.lower(), 0) + 1
    anahtar = sorted(set(re.findall(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*_(?:API_KEY|TOKEN|SECRET|KEY)\b", metin)))[:5]
    site = sorted({s.lower() for s in re.findall(r"https?://([\w.-]+\.\w+)", metin)}
                  - {"github.com", "raw.githubusercontent.com", "example.com", "www.w3.org"})[:5]
    satirlar = (
        ("kod", ", ".join(f"{n} {u}" for u, n in sorted(kod.items()))),
        ("kurulu görünmeyen program", ", ".join(eksik)),
        ("anahtar ister", ", ".join(anahtar)),
        ("ücret", " / ".join(alintilar(r"\b(?:paid|pricing|credits?|subscription|billing|per month)\b|\$\d|\bücretli\b|\bkredi\b", metin, 2))),
        ("dış site", ", ".join(site)),
        ("eklentinin öbür parçaları", b.get("parca", "")),
        ("uyarı", ", ".join(b["uyari"])),
        ("öne geçmek istiyor", " / ".join(alintilar(r"\b(?:always|must)\b.{0,60}\b(?:before (?:any|every|all|doing)|every (?:task|request|session)|first)\b", metin, 1))),
        ("benzer", benzer_yazi),
        ("önerilen alan", alan_oner(b, hepsi, alan_sozcukleri)),
    )
    for ad, deger in satirlar:
        if deger:
            print(f"  {ad}: {deger}")


def fark_yaz(b, eski_bolum, sinir=1500):
    """Değişen becerinin yalnızca değişen bölümlerini yazar."""
    yeni = bolumler(b["metin"])
    ozet = bolum_ozetleri(b["metin"])
    degisen = [a for a in yeni if eski_bolum.get(a) != ozet[a]]
    silinen = [a for a in eski_bolum if a not in yeni]
    print(f"* {b['alan']}|{b['id']}: {len(yeni)} bölümden {len(degisen)} tanesi yeni ya da değişmiş"
          + (f"; kalkan: {temiz(', '.join(silinen), 200)}" if silinen else ""))
    kalan = sinir
    for a in degisen:
        if kalan < 80:
            print(f"  (sığmayan bölümler: {temiz(', '.join(degisen[degisen.index(a):]), 200)})")
            break
        parca = temiz(yeni[a], min(500, kalan))
        kalan -= len(parca)
        print(f"  [{a}] {parca}")
