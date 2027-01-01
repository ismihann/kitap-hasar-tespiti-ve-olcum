"""
a04_masa_kitap.py
Masa düzlemini bulur, her pikselin masadan yüksekliğini hesaplar, kitap maskesini çıkarır.
  1) Grileştirme  2) Histogram + Otsu  3) Kaba masa maskesi
  4) RANSAC ile masa düzlemi  5) Yükseklik haritası  6) Kitap maskesi
Girdi : ciktilar/kare_medyan/aciXX/{rgb.png, depth_medyan.png}, veri/kalibrasyon.json
Çıktı : ciktilar/masa_kitap/aciXX/{masa_duzlemi.json, yukseklik.npy, kitap_maske.png, kontrol.jpg}
"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from araclar.dosya import resim_oku, resim_yaz
from araclar.geometri import piksel_isinlari, nokta_bulutu, ransac_duzlem, duzleme_yukseklik

import cv2
import numpy as np
import yaml

# ---- Yollar ve ayarlar ----
KOD_KLASORU = Path(__file__).resolve().parent.parent
from araclar.grup import GIRDI as GRUP_GIRDI, CIKTILAR, ACILAR as GRUP_ACILAR, kose_isimleri, okunur_ad, KALIBRASYON, ipx
GIRDI = CIKTILAR / "kare_medyan"
CIKTI = CIKTILAR / "masa_kitap"

ayarlar = yaml.safe_load((KOD_KLASORU / "ayarlar.yaml").read_text(encoding="utf-8")) or {}
ACILAR = GRUP_ACILAR
kalibrasyon = json.loads(KALIBRASYON.read_text(encoding="utf-8"))      # grubun çözünürlüğüne göre (araclar/grup.py)

# Piksel ayarları 720p için yazıldı; ipx() 1440p'de 2 ile çarpar (araclar/grup.py)
ACMA_CEKIRDEK = ipx(25)   # 3. adım: kabloları/tripodları silmek için (piksel)
GUVENLI_PAY = ipx(15)     # 3. adım: masa kenarından içeri çekme (piksel)
ACMA_KUCUK = ipx(7)       # 6. adım: kitap maskesindeki kırıntıları silme
KAPAMA = ipx(15)          # 6. adım: kitap maskesindeki boşlukları kapatma
RANSAC_ESIK_MM = 5.0      # 4. adım: düzleme ne kadar yakın "uyar" sayılır
KITAP_MIN_MM = 10.0       # 6. adım: masadan en az bu kadar yüksek
KITAP_MAX_MM = 150.0      # 6. adım: masadan en fazla bu kadar yüksek


def daire(boyut):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (boyut, boyut))


def en_buyuk_parca(maske, gecerli=None):
    """Maskedeki en büyük bağlı beyaz bölgeyi döndürür.
    gecerli verilirse (ör. depth > 0): büyüklük sadece geçerli piksellerle sayılır.
    (14 Aralık: 80 cm'den çekilen v2_aci_59'da masa ile arkadaki uzak koyu bir bölge neredeyse aynı alandaydı,
     bazen uzaktaki seçiliyordu -> masa düzlemi duvara oturuyordu. Masanın derinliği var, uzaktakinin çoğunun yok.
     v1'in 73 çekiminde seçim değişmiyor.)"""
    sayi, etiket, istatistik, _ = cv2.connectedComponentsWithStats(maske)
    if sayi <= 1:
        return np.zeros_like(maske)
    if gecerli is None:
        en_buyuk = 1 + np.argmax(istatistik[1:, cv2.CC_STAT_AREA])
    else:
        sayac = np.bincount(etiket[gecerli].ravel(), minlength=sayi)
        en_buyuk = 1 + np.argmax(sayac[1:])
    return np.where(etiket == en_buyuk, 255, 0).astype(np.uint8)


def kontrol_ciz(rgb, yukseklik, kitap_maske):
    """Yüksekliği (-20..100 mm) renklendirip RGB üstüne bindirir, kitap sınırını çizer."""
    gecerli = ~np.isnan(yukseklik)
    normal = np.clip((np.nan_to_num(yukseklik, nan=-20) + 20) / 120 * 255, 0, 255).astype(np.uint8)
    renkli = cv2.applyColorMap(normal, cv2.COLORMAP_TURBO)
    sonuc = rgb.copy()
    sonuc[gecerli] = (0.4 * rgb[gecerli] + 0.6 * renkli[gecerli]).astype(np.uint8)
    konturlar, _ = cv2.findContours(kitap_maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(sonuc, konturlar, -1, (255, 255, 255), 3)
    return sonuc


isinlar = None
for aci in ACILAR:
    rgb = resim_oku(GIRDI / okunur_ad(aci) / "rgb.png")
    depth = resim_oku(GIRDI / okunur_ad(aci) / "depth_medyan.png", cv2.IMREAD_UNCHANGED)
    h, w = depth.shape
    if isinlar is None:                                   # her açıda aynı, bir kere hesapla
        isinlar = piksel_isinlari(kalibrasyon["rgb"], w, h)

    # 1) Grileştirme
    gri = cv2.cvtColor(rgb, cv2.COLOR_BGR2GRAY)

    # 2) Histogram + Otsu: koyu pikseller beyaz olsun
    otsu_esik, koyu = cv2.threshold(gri, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # 3) Kaba masa maskesi: açma -> en büyük parça -> kenardan içeri çek
    acik = cv2.morphologyEx(koyu, cv2.MORPH_OPEN, daire(ACMA_CEKIRDEK))
    kaba_masa = cv2.erode(en_buyuk_parca(acik, depth > 0), daire(GUVENLI_PAY))     # derinliği olan en büyük koyu bölge

    # 4) RANSAC: kaba masadaki (depth'i olan) noktalardan masa düzlemi
    noktalar = nokta_bulutu(depth, isinlar)               # (h, w, 3) mm
    aday = (kaba_masa > 0) & (depth > 0)
    normal, merkez, uyan = ransac_duzlem(noktalar[aday], RANSAC_ESIK_MM)
    sapma = np.abs(duzleme_yukseklik(noktalar[aday][uyan], normal, merkez)).mean()

    # 5) Yükseklik haritası
    yukseklik = duzleme_yukseklik(noktalar, normal, merkez).astype(np.float32)
    yukseklik[depth == 0] = np.nan                        # depth yoksa yükseklik bilinmiyor

    # 6) Kitap maskesi
    #    a) masadan 10-150 mm yüksek olanlar
    yuksek = ((yukseklik > KITAP_MIN_MM) & (yukseklik < KITAP_MAX_MM)).astype(np.uint8) * 255
    #    b) masa bölgesi (masaya uyan noktaların dış sınırı)
    masa_uyan = np.zeros((h, w), np.uint8)
    satir, sutun = np.nonzero(aday)
    masa_uyan[satir[uyan], sutun[uyan]] = 255
    konturlar, _ = cv2.findContours(masa_uyan, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    masa_bolgesi = np.zeros((h, w), np.uint8)
    cv2.fillPoly(masa_bolgesi, [cv2.convexHull(np.vstack(konturlar))], 255)
    #    c) açma -> masanın üstünde duran en büyük parça -> kapama -> delik doldurma
    #       (parçayı masa bölgesiyle KESMİYORUZ; kitabın uzak kenarı bu bölgenin dışına taşabilir.
    #        Bunun yerine çoğunlukla masa bölgesinde duran parçalar arasından en büyüğünü seçiyoruz.)
    acik = cv2.morphologyEx(yuksek, cv2.MORPH_OPEN, daire(ACMA_KUCUK))
    sayi, etiket, istatistik, _ = cv2.connectedComponentsWithStats(acik)
    en_iyi, en_iyi_alan = 0, 0
    for i in range(1, sayi):
        parca = etiket == i
        alan = istatistik[i, cv2.CC_STAT_AREA]
        masada_orani = np.count_nonzero(parca & (masa_bolgesi > 0)) / alan
        if masada_orani > 0.5 and alan > en_iyi_alan:
            en_iyi, en_iyi_alan = i, alan
    kitap = np.where(etiket == en_iyi, 255, 0).astype(np.uint8)
    kitap = cv2.morphologyEx(kitap, cv2.MORPH_CLOSE, daire(KAPAMA))
    konturlar, _ = cv2.findContours(kitap, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    kitap_maske = np.zeros((h, w), np.uint8)
    cv2.fillPoly(kitap_maske, [max(konturlar, key=cv2.contourArea)], 255)

    # ---- Kaydet ----
    hedef = CIKTI / okunur_ad(aci)
    hedef.mkdir(parents=True, exist_ok=True)
    ust_yuz = yukseklik[(kitap_maske > 0) & (yukseklik > 0.7 * np.nanmax(yukseklik[kitap_maske > 0]))]
    kalinlik_tahmini = float(np.nanmedian(ust_yuz))
    (hedef / "masa_duzlemi.json").write_text(json.dumps({
        "normal": [float(x) for x in normal],
        "merkez_mm": [float(x) for x in merkez],
        "kamera_masa_mesafesi_mm": float(abs(normal @ merkez)),
        "uyan_orani": float(uyan.mean()),
        "ortalama_sapma_mm": float(sapma),
        "otsu_esik": float(otsu_esik),
        "kalinlik_on_tahmin_mm": kalinlik_tahmini,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    np.save(hedef / "yukseklik.npy", yukseklik)
    resim_yaz(hedef / "kitap_maske.png", kitap_maske)
    resim_yaz(hedef / "kontrol.jpg", kontrol_ciz(rgb, yukseklik, kitap_maske))

    print(f"{okunur_ad(aci)} ({aci}): Otsu={otsu_esik:.0f}, masaya uyan %{100 * uyan.mean():.0f}, "
          f"sapma {sapma:.1f} mm, kitap alanı {np.count_nonzero(kitap_maske)} px, "
          f"kalınlık ön tahmini ≈ {kalinlik_tahmini:.1f} mm")

print(f"✅ Bitti -> {CIKTI}")
