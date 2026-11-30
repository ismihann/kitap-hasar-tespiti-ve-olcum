"""
araclar/gorsel.py
Kontrol amaçlı görselleştirme yardımcıları.
"""
import cv2
import numpy as np


def depth_renklendir(depth):
    """mm cinsinden depth'i renkli görüntüye çevirir (0 = siyah)."""
    gecerli = depth > 0
    alt, ust = np.percentile(depth[gecerli], [2, 98])
    normal = np.clip((depth.astype(np.float32) - alt) / (ust - alt) * 255, 0, 255).astype(np.uint8)
    renkli = cv2.applyColorMap(normal, cv2.COLORMAP_TURBO)
    renkli[~gecerli] = 0
    return renkli


def kontrol_goruntusu(rgb, depth):
    """Depth'i renklendirip RGB'nin üstüne yarı saydam bindirir."""
    gecerli = depth > 0
    renkli = depth_renklendir(depth)
    sonuc = rgb.copy()
    sonuc[gecerli] = (0.5 * rgb[gecerli] + 0.5 * renkli[gecerli]).astype(np.uint8)
    return sonuc
