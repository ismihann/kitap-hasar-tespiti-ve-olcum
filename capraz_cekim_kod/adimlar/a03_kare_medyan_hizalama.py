"""
a03_kare_medyan_hizalama.py
Her açının 5 karesini 1. kareye oturtur (kare hizalama), sonra depth'lerin medyanını alır.
Girdi : vision/<girdi_klasoru>/aciXX/rgb_*.png  (ayarlar.yaml: girdi_klasoru)
        ciktilar/kalibrasyon_hizali/aciXX/depth_hizali_*.png
Çıktı : ciktilar/kare_medyan/aciXX/rgb.png            (referans RGB = 1. kare)
        ciktilar/kare_medyan/aciXX/depth_medyan.png   (16-bit, mm)
        ciktilar/kare_medyan/aciXX/kontrol.jpg        (depth medyan RGB üstünde)
        ciktilar/kare_medyan/aciXX/once_sonra.jpg     (hizalama öncesi/sonrası farkı)
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from araclar.dosya import resim_oku, resim_yaz
from araclar.gorsel import kontrol_goruntusu

import cv2
import numpy as np
import yaml

warnings.filterwarnings("ignore", message="All-NaN slice")   # hiç depth olmayan pikseller için uyarı

# ---- Yollar ve ayarlar ----
KOD_KLASORU = Path(__file__).resolve().parent.parent
PROJE_KOKU = KOD_KLASORU.parent
from araclar.grup import GIRDI as GRUP_GIRDI, CIKTILAR, ACILAR as GRUP_ACILAR, kose_isimleri, okunur_ad, px
DEPTH_GIRDI = CIKTILAR / "kalibrasyon_hizali"
CIKTI = CIKTILAR / "kare_medyan"

ayarlar = yaml.safe_load((KOD_KLASORU / "ayarlar.yaml").read_text(encoding="utf-8")) or {}
RGB_GIRDI = GRUP_GIRDI
# Çekim adı -> klasör (alt klasörlerde de ara, ör. capraz_cekim2/aci_1/aci14_beyaz)
KLASORLER = {p.parent.name: p.parent for p in RGB_GIRDI.rglob("rgb_*.png")}
ACILAR = GRUP_ACILAR
EN_AZ_GECERLI = 3      # bir pikselin medyanı için en az kaç karede depth olmalı
RANSAC_ESIK_PX = px(3.0)   # homografi için: eşleşme bu kadar pikselden fazla saparsa hatalı sayılır (720p: 3, 1440p: 6)


def kare_hizala(referans, kare):
    """
    'kare'yi 'referans'a oturtan dönüşümü (homografi) bulur.
    1) Her iki görüntüde köşe benzeri ayırt edici noktalar bul (ORB)
    2) Noktaları eşleştir
    3) Eşleşmelere en iyi uyan dönüşümü bul, hatalı eşleşmeleri ele (RANSAC)
    """
    orb = cv2.ORB_create(5000)
    g_ref = cv2.cvtColor(referans, cv2.COLOR_BGR2GRAY)
    g_kare = cv2.cvtColor(kare, cv2.COLOR_BGR2GRAY)
    nokta_ref, tanim_ref = orb.detectAndCompute(g_ref, None)
    nokta_kare, tanim_kare = orb.detectAndCompute(g_kare, None)

    eslesmeler = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(tanim_kare, tanim_ref, k=2)
    iyi = [a for a, b in eslesmeler if a.distance < 0.75 * b.distance]   # oran testi

    kaynak = np.float32([nokta_kare[e.queryIdx].pt for e in iyi])
    hedef = np.float32([nokta_ref[e.trainIdx].pt for e in iyi])
    H, inlier = cv2.findHomography(kaynak, hedef, cv2.RANSAC, RANSAC_ESIK_PX)
    return H, int(inlier.sum()), len(iyi)


for aci in ACILAR:
    rgb_yollari = sorted(KLASORLER[aci].glob("rgb_*.png"))
    hedef = CIKTI / okunur_ad(aci)
    hedef.mkdir(parents=True, exist_ok=True)

    referans_rgb = None
    depthler, once, sonra = [], [], []
    for rgb_yolu in rgb_yollari:
        depth_yolu = DEPTH_GIRDI / okunur_ad(aci) / rgb_yolu.name.replace("rgb_", "depth_hizali_")
        rgb = resim_oku(rgb_yolu)
        depth = resim_oku(depth_yolu, cv2.IMREAD_UNCHANGED)
        h, w = depth.shape

        if referans_rgb is None:                     # 1. kare = referans
            referans_rgb = rgb
            depthler.append(depth)
            rgbler = [rgb.astype(np.float32)]
            print(f"{okunur_ad(aci)} ({aci}): referans = {rgb_yolu.name}")
            continue

        H, inlier, toplam = kare_hizala(referans_rgb, rgb)
        merkez = H @ np.array([w / 2, h / 2, 1.0])
        kayma = merkez[:2] / merkez[2] - [w / 2, h / 2]

        # Aynı dönüşümü RGB'ye ve depth'e uygula.
        # Depth'te INTER_NEAREST: iki farklı mesafeyi karıştırıp sahte değer üretmesin.
        rgb_oturmus = cv2.warpPerspective(rgb, H, (w, h))
        depth_oturmus = cv2.warpPerspective(depth, H, (w, h), flags=cv2.INTER_NEAREST)
        depthler.append(depth_oturmus)
        rgbler.append(rgb_oturmus.astype(np.float32))      # renk de 5 karenin ortalaması olacak (gürültü azalır)

        # Kontrol: referansla gri ton farkı, hizalama öncesi ve sonrası
        gri_ref = cv2.cvtColor(referans_rgb, cv2.COLOR_BGR2GRAY)
        once.append(cv2.absdiff(gri_ref, cv2.cvtColor(rgb, cv2.COLOR_BGR2GRAY)))
        sonra.append(cv2.absdiff(gri_ref, cv2.cvtColor(rgb_oturmus, cv2.COLOR_BGR2GRAY)))
        print(f"   {rgb_yolu.name}: kayma ≈ ({kayma[0]:+.1f}, {kayma[1]:+.1f}) px, "
              f"eşleşme {inlier}/{toplam}, fark {once[-1].mean():.1f} -> {sonra[-1].mean():.1f}")

    # ---- Medyan: her piksel için, 0 olmayan değerlerin ortancası ----
    yigin = np.stack(depthler).astype(np.float32)        # (kare sayısı, yükseklik, genişlik)
    yigin[yigin == 0] = np.nan                            # 0 = bilinmiyor -> hesaba katma
    gecerli_sayisi = np.sum(~np.isnan(yigin), axis=0)
    medyan = np.nanmedian(yigin, axis=0)
    medyan[gecerli_sayisi < EN_AZ_GECERLI] = 0           # yeterli veri yoksa bilinmiyor say
    depth_medyan = np.nan_to_num(medyan).round().astype(np.uint16)

    # Renk: hizalanmış karelerin ORTALAMASI (gürültü ~yarıya iner). Siyah kenarlar (warp dışı) için ilk kare kullanılır.
    yigin_rgb = np.stack(rgbler)
    bos = (yigin_rgb.sum(axis=3) == 0)                       # warpPerspective'in görüntü dışı bıraktığı pikseller
    yigin_rgb[bos] = np.nan
    rgb_ort = np.nanmean(yigin_rgb, axis=0)
    rgb_ort = np.where(np.isnan(rgb_ort), referans_rgb, rgb_ort).round().astype(np.uint8)
    resim_yaz(hedef / "rgb.png", rgb_ort)
    resim_yaz(hedef / "rgb_ilk_kare.png", referans_rgb)
    resim_yaz(hedef / "depth_medyan.png", depth_medyan)
    resim_yaz(hedef / "kontrol.jpg", kontrol_goruntusu(referans_rgb, depth_medyan))
    if once:
        resim_yaz(hedef / "once_sonra.jpg",
                  np.hstack([np.mean(once, axis=0), np.mean(sonra, axis=0)]).astype(np.uint8) * 3)
    print(f"   -> {len(depthler)} kare birleştirildi, "
          f"geçerli piksel: %{100 * (depth_medyan > 0).mean():.1f}")

print(f"✅ Bitti -> {CIKTI}")
