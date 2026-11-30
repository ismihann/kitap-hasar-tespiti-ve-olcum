"""
araclar/dosya.py
Birden fazla adımın kullandığı dosya okuma/yazma yardımcıları.
"""
from pathlib import Path
import cv2
import numpy as np


def resim_oku(yol, bayrak=cv2.IMREAD_COLOR):
    """Türkçe karakterli yollarda da çalışan imread."""
    veri = np.fromfile(str(yol), dtype=np.uint8)     # dosyayı ham bayt olarak oku
    return cv2.imdecode(veri, bayrak)                 # baytları görüntüye çevir


def resim_yaz(yol, goruntu):
    """Türkçe karakterli yollarda da çalışan imwrite."""
    uzanti = Path(yol).suffix                         # ".png" veya ".jpg"
    basarili, veri = cv2.imencode(uzanti, goruntu)    # görüntüyü baytlara çevir
    if not basarili:
        raise IOError(f"Görüntü kodlanamadı: {yol}")
    veri.tofile(str(yol))                             # baytları dosyaya yaz
    