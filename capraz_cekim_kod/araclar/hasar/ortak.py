"""
Bütün hasar fonksiyonlarının ortak kullandığı yardımcılar.

'kitap' sözlüğünün içeriği (a06_hasar.py hazırlar):
  kitap["aci"]          : açı adı, ör. "aci01_beyaz"
  kitap["rgb"]          : renkli görüntü (720, 1280, 3)
  kitap["depth"]        : medyan depth, mm (720, 1280), 0 = bilinmiyor
  kitap["noktalar"]     : her pikselin 3D noktası, mm (720, 1280, 3)
  kitap["yukseklik"]    : masadan yükseklik, mm (720, 1280), NaN = bilinmiyor
  kitap["kitap_maske"]  : kitap (üst kapak + yan yüzler) = 255
  kitap["kapak_maske"]  : sadece üst kapak = 255
  kitap["masa_normal"], kitap["masa_merkez"]   : masa düzlemi
  kitap["kapak_normal"], kitap["kapak_merkez"] : a05'te bulunan kapak düzlemi
  kitap["koseler_piksel"] : üst kapağın 4 köşesi (4, 2), RGB pikseli
  kitap["koseler_3d"]     : aynı köşeler 3D'de (4, 3), mm
  kitap["kalinlik"]       : mm
  kitap["kamera"]         : RGB kamera kalibrasyonu
  kitap["bolgeler"]       : {"kose_0".."kose_3", "kenar_0".."kenar_3", "orta"} -> True/False maskeleri
"""


def sonuc(skor=None, birim="", detay="", harita=None, bolgeler=None):
    """
    Bütün hasar fonksiyonlarının ortak çıktı biçimi.
      skor     : kitabın genel skoru (genelde bölgelerin en büyüğü)
      bolgeler : {"kose_0": {"skor": ..., ...}, ...}  bölge bölge sonuç (yoksa None)
    """
    return {"skor": skor, "birim": birim, "detay": detay, "harita": harita, "bolgeler": bolgeler}


# ---------------------------------------------------------------------------------------------
# Ortak hesaplar
# ---------------------------------------------------------------------------------------------
import cv2
import numpy as np

from araclar.grup import ipx, alan


def bos_hesaba_katmadan_blur(harita, gecerli, kare):
    """Sadece geçerli pikselleri kullanarak komşu ortalaması (boş/güvenilmez pikseller ortalamaya girmez)."""
    deger = np.where(gecerli, harita, 0).astype(np.float32)
    agirlik = gecerli.astype(np.float32)
    toplam = cv2.blur(deger, (kare, kare))
    sayi = cv2.blur(agirlik, (kare, kare))
    return toplam / np.maximum(sayi, 1e-6)


def kenar_payini_olc(sapma, kapak_maske, gecerli, serit_px=ipx(3), en_az=ipx(6), en_fazla=ipx(20), guvenlik_px=ipx(3),
                     tolerans=1.3, en_az_fark_mm=0.1):
    """
    Kapağın kenarındaki bulanık şeridin genişliğini HER GÖRÜNTÜDE kendisi ölçer.

    1) Her pikselin "komşularından farkı" (yerel titreme) = sapma - bulanık(sapma)
    2) Kenardan içeri 3'er piksellik şeritler: 0-3, 3-6, 6-9, ...
    3) Her şeritte titremenin MEDYANI (kapağın tüm çevresi boyunca -> tek bir hasarlı köşe sonucu değiştirmez)
    4) İç kısmın (kenardan 40+ px) titremesi = normal seviye
    5) Titremenin normal seviyeye indiği ilk şerit + güvenlik payı = kenar payı
       ("normal seviyeye indi" = normalin 1.3 katından ya da normal + 0.1 mm'den küçük, hangisi büyükse)
       Bulunamazsa en_fazla (bu durumda görüntü kenarda çok bulanık demektir)
    Dönüş: (kenar payı px, şerit tablosu)
    (Piksel sayıları 720p için; 1440p'de ipx/alan ile 2 / 4 katı.)
    """
    kenara_uzaklik = cv2.distanceTransform(kapak_maske, cv2.DIST_L2, 5)
    fark = sapma - bos_hesaba_katmadan_blur(sapma, gecerli & (kenara_uzaklik >= ipx(3)), ipx(21))
    titreme = np.abs(fark)

    ic = gecerli & (kenara_uzaklik >= ipx(40))
    normal = float(np.median(titreme[ic]))

    sinir = max(tolerans * normal, normal + en_az_fark_mm)
    tablo = []
    pay = en_fazla
    for bas in range(0, en_fazla + 1, serit_px):
        serit = gecerli & (kenara_uzaklik >= bas) & (kenara_uzaklik < bas + serit_px)
        if serit.sum() < alan(50):
            continue
        deger = float(np.median(titreme[serit]))
        tablo.append((bas, deger))
        if deger <= sinir:
            pay = bas + guvenlik_px
            break
    pay = int(min(max(pay, en_az), en_fazla))
    return pay, {"normal_titreme_mm": normal, "sinir_mm": sinir, "seritler": tablo}
