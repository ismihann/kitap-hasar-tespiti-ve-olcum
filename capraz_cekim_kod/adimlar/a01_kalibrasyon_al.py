"""
a01_kalibrasyon_al.py
Azure Kinect'in fabrika kalibrasyonunu okuyup dosyaya kaydeder.
Kamera, çekimlerdeki ayarlarla AYNI modda açılmalı (720p veya 1440p + NFOV_UNBINNED).
Her çözünürlük için bir kere çalıştırmak yeterli.

  python a01_kalibrasyon_al.py                 -> 720p  : veri/kalibrasyon.json, veri/kalibrasyon_ham.json  (v1, eskisi gibi)
  python a01_kalibrasyon_al.py --cozunurluk 1440 -> 1440p: veri/kalibrasyon_1440p.json, veri/kalibrasyon_ham_1440p.json
                                                   (capraz_cek4.py çekimleri; 720p dosyalarına dokunmaz)
"""
import argparse
import os
import json
from pathlib import Path

# Azure Kinect SDK DLL yolu (capraz_cek.py'deki ile aynı)
sdk_path = r"C:\Program Files\Azure Kinect SDK v1.4.0\sdk\windows-desktop\amd64\release\bin"
if os.path.exists(sdk_path):
    os.add_dll_directory(sdk_path)

from pyk4a import PyK4A, Config, ColorResolution, DepthMode, CalibrationType

# Kayıt yeri: capraz_cekim_kod/veri/
VERI_KLASORU = Path(__file__).resolve().parent.parent / "veri"
VERI_KLASORU.mkdir(exist_ok=True)

# Hangi çözünürlük?
COZUNURLUKLER = {
    "720": (ColorResolution.RES_720P, "720P", ""),            # (pyk4a ayarı, yazı, dosya eki)
    "1440": (ColorResolution.RES_1440P, "1440P", "_1440p"),
}
parser = argparse.ArgumentParser()
parser.add_argument("--cozunurluk", choices=COZUNURLUKLER.keys(), default="720")
RENK_AYARI, RENK_YAZI, EK = COZUNURLUKLER[parser.parse_args().cozunurluk]
print(f"Renk çözünürlüğü: {RENK_YAZI}")

# Çekimlerdeki ayarların aynısı
k4a = PyK4A(config=Config(
    color_resolution=RENK_AYARI,
    depth_mode=DepthMode.NFOV_UNBINNED,
    synchronized_images_only=True,
))
k4a.start()

try:
    kal = k4a.calibration

    # 1) Ham kalibrasyon: cihazın verdiği tam bilgi.
    #    Hizalama adımında kamera takılı olmadan bunu yeniden yükleyeceğiz.
    (VERI_KLASORU / f"kalibrasyon_ham{EK}.json").write_text(k4a.calibration_raw, encoding="utf-8")

    # 2) Okunabilir özet: derste konuştuğumuz parametreler
    def kamera_bilgisi(tip):
        K = kal.get_camera_matrix(tip)              # 3x3 K matrisi
        bozulma = kal.get_distortion_coefficients(tip)
        return {
            "fx": float(K[0, 0]), "fy": float(K[1, 1]),
            "cx": float(K[0, 2]), "cy": float(K[1, 2]),
            "bozulma_katsayilari": [float(x) for x in bozulma],
        }

    ozet = {
        "mod": {"renk": RENK_YAZI, "derinlik": "NFOV_UNBINNED"},
        "rgb": kamera_bilgisi(CalibrationType.COLOR),
        "depth": kamera_bilgisi(CalibrationType.DEPTH),
    }

    # İki kamera arası R ve t (depth -> rgb)
    try:
        R, t = kal.get_extrinsic_parameters(CalibrationType.DEPTH, CalibrationType.COLOR)
        ozet["depth_to_rgb"] = {
            "R": [[float(v) for v in satir] for satir in R],
            "t_mm": [float(v)*1000 for v in t.flatten()],
        }
    except AttributeError:
        print("Not: Bu pyk4a sürümünde R,t ayrıca okunamadı; ham dosyada zaten var.")

    (VERI_KLASORU / f"kalibrasyon{EK}.json").write_text(
        json.dumps(ozet, indent=2, ensure_ascii=False), encoding="utf-8")

    print("Kaydedildi:", VERI_KLASORU / f"kalibrasyon{EK}.json")
    print(json.dumps(ozet, indent=2, ensure_ascii=False))

finally:
    k4a.stop()
    print("Kamera kapatıldı.")
    