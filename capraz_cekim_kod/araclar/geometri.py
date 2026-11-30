"""
araclar/geometri.py
Kamera geometrisi ve 3D hesap yardımcıları.
"""
import cv2
import numpy as np


def piksel_isinlari(kamera, genislik, yukseklik):
    """
    Her piksel için lens bozulması DÜZELTİLMİŞ normalize koordinatları (x_n, y_n) hesaplar.
    3D nokta = (x_n * Z, y_n * Z, Z). Bir kere hesaplanıp tüm görüntülerde kullanılabilir.
    'kamera': kalibrasyon.json içindeki "rgb" sözlüğü.
    """
    K = np.array([[kamera["fx"], 0, kamera["cx"]],
                  [0, kamera["fy"], kamera["cy"]],
                  [0, 0, 1]], dtype=np.float64)
    bozulma = np.array(kamera["bozulma_katsayilari"], dtype=np.float64)
    u, v = np.meshgrid(np.arange(genislik), np.arange(yukseklik))
    pikseller = np.stack([u, v], axis=-1).reshape(-1, 1, 2).astype(np.float32)
    duz = cv2.undistortPoints(pikseller, K, bozulma)          # bükülmüş -> düz
    duz = duz.reshape(yukseklik, genislik, 2)
    return duz[..., 0], duz[..., 1]


def nokta_bulutu(depth, isinlar):
    """Depth (mm) -> her piksel için 3D nokta (H, W, 3), mm. depth=0 olanlar (0,0,0) olur."""
    x_n, y_n = isinlar
    Z = depth.astype(np.float64)
    return np.dstack([x_n * Z, y_n * Z, Z])


def ransac_duzlem(noktalar, esik_mm=5.0, deneme=300, tohum=0):
    """
    Noktalara RANSAC ile düzlem uydurur.
    Döndürür: normal (birim, kameraya doğru), merkez (düzlem üstünde bir nokta), uyan_maskesi
    """
    rng = np.random.default_rng(tohum)
    en_iyi_sayi, en_iyi = 0, None
    for _ in range(deneme):
        a, b, c = noktalar[rng.choice(len(noktalar), 3, replace=False)]
        normal = np.cross(b - a, c - a)                 # 3 noktadan düzlemin normali
        uzunluk = np.linalg.norm(normal)
        if uzunluk < 1e-9:                              # 3 nokta aynı doğru üzerinde
            continue
        normal /= uzunluk
        sayi = np.count_nonzero(np.abs((noktalar - a) @ normal) < esik_mm)   # oylama
        if sayi > en_iyi_sayi:
            en_iyi_sayi, en_iyi = sayi, (normal, a)

    # Hassaslaştırma: kazanan düzleme oy veren tüm noktalarla düzlem uydur (SVD)
    normal, a = en_iyi
    uyan = np.abs((noktalar - a) @ normal) < esik_mm
    merkez = noktalar[uyan].mean(axis=0)
    normal = np.linalg.svd(noktalar[uyan] - merkez, full_matrices=False)[2][2]
    if normal @ merkez > 0:                             # normal kameraya (yukarı) baksın
        normal = -normal
    uyan = np.abs((noktalar - merkez) @ normal) < esik_mm
    return normal, merkez, uyan


def duzleme_yukseklik(noktalar, normal, merkez):
    """Her noktanın düzleme dik, işaretli uzaklığı (mm). Artı = düzlemin üstü."""
    return (noktalar - merkez) @ normal


def pikselleri_duzelt(pikseller, kamera):
    """Birkaç pikseli (N, 2) lens bozulmasına göre düzeltip normalize koordinata (N, 2) çevirir."""
    K = np.array([[kamera["fx"], 0, kamera["cx"]],
                  [0, kamera["fy"], kamera["cy"]],
                  [0, 0, 1]], dtype=np.float64)
    bozulma = np.array(kamera["bozulma_katsayilari"], dtype=np.float64)
    p = np.asarray(pikseller, dtype=np.float64).reshape(-1, 1, 2)
    return cv2.undistortPoints(p, K, bozulma).reshape(-1, 2)


def isin_duzlem_kesisimi(pikseller, kamera, normal, merkez):
    """
    Kameradan her pikselin içinden geçen ışını düzlemle kesiştirir -> 3D noktalar (N, 3), mm.
    Işın: P = s * (x_n, y_n, 1).  Düzlem: normal · (P - merkez) = 0  ->  s = (normal·merkez) / (normal·yön)
    """
    duz = pikselleri_duzelt(pikseller, kamera)
    yon = np.column_stack([duz, np.ones(len(duz))])          # her pikselin ışın yönü
    s = (normal @ merkez) / (yon @ normal)
    return yon * s[:, None]
