"""
Açı grubu seçimi (30 Kasım).

Her açı grubunun girdisi ve çıktısı ayrı tutulur:
    girdi : vision/<gruplar.X.girdi>/...
    çıktı : capraz_cekim_kod/ciktilar/<grup adı>/{kalibrasyon_hizali, kare_medyan, masa_kitap, olcum, hasar}

Hangi grup çalışacak?
    1) komut satırı:  python adimlar/a05_olcum.py --grup aci_47_derece
    2) yoksa ayarlar.yaml "calisma_grubu"
Hepsini sırayla çalıştırmak için: python hepsini_calistir.py

Çözünürlük (14 Aralık, v2):
    ayarlar.yaml'da grubun "cozunurluk" satırı: 720 (v1, varsayılan) ya da 1440 (capraz_cek4 çekimleri).
    KALIBRASYON / KALIBRASYON_HAM : o çözünürlüğün kalibrasyon dosyaları (veri/)
    OLCEK                          : 720p'ye göre kaç kat (720 -> 1, 1440 -> 2)
    px(x)   : piksel cinsinden uzunluk ayarını ölçekler   (ör. px(3) -> 720p: 3, 1440p: 6)
    ipx(x)  : px ama tam sayı;  tek(k): tek sayı çekirdek;  gauss(img, k): GaussianBlur (k, k) karşılığı
    alan(x) : piksel cinsinden alan ayarını ölçekler      (ör. alan(3000) -> 1440p: 12000)
    mm cinsinden ayarlar ölçeklenmez. "1 px kaç mm" sınırları (mm/px) OLCEK'e bölünür: aynı geometri, aynı karar.
    720p'de (OLCEK = 1) bütün yardımcılar değeri AYNEN döndürür -> v1 sonuçları değişmez.
"""
import json
import sys
from pathlib import Path

import yaml

KOD_KLASORU = Path(__file__).resolve().parent.parent
PROJE_KOKU = KOD_KLASORU.parent
AYARLAR = yaml.safe_load((KOD_KLASORU / "ayarlar.yaml").read_text(encoding="utf-8")) or {}
GRUPLAR = AYARLAR.get("gruplar") or {}

# Alt kapak (ters) çekimde köşe sırası: kitabın üstü görüntünün solunda
TERS_KOSELER = ["sirt_ust", "sirt_alt", "agiz_alt", "agiz_ust"]


def _grup_adi():
    if "--grup" in sys.argv:
        i = sys.argv.index("--grup")
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return AYARLAR.get("calisma_grubu") or next(iter(GRUPLAR), None)


GRUP = _grup_adi()
if GRUP not in GRUPLAR:
    raise SystemExit(f"Grup bulunamadı: {GRUP}. ayarlar.yaml 'gruplar' içindekiler: {list(GRUPLAR)}")

_ayar = GRUPLAR[GRUP]
GIRDI = PROJE_KOKU / "vision" / _ayar["girdi"]
CIKTILAR = KOD_KLASORU / "ciktilar" / GRUP

# ---- Çözünürlük ----
KALIBRASYON_DOSYALARI = {          # çözünürlük -> (özet, ham)
    720: ("kalibrasyon.json", "kalibrasyon_ham.json"),
    1440: ("kalibrasyon_1440p.json", "kalibrasyon_ham_1440p.json"),
}
COZUNURLUK = int(_ayar.get("cozunurluk", 720))
if COZUNURLUK not in KALIBRASYON_DOSYALARI:
    raise SystemExit(f"{GRUP}: cozunurluk {COZUNURLUK} desteklenmiyor ({list(KALIBRASYON_DOSYALARI)})")
KALIBRASYON = KOD_KLASORU / "veri" / KALIBRASYON_DOSYALARI[COZUNURLUK][0]
KALIBRASYON_HAM = KOD_KLASORU / "veri" / KALIBRASYON_DOSYALARI[COZUNURLUK][1]
OLCEK = COZUNURLUK / 720


def px(deger):
    """Piksel cinsinden uzunluk ayarı (720p için yazılmış) -> bu grubun çözünürlüğünde."""
    return deger * OLCEK


def alan(deger):
    """Piksel cinsinden alan ayarı (720p için yazılmış) -> bu grubun çözünürlüğünde."""
    return deger * OLCEK * OLCEK


def ipx(deger):
    """px() ama tam sayı (çekirdek boyutu, range, sayaç gibi yerler için). 720p'de değer aynen kalır."""
    return int(round(deger * OLCEK))


def tek(deger):
    """Tek sayı çekirdek boyutu (GaussianBlur gibi). 720p'de değer aynen kalır (3 -> 3), 1440p'de 3 -> 7."""
    return deger if OLCEK == 1 else (int(round(deger * OLCEK)) | 1)


def gauss(goruntu, k):
    """cv2.GaussianBlur(goruntu, (k, k), 0) -> 720p'de birebir aynısı; başka çözünürlükte bulanıklık (sigma)
    aynı oranda büyür (piksel değil mm olarak aynı bulanıklık)."""
    import cv2
    if OLCEK == 1:
        return cv2.GaussianBlur(goruntu, (k, k), 0)
    sigma = (0.3 * ((k - 1) * 0.5 - 1) + 0.8) * OLCEK          # OpenCV'nin k için kullandığı sigma x ölçek
    return cv2.GaussianBlur(goruntu, (0, 0), sigma)


def _cekim_klasorleri():
    """aciXX_kitap adı -> klasör (alt klasörler dahil)."""
    return {p.parent.name: p.parent for p in GIRDI.rglob("depth_raw_*.png")}


CEKIMLER = _cekim_klasorleri()
ACILAR = _ayar.get("acilar") or sorted(CEKIMLER, key=lambda a: int(a[3:].split("_")[0]))


def kose_isimleri():
    """Genel kose_isimleri + bu gruptaki ters çekimler (olcum.json 'ters': true) otomatik."""
    tablo = dict(AYARLAR.get("kose_isimleri") or {})
    for ad, klasor in CEKIMLER.items():
        bilgi = klasor / "olcum.json"
        if ad not in tablo and bilgi.exists():
            try:
                if json.loads(bilgi.read_text(encoding="utf-8")).get("ters"):
                    tablo[ad] = TERS_KOSELER
            except Exception:
                pass
    return tablo


def _okunur_adlar():
    """Çıktı klasör adları: aci59_mor -> 47_mor_ust_1 (açı_kitap_kapak_sıra).
    Aynı açı+kitap+kapaktan tek çekim varsa sıra numarası yazılmaz (ör. 47_mor_alt).
    Girdi klasörleri (vision) ve tahminler.json anahtarları aciXX_kitap olarak kalır."""
    import re
    sayi = re.search(r"aci_(\d+)", GRUP) or re.search(r"(\d+)", GRUP)
    aci_no = sayi.group(1) if sayi else GRUP
    ters = {ad for ad, k in kose_isimleri().items() if ad != "varsayilan" and k == TERS_KOSELER}
    anahtar = {a: (a.split("_", 1)[1], "alt" if a in ters else "ust") for a in ACILAR}
    toplam, sira, adlar = {}, {}, {}
    for a in ACILAR:
        toplam[anahtar[a]] = toplam.get(anahtar[a], 0) + 1
    for a in ACILAR:
        kitap, kapak = anahtar[a]
        sira[anahtar[a]] = sira.get(anahtar[a], 0) + 1
        ek = f"_{sira[anahtar[a]]}" if toplam[anahtar[a]] > 1 else ""
        adlar[a] = f"{aci_no}_{kitap}_{kapak}{ek}"
    return adlar


OKUNUR_AD = _okunur_adlar()


def okunur_ad(aci):
    """aciXX_kitap -> çıktı klasör adı (ör. aci59_mor -> 47_mor_ust_1)."""
    return OKUNUR_AD.get(aci, aci)


print(f"== Grup: {GRUP}  ({len(ACILAR)} çekim, {COZUNURLUK}p, girdi: vision/{_ayar['girdi']}, çıktı: ciktilar/{GRUP})")
