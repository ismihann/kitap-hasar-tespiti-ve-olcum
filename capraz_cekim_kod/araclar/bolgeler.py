"""
Kapağı bölgelere ayırır: 4 köşe + 4 kenar + orta.
Bölge genişliği mm cinsinden; perspektif hesaba katılır (çünkü kapak düzleminde ölçülür).

Köşe ve kenar numaraları:
  koseler_piksel sırası K0, K1, K2, K3  (a05'in bulduğu sıra)
  kenar_0 = K0-K1 arası, kenar_1 = K1-K2, kenar_2 = K2-K3, kenar_3 = K3-K0
  kose_i  = K_i köşesi (kendisine değen iki kenarın birleştiği yer)
"""
import cv2
import numpy as np

from araclar.geometri import isin_duzlem_kesisimi


def bolgeleri_ayir(kitap, genislik_mm=40.0):
    kapak = kitap["kapak_maske"] > 0
    K = np.asarray(kitap["koseler_3d"], dtype=float)          # (4, 3) köşeler, mm

    # 1) Kapaktaki her pikselin kapak düzlemi üzerindeki 3D yeri (mm)
    ys, xs = np.nonzero(kapak)
    pikseller = np.column_stack([xs, ys]).astype(np.float64)
    noktalar = isin_duzlem_kesisimi(pikseller, kitap["kamera"],
                                    np.asarray(kitap["kapak_normal"]), np.asarray(kitap["kapak_merkez"]))

    # 2) Her pikselin 4 kenar çizgisine uzaklığı (mm)
    uzaklik = np.zeros((len(noktalar), 4))
    for j in range(4):
        a, b = K[j], K[(j + 1) % 4]
        yon = (b - a) / np.linalg.norm(b - a)
        fark = noktalar - a
        dik = fark - np.outer(fark @ yon, yon)                 # kenar çizgisine dik bileşen
        uzaklik[:, j] = np.linalg.norm(dik, axis=1)

    # 3) Hangi kenarlara yakın? (genislik_mm içinde)
    yakin = uzaklik < genislik_mm

    # 4) Bölge maskelerini doldur
    bolgeler = {}
    for i in range(4):
        onceki = (i - 1) % 4                                   # K_i'ye değen kenarlar: kenar_(i-1) ve kenar_i
        kose = yakin[:, onceki] & yakin[:, i]
        bolgeler[f"kose_{i}"] = kose
    for j in range(4):
        kenar = yakin[:, j] & (yakin.sum(axis=1) == 1)          # sadece bu kenara yakın
        bolgeler[f"kenar_{j}"] = kenar
    bolgeler["orta"] = ~yakin.any(axis=1)

    # 5) Tek boyutlu listeleri görüntü boyutunda maskelere çevir
    maskeler = {}
    for ad, secim in bolgeler.items():
        m = np.zeros(kapak.shape, dtype=bool)
        m[ys[secim], xs[secim]] = True
        maskeler[ad] = m
    return maskeler


RENKLER = {"kose": (0, 0, 255), "kenar": (0, 200, 255), "orta": (0, 200, 0)}


def bolgeleri_ciz(rgb, bolgeler, koseler_piksel):
    """Kontrol görüntüsü: köşeler kırmızı, kenarlar sarı, orta yeşil; numaralar yazılı."""
    sonuc = rgb.copy()
    for ad, m in bolgeler.items():
        renk = np.array(RENKLER[ad.split("_")[0]], dtype=np.float32)
        sonuc[m] = (0.5 * sonuc[m] + 0.5 * renk).astype(np.uint8)
        ys, xs = np.nonzero(m)
        if len(xs):
            cv2.putText(sonuc, ad, (int(xs.mean()) - 30, int(ys.mean())), cv2.FONT_HERSHEY_SIMPLEX,
                        0.5, (255, 255, 255), 2)
    for i, (x, y) in enumerate(np.asarray(koseler_piksel, dtype=int)):
        cv2.putText(sonuc, f"K{i}", (x + 5, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 255), 2)
    return sonuc
