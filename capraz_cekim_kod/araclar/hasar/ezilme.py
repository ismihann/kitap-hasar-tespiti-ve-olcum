"""
Ezilme: Kapakta (özellikle köşe/kenarlarda) keskin, lokal bir çukur var mı?
Burkulmanın sapma haritasından:
  büyük blur  -> "etraftaki normal yükseklik"   (kare ezikten büyük olmalı)
  fark        -> burkulma silinir, ezik + gürültü kalır
  küçük blur  -> gürültü sulanır, ezik kalır      (kare ezikten küçük olmalı)
Her bölgede en derin çukur = ezilme skoru (mm).
"""
import cv2
import numpy as np

from araclar.hasar.burkulma import burkulma, KOYU_SINIR, EN_AZ_PIKSEL
from araclar.hasar.ortak import sonuc, bos_hesaba_katmadan_blur
from araclar.grup import ipx

BUYUK_KARE = ipx(41)    # piksel, ~3-4 cm  (ezikten büyük)          (720p: 41, 1440p: 82)
KUCUK_KARE = ipx(7)     # piksel, ~0.5 cm  (ezikten küçük, gürültüden büyük)  (720p: 7, 1440p: 14)


def ezilme(kitap):
    # 1) Sapma haritası ve kenar payı: burkulmanın hesapladığının aynısı
    b = burkulma(kitap)
    sapma, kenar_payi = b["harita"], b["kenar_payi_px"]

    # 2) Güvenilir pikseller (burkulmadakiyle aynı kural: kenar şeridi, koyu baskı ve boşlar hariç)
    gri = cv2.cvtColor(kitap["rgb"], cv2.COLOR_BGR2GRAY)
    kenara_uzaklik = cv2.distanceTransform(kitap["kapak_maske"], cv2.DIST_L2, 5)
    guvenilir = (kenara_uzaklik >= kenar_payi) & (gri >= KOYU_SINIR) & ~np.isnan(sapma)

    # 3) Büyük blur: her pikselin etrafındaki normal yükseklik
    normal_yukseklik = bos_hesaba_katmadan_blur(sapma, guvenilir, BUYUK_KARE)

    # 4) Fark: komşularından ne kadar alçak/yüksek (burkulma burada silinir)
    fark = sapma - normal_yukseklik

    # 5) Küçük blur: tek tük gürültüyü sulandır, ezik kalsın
    ezik_haritasi = bos_hesaba_katmadan_blur(fark, guvenilir, KUCUK_KARE)
    ezik_haritasi[~guvenilir] = np.nan

    # 6) Her bölgede en derin çukur (sadece aşağı doğru olanlar)
    bolge_sonuclari = {}
    for ad, bolge in kitap["bolgeler"].items():
        degerler = ezik_haritasi[bolge & guvenilir]
        if len(degerler) < EN_AZ_PIKSEL:
            bolge_sonuclari[ad] = {"skor": None, "piksel": int(len(degerler))}
            continue
        derinlik = max(0.0, float(-np.percentile(degerler, 2)))     # en eksi %2'lik dilim -> derinlik (mm)
        bolge_sonuclari[ad] = {"skor": derinlik, "piksel": int(len(degerler))}

    # 7) Genel skor: en derin çukurlu bölge
    gecerli = {ad: s for ad, s in bolge_sonuclari.items() if s["skor"] is not None}
    en_kotu = max(gecerli, key=lambda ad: gecerli[ad]["skor"])
    genel = gecerli[en_kotu]["skor"]
    detay = f"en derin keskin çukur {en_kotu} bölgesinde ≈ {genel:.1f} mm"

    return sonuc(genel, "mm", detay, ezik_haritasi, bolge_sonuclari)
