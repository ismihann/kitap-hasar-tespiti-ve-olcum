"""
a02_kalibrasyon_hizalama.py
Depth görüntülerini, kalibrasyon dosyasını kullanarak RGB görüntüsüne hizalar.
Kamera takılı olmasına gerek yok.
Girdi : vision/<girdi_klasoru>/aciXX_.../depth_raw_*.png  (ayarlar.yaml: girdi_klasoru, varsayılan capraz_gruplu)
Çıktı : capraz_cekim_kod/ciktilar/kalibrasyon_hizali/aciXX_.../depth_hizali_*.png
        capraz_cekim_kod/ciktilar/kalibrasyon_hizali/kontrol/aciXX_....jpg
"""
import os
import sys
from pathlib import Path

# capraz_cekim_kod klasörünü Python'un arama yoluna ekle (araclar'ı bulabilsin diye)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from araclar.dosya import resim_oku, resim_yaz

sdk_path = r"C:\Program Files\Azure Kinect SDK v1.4.0\sdk\windows-desktop\amd64\release\bin"
if os.path.exists(sdk_path):
    os.add_dll_directory(sdk_path)

import cv2
import numpy as np
from pyk4a import Calibration, ColorResolution, DepthMode
from pyk4a.transformation import depth_image_to_color_camera
import yaml

# ---- Yollar ----
KOD_KLASORU = Path(__file__).resolve().parent.parent          # capraz_cekim_kod
PROJE_KOKU = KOD_KLASORU.parent                                # goruntu_isleme
ayarlar = yaml.safe_load((KOD_KLASORU / "ayarlar.yaml").read_text(encoding="utf-8")) or {}
from araclar.grup import GIRDI as GRUP_GIRDI, CIKTILAR, ACILAR as GRUP_ACILAR, kose_isimleri, okunur_ad, COZUNURLUK, KALIBRASYON_HAM
GIRDI = GRUP_GIRDI                                             # açı grubunun girdisi (ayarlar.yaml gruplar)
ACILAR = GRUP_ACILAR
CIKTI = CIKTILAR / "kalibrasyon_hizali"
KONTROL = CIKTI / "kontrol"
KONTROL.mkdir(parents=True, exist_ok=True)

# ---- Kalibrasyonu dosyadan yükle ----
# Çözünürlük grubun ayarından (araclar/grup.py): v1 720p, v2 (capraz_cek4) 1440p.
RENK_COZUNURLUGU = {720: ColorResolution.RES_720P, 1440: ColorResolution.RES_1440P}[COZUNURLUK]
ham = KALIBRASYON_HAM.read_text(encoding="utf-8")
kal = Calibration.from_raw(ham, DepthMode.NFOV_UNBINNED, RENK_COZUNURLUGU)
print(f"Kalibrasyon: {KALIBRASYON_HAM.name} ({COZUNURLUK}p)")


def kontrol_goruntusu(rgb, depth_hizali):
    """Hizalanmış depth'i renklendirip RGB'nin üstüne yarı saydam bindirir."""
    gecerli = depth_hizali > 0                                  # 0 = bilinmiyor
    alt, ust = np.percentile(depth_hizali[gecerli], [2, 98])    # renk aralığı
    normal = np.clip((depth_hizali - alt) / (ust - alt) * 255, 0, 255).astype(np.uint8)
    renkli = cv2.applyColorMap(normal, cv2.COLORMAP_TURBO)
    sonuc = rgb.copy()
    sonuc[gecerli] = (0.5 * rgb[gecerli] + 0.5 * renkli[gecerli]).astype(np.uint8)
    return sonuc


toplam = 0
# Alt klasörlerde de ara (ör. capraz_cekim2/aci_1/aci14_beyaz): depth_raw dosyası olan her klasör bir çekimdir
for aci_klasoru in sorted({p.parent for p in GIRDI.rglob("depth_raw_*.png")}, key=lambda p: p.name):
    if ACILAR and aci_klasoru.name not in ACILAR:
        continue
    hedef = CIKTI / okunur_ad(aci_klasoru.name)
    hedef.mkdir(parents=True, exist_ok=True)

    for depth_yolu in sorted(aci_klasoru.glob("depth_raw_*.png")):
        # depth_raw_001_1795182632.png  ->  rgb_001_1795182632.png
        rgb_yolu = aci_klasoru / depth_yolu.name.replace("depth_raw_", "rgb_")

        depth = resim_oku(depth_yolu, cv2.IMREAD_UNCHANGED)   # 640x576, uint16, mm
        rgb = resim_oku(rgb_yolu)                              # 720x1280x3 (v1) / 1440x2560x3 (v2)

        # Asıl iş: depth -> RGB hizalama (dersteki 5 adımlı zincir)
        depth_hizali = depth_image_to_color_camera(depth, kal, thread_safe=True)

        # Boyut kontrolü: hizalanmış depth RGB ile aynı boyutta olmalı
        assert depth_hizali.shape == rgb.shape[:2], (
            f"{rgb_yolu.name}: hizalı depth {depth_hizali.shape}, RGB {rgb.shape[:2]} -> "
            f"grubun 'cozunurluk' ayarı ({COZUNURLUK}) çekimle uyuşmuyor olabilir")

        cikti_adi = depth_yolu.name.replace("depth_raw_", "depth_hizali_")
        resim_yaz(hedef / cikti_adi, depth_hizali)             # 16-bit PNG
        toplam += 1

        # Her açının ilk karesi için kontrol görüntüsü
        if "_001_" in depth_yolu.name:
            resim_yaz(KONTROL / f"{okunur_ad(aci_klasoru.name)}.jpg",
                      kontrol_goruntusu(rgb, depth_hizali))

    print(f"{okunur_ad(aci_klasoru.name)} ({aci_klasoru.name}): tamam")

print(f"✅ {toplam} depth görüntüsü hizalandı -> {CIKTI}")
