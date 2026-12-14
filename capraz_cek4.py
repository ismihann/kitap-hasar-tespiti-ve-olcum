"""
capraz_cek4.py
Azure Kinect ile FARKLI AÇILARDAN çekim, YÜKSEK ÇÖZÜNÜRLÜK (1440p).  (4 Aralık; capraz_cek3.py'den türetildi)

capraz_cek3.py'den TEK FARK: RGB 1280x720 yerine 2560x1440 (1440p) çekilir.
  - Kaydedilen rgb_*.png dosyaları tam 2560x1440'tır (her kenarda 2 kat piksel -> 1 px ~ yarı mm).
  - Ekranda RGB penceresi sadece GÖSTERMEK için küçültülür (EKRAN_GENISLIK); kayıt küçültülmez.
  - Derinlik aynı kalır (NFOV 640x576), açı ölçümü değişmedi.
  - Kayıt yeri: vision/capraz_cekim4/   (olcum.json içine "rgb_cozunurluk" da yazılır)

Açı elle ayarlanmaz: kamerayı kabaca koyarsın, ekranda ölçülen açıya bakıp biraz kaldırır/indirirsin.

AÇI NASIL ÖLÇÜLÜYOR
  Derinlik penceresinde seçili noktanın (varsayılan: orta, tıklayarak kitabın ortasını seç) çevresindeki
  derinlik noktalarından bir düzlem (kitap kapağı) uydurulur (RANSAC). Kameradan o noktaya giden ışın ile
  kapağın dik doğrultusu (normali) arasındaki açı = GÖRÜŞ AÇISI.
     0°  = kamera tam tepeden bakıyor
     58° = şimdiye kadarki çekimler (aci14-31)
     90° = kamera masaya paralel
  Aynı şey: cos(açı) = kameranın kapaktan yüksekliği / kameranın noktaya uzaklığı.
  Ekranda parantez içinde "masadan" açı da yazar (= 90 - görüş açısı), karışmasın diye.

Tuşlar:
  1 / 2 / 3 : kitap seç (beyaz / mor / turkuaz)
  a         : (isteğe bağlı) hedef açı göster (yok -> 45 -> 50 -> 58 -> 65 -> 70); kullanmasan da olur
  t         : kitap ters mi (alt kapak üstte)  -> sadece bilgi dosyasına yazılır
  sol tık   : derinlik penceresinde açının ölçüleceği nokta (kitabın ortasına tıkla)
  s         : 5 kare kaydet -> vision/capraz_cekim4/aciNN_kitap/  (+ olcum.json, içinde ölçülen açı)
  q         : çıkış
"""
import json
import os
import re
import time
from pathlib import Path

# Azure Kinect SDK v1.4.0 DLL yolu
sdk_path = r"C:\Program Files\Azure Kinect SDK v1.4.0\sdk\windows-desktop\amd64\release\bin"
if os.path.exists(sdk_path):
    os.add_dll_directory(sdk_path)

import cv2
import numpy as np
from pyk4a import PyK4A, Config, ColorResolution, DepthMode, FPS

# ---- Ayarlar ----
PROJE_KOKU = Path(__file__).resolve().parent            # goruntu_isleme
KAYIT = PROJE_KOKU / "vision" / "capraz_cekim4"
ESKI = [PROJE_KOKU / "vision" / d for d in ("capraz_gruplu", "capraz_cekim2", "capraz_cekim3")]  # numara çakışmasın
RGB_COZUNURLUK = ColorResolution.RES_1440P                # 2560x1440 (capraz_cek3: RES_720P)
                                                         # gri bant hâlâ çok gelirse: ColorResolution.RES_1080P (1920x1080)
KAMERA_FPS = FPS.FPS_5                                   # saniyede 5 kare: USB'den az veri + az güç.
                                                         # (Type-C kablo, ayrı adaptör yok; 30 fps'te gri bantlı bozuk kareler geldi)
POZLAMA_US = None            # elle pozlama (mikrosaniye). 50 Hz lambada bant olmasın diye 10 ms'nin katı: 10000 / 20000 / 30000.
                            # Görüntü karanlıksa 30000, çok parlaksa 10000 yap. None = otomatik (capraz_cek3 gibi).
EKRAN_GENISLIK = 1280                                    # RGB penceresi ekranda bu genişliğe küçültülür (sadece gösterim)
KARE_SAYISI = 5
EN_YAKIN_MM = 500                                        # bunun altı: uyarı (Kinect NFOV güvenilmez)
GORUNTU_ARALIGI = (300, 1500)                            # derinlik renklendirme aralığı (mm)
KITAPLAR = {ord("1"): "beyaz", ord("2"): "mor", ord("3"): "turkuaz"}
HEDEFLER = [None, 45, 50, 58, 65, 70]                    # 'a' ile sırayla; başta hedef YOK
TOLERANS = 2.0                                           # derece; hedefe bu kadar yakınsa yeşil
YAMA_YARI = 20                                           # px; düzlem uydurulan bölgenin yarı genişliği
RANSAC_TUR = 100
RANSAC_ESIK_MM = 4.0
# Kalibrasyon okunamazsa derinlik kamerası iç parametreleri (bu kameranın a01 değerleri)
YEDEK_K = (504.06, 504.11, 325.19, 329.95)               # fx, fy, cx, cy

KAYIT.mkdir(parents=True, exist_ok=True)


def resim_yaz(yol, goruntu):
    """Türkçe karakterli yollarda da çalışan imwrite (16-bit depth dahil)."""
    basarili, veri = cv2.imencode(".png", goruntu)
    if not basarili:
        raise IOError(f"Görüntü kodlanamadı: {yol}")
    veri.tofile(str(yol))


def bozuk_kare(rgb, en_az_satir=4):
    """USB'de veri kaybolursa kameranın sıkıştırılmış (MJPEG) karesi eksik çözülür:
    eksik kısım boydan boya düz gri (128,128,128) satır olur. Böyle kare kaydedilmez."""
    kucuk = rgb[::4, ::4].astype(np.int16)
    duz = (kucuk.std(axis=(1, 2)) < 1.0) & (np.abs(kucuk.mean(axis=(1, 2)) - 128) < 2)
    return int(duz.sum()) >= max(1, en_az_satir // 4)


def siradaki_numara():
    """capraz_gruplu, capraz_cekim2, capraz_cekim3 ve capraz_cekim4'teki en büyük aciNN numarasının bir fazlası."""
    numaralar = [0]
    for klasor in ESKI + [KAYIT]:
        if klasor.exists():
            for p in klasor.rglob("aci*"):
                m = re.match(r"aci(\d+)", p.name)
                if m:
                    numaralar.append(int(m.group(1)))
    return max(numaralar) + 1


def orta_medyan(depth, yari=20):
    h, w = depth.shape
    parca = depth[h // 2 - yari:h // 2 + yari, w // 2 - yari:w // 2 + yari]
    gecerli = parca[parca > 0]
    return int(np.median(gecerli)) if gecerli.size else 0


def aci_olc(depth, nokta, K, rng=np.random.default_rng(0)):
    """Noktanın çevresine düzlem uydurur. Dönüş: (görüş açısı °, yükseklik mm, uzaklık mm) ya da None."""
    fx, fy, cx, cy = K
    u0, v0 = nokta
    h, w = depth.shape
    x1, x2 = max(0, u0 - YAMA_YARI), min(w, u0 + YAMA_YARI + 1)
    y1, y2 = max(0, v0 - YAMA_YARI), min(h, v0 + YAMA_YARI + 1)
    z = depth[y1:y2, x1:x2].astype(np.float64)
    vv, uu = np.mgrid[y1:y2, x1:x2]
    m = z > 0
    if m.sum() < 150:
        return None
    z, uu, vv = z[m], uu[m], vv[m]
    P = np.stack([(uu - cx) * z / fx, (vv - cy) * z / fy, z], axis=1)

    en_iyi = None
    for _ in range(RANSAC_TUR):
        a, b, c = P[rng.choice(len(P), 3, replace=False)]
        n = np.cross(b - a, c - a)
        uz = np.linalg.norm(n)
        if uz < 1e-6:
            continue
        n /= uz
        ic = np.abs((P - a) @ n) < RANSAC_ESIK_MM
        if en_iyi is None or ic.sum() > en_iyi.sum():
            en_iyi = ic
    if en_iyi is None or en_iyi.sum() < 0.5 * len(P):
        return None                                      # bölgede tek düzlem yok (kenara denk geldi)

    Q = P[en_iyi]
    merkez = Q.mean(axis=0)
    n = np.linalg.svd(Q - merkez)[2][-1]                 # en küçük tekil vektör = normal
    yukseklik = abs(float(n @ merkez))                   # kameranın düzleme uzaklığı
    isin = np.array([(u0 - cx) / fx, (v0 - cy) / fy, 1.0])
    isin /= np.linalg.norm(isin)
    cos_a = abs(float(n @ isin))
    if cos_a < 1e-3:
        return None
    return float(np.degrees(np.arccos(min(1.0, cos_a)))), yukseklik, yukseklik / cos_a


def yaz(goruntu, metin, konum, renk, olcek=0.7):
    cv2.putText(goruntu, metin, konum, cv2.FONT_HERSHEY_SIMPLEX, olcek, (0, 0, 0), 4)
    cv2.putText(goruntu, metin, konum, cv2.FONT_HERSHEY_SIMPLEX, olcek, renk, 2)


def mesafe_rengi(mm):
    if mm == 0:
        return (0, 255, 255)
    return (0, 0, 255) if mm < EN_YAKIN_MM else (0, 255, 0)


def yon_bilgisi(aci, hedef):
    """Hedefe göre ne yapılmalı. Görüş açısı büyükse kamera daha yatık -> kaldır (daha tepeden bak)."""
    if hedef is None or aci is None:
        return "", (255, 255, 255)
    fark = aci - hedef
    if abs(fark) <= TOLERANS:
        return f"hedef {hedef}: TAMAM ({fark:+.1f})", (0, 255, 0)
    if fark > 0:
        return f"hedef {hedef}: {fark:.1f} derece fazla -> kamerayi KALDIR / daha tepeden bak", (0, 165, 255)
    return f"hedef {hedef}: {-fark:.1f} derece az -> kamerayi INDIR / daha yandan bak", (0, 165, 255)


tiklanan = {"nokta": None}


def fare(olay, x, y, bayrak, param):
    if olay == cv2.EVENT_LBUTTONDOWN:
        tiklanan["nokta"] = (x, y)


k4a = PyK4A(
    device_id=0,
    config=Config(
        color_resolution=RGB_COZUNURLUK,
        depth_mode=DepthMode.NFOV_UNBINNED,
        camera_fps=KAMERA_FPS,
        synchronized_images_only=True,
    ),
)
k4a.start()

# Türkiye'de şebeke 50 Hz. Kinect varsayılanı 60 Hz olabilir -> lamba ışığında ekranda
# boydan boya kayan gri/koyu bantlar çıkar. 1 = 50 Hz, 2 = 60 Hz.
try:
    k4a.powerline_frequency = 1
    print("Şebeke frekansı: 50 Hz (titreme bandı önleme)")
except Exception as e:
    print(f"Şebeke frekansı ayarlanamadı: {e}")
if POZLAMA_US is not None:
    try:
        k4a.exposure = POZLAMA_US          # otomatik pozlama kapanır, elle bu süre kullanılır
        print(f"Pozlama: elle {POZLAMA_US} us")
    except Exception as e:
        print(f"Pozlama ayarlanamadı: {e}")

try:
    from pyk4a import CalibrationType
    Km = k4a.calibration.get_camera_matrix(CalibrationType.DEPTH)
    K = (float(Km[0, 0]), float(Km[1, 1]), float(Km[0, 2]), float(Km[1, 2]))
    print(f"Derinlik kalibrasyonu kameradan okundu: fx={K[0]:.1f} fy={K[1]:.1f} cx={K[2]:.1f} cy={K[3]:.1f}")
except Exception as e:
    K = YEDEK_K
    print(f"Kalibrasyon okunamadı ({e}); yedek değerler kullanılıyor.")

kitap = "beyaz"
ters = False
hedef_sira = 0
numara = siradaki_numara()
aci_yumusak = None
print(f"Kayıt klasörü: {KAYIT}")
print(f"RGB çözünürlük: {RGB_COZUNURLUK.name} (kayıt tam boy, ekranda küçültülmüş)")
print("1/2/3: kitap | a: hedef açı | t: ters | sol tık: ölçüm noktası | s: kaydet | q: çıkış")

cv2.namedWindow("Azure Kinect - Derinlik")
cv2.setMouseCallback("Azure Kinect - Derinlik", fare)

try:
    while True:
        capture = k4a.get_capture()
        if capture.color is None or capture.depth is None:
            continue

        rgb = cv2.cvtColor(capture.color, cv2.COLOR_BGRA2BGR)
        depth = capture.depth                              # uint16, mm
        h, w = depth.shape
        nokta = tiklanan["nokta"] or (w // 2, h // 2)
        hedef = HEDEFLER[hedef_sira]

        # --- canlı açı ---
        olcum = aci_olc(depth, nokta, K)
        if olcum is not None:
            aci_yumusak = olcum[0] if aci_yumusak is None else 0.7 * aci_yumusak + 0.3 * olcum[0]

        # --- derinlik ekranı ---
        lo, hi = GORUNTU_ARALIGI
        olcekli = np.clip((depth.astype(np.float32) - lo) / (hi - lo) * 255, 0, 255).astype(np.uint8)
        depth_ekran = cv2.applyColorMap(olcekli, cv2.COLORMAP_JET)
        depth_ekran[depth == 0] = 0
        cv2.rectangle(depth_ekran, (nokta[0] - YAMA_YARI, nokta[1] - YAMA_YARI),
                      (nokta[0] + YAMA_YARI, nokta[1] + YAMA_YARI), (255, 255, 255), 1)
        orta = orta_medyan(depth)
        yaz(depth_ekran, f"orta: {orta} mm", (10, 30), mesafe_rengi(orta))
        nd = int(depth[nokta[1], nokta[0]])
        yaz(depth_ekran, f"nokta: {nd} mm", (10, 60), mesafe_rengi(nd))

        # --- RGB ekranı ---
        olcek_ekran = EKRAN_GENISLIK / rgb.shape[1]
        rgb_ekran = cv2.resize(rgb, None, fx=olcek_ekran, fy=olcek_ekran, interpolation=cv2.INTER_AREA)
        yaz(rgb_ekran, f"siradaki: aci{numara:02d}_{kitap}{'  (TERS)' if ters else ''}", (10, 30),
            (255, 255, 255), 0.8)
        if olcum is None or aci_yumusak is None:
            yaz(rgb_ekran, "aci olculemedi: derinlikte kitabin ortasina tikla", (10, 65), (0, 255, 255))
        else:
            _, yuk, uzk = olcum
            yaz(rgb_ekran, f"gorus acisi: {aci_yumusak:.1f} derece  (masadan {90 - aci_yumusak:.1f})",
                (10, 65), (255, 255, 255), 0.8)
            yaz(rgb_ekran, f"kamera kapaktan {yuk / 10:.1f} cm yukarida, {uzk / 10:.1f} cm uzakta",
                (10, 95), (255, 255, 255))
            metin, renk = yon_bilgisi(aci_yumusak, hedef)
            if metin:
                yaz(rgb_ekran, metin, (10, 125), renk)
        if bozuk_kare(rgb):
            yaz(rgb_ekran, "!! bozuk kare (gri bant) - USB", (10, 185), (0, 0, 255))
        if 0 < nd < EN_YAKIN_MM:
            yaz(rgb_ekran, "!! 500 mm'den yakin, kamerayi uzaklastir", (10, 155), (0, 0, 255))

        cv2.imshow("Azure Kinect - RGB", rgb_ekran)
        cv2.imshow("Azure Kinect - Derinlik", depth_ekran)

        key = cv2.waitKey(1) & 0xFF
        if key in KITAPLAR:
            kitap = KITAPLAR[key]
            print(f"Kitap: {kitap}")
        elif key == ord("t"):
            ters = not ters
            print(f"Ters: {'evet (alt kapak üstte)' if ters else 'hayır'}")
        elif key == ord("a"):
            hedef_sira = (hedef_sira + 1) % len(HEDEFLER)
            print(f"Hedef açı: {HEDEFLER[hedef_sira] or 'yok'}")

        elif key == ord("s"):
            alt = f"hedef_{hedef}" if hedef is not None else ""
            hedef_klasor = (KAYIT / alt if alt else KAYIT) / f"aci{numara:02d}_{kitap}"
            hedef_klasor.mkdir(parents=True, exist_ok=True)
            zaman = int(time.time())
            kaydedilen, acilar, yukseklikler, uzakliklar = 0, [], [], []
            atlanan = 0
            while kaydedilen < KARE_SAYISI:
                kare = k4a.get_capture()
                if kare.color is None or kare.depth is None:
                    continue
                k_rgb = cv2.cvtColor(kare.color, cv2.COLOR_BGRA2BGR)
                if bozuk_kare(k_rgb):
                    atlanan += 1
                    if atlanan > 50:
                        print("!! 50 bozuk kare üst üste: USB kablosunu/girişini kontrol et")
                        break
                    continue
                kaydedilen += 1
                k_depth = kare.depth
                k_olcekli = np.clip((k_depth.astype(np.float32) - lo) / (hi - lo) * 255, 0, 255).astype(np.uint8)
                resim_yaz(hedef_klasor / f"rgb_{kaydedilen:03d}_{zaman}.png", k_rgb)
                resim_yaz(hedef_klasor / f"depth_raw_{kaydedilen:03d}_{zaman}.png", k_depth)
                resim_yaz(hedef_klasor / f"depth_color_{kaydedilen:03d}_{zaman}.png",
                          cv2.applyColorMap(k_olcekli, cv2.COLORMAP_JET))
                o = aci_olc(k_depth, nokta, K)
                if o is not None:
                    acilar.append(o[0]); yukseklikler.append(o[1]); uzakliklar.append(o[2])

            bilgi = {
                "kitap": kitap,
                "rgb_cozunurluk": [int(k_rgb.shape[1]), int(k_rgb.shape[0])],
                "ters": ters,
                "hedef_aci": hedef,
                "gorus_acisi_derece": round(float(np.median(acilar)), 1) if acilar else None,
                "aci_oynama_derece": round(float(np.ptp(acilar)), 1) if len(acilar) > 1 else None,
                "kamera_yukseklik_mm": round(float(np.median(yukseklikler))) if yukseklikler else None,
                "kamera_uzaklik_mm": round(float(np.median(uzakliklar))) if uzakliklar else None,
                "olcum_noktasi_depth_px": list(map(int, nokta)),
                "orta_mm": orta,
                "zaman": zaman,
                "atlanan_bozuk_kare": atlanan,
            }
            (hedef_klasor / "olcum.json").write_text(json.dumps(bilgi, ensure_ascii=False, indent=2),
                                                     encoding="utf-8")
            aci_metin = f"{bilgi['gorus_acisi_derece']}°" if acilar else "ÖLÇÜLEMEDİ"
            uyari = "  !! 500 mm'DEN YAKIN" if 0 < nd < EN_YAKIN_MM else ""
            if atlanan:
                print(f"   ({atlanan} bozuk kare atlandı)")
            print(f"[{alt + '/' if alt else ''}aci{numara:02d}_{kitap}{' TERS' if ters else ''}] {KARE_SAYISI} kare kaydedildi, "
                  f"görüş açısı {aci_metin}{uyari}")
            numara += 1

        elif key == ord("q"):
            print("Çıkış yapılıyor...")
            break
finally:
    k4a.stop()
    cv2.destroyAllWindows()
