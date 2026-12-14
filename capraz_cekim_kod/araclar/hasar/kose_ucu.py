"""
Köşe ucu: köşe, olması gereken yere kadar uzanıyor mu?

Yöntem ("cetvel"):
  1) Köşenin iki yanındaki kenarların ORTA kısmına (sağlam kısım) birer düz çizgi (cetvel) uydur.
  2) İki cetvelin kesiştiği nokta = köşenin OLMASI GEREKEN yeri (P).
  3) P'den geçen açıortay boyunca renk profiline bak; kapak -> dışarısı geçişinin en dıştaki yeri = GERÇEK köşe ucu.
  4) P ile gerçek uç arasındaki mesafe (mm, kapak düzleminde) = köşe ucu eksikliği.
     Sağlam köşe ~0 mm; ezik / yuvarlanmış / kopuk köşe > 0 mm.

Köşenin ucu ATILMAZ: cetveller kenarın ortasından gelir, ölçüm tam uçta yapılır.
Not: kaplaması kalkmış ama kartonu yerinde duran uç "var" sayılır (o, yüzey fonksiyonunun işi).
"""
import cv2
import numpy as np

from araclar.kenar_cizgisi import kenar_noktalari, cetvel_uydur, paralel_cizgiyi_ayikla
from araclar.geometri import isin_duzlem_kesisimi
from araclar.hasar.ortak import sonuc
from araclar.grup import OLCEK, px, ipx, alan, gauss

ORTA_BAS, ORTA_SON = 0.15, 0.85   # cetvel, kenarın bu aralığındaki noktalardan uydurulur (uçlar hariç)
EN_AZ_YAN_PIKSEL = alan(3000)     # kose_kenar.py ile aynı: yan yüz görünüyor mu? (720p: 3000)
YAN_DERINLIK_PX = px(150)         # (720p: 150)
RENK_FARKI = 20.0                 # bu kadar Lab farkı = belirgin kenar (kenar_noktalari ile aynı)
TARAMA_IC, TARAMA_DIS = px(60), px(8)   # P'den içeri 60 px (~5 cm), dışarı 8 px taranır (720p; 1440p'de 120 / 16)
                                  # (30 Kasım: eskiden 15 px'ti; ~2 cm'den büyük kopmuş köşe aralığın dışında kalıp
                                  #  "ölçülemedi" sayılıyordu -> en bariz hasar kaçıyordu)
ADIM = px(0.5)                    # tarama adımı (px; 720p: 0.5)
EN_FAZLA_MM_PIKSEL = 1.3 / OLCEK  # köşede 1 px bundan fazla mm ediyorsa köşe çok uzak/yatık -> ölçülmez (kose_kenar ile aynı)


def _kesisim(c1, c2):
    (p1, v1), (p2, v2) = c1, c2
    A = np.column_stack([v1, -v2])
    if abs(np.linalg.det(A)) < 1e-6:
        return None
    t = np.linalg.solve(A, p2 - p1)
    return p1 + t[0] * v1


def _renk_oku(lab, noktalar):
    """Noktalardaki Lab değerleri (bilinear). Görüntü dışındaysa None."""
    x, y = noktalar[:, 0].astype(np.float32), noktalar[:, 1].astype(np.float32)
    h, w = lab.shape[:2]
    if x.min() < 0 or y.min() < 0 or x.max() > w - 2 or y.max() > h - 2:
        return None
    return cv2.remap(lab, x.reshape(1, -1), y.reshape(1, -1), cv2.INTER_LINEAR).reshape(-1, 3)


def kose_ucu(kitap):
    K = np.asarray(kitap["koseler_piksel"], dtype=float)
    merkez_2d = K.mean(axis=0)
    lab = cv2.cvtColor(gauss(kitap["rgb"], 3), cv2.COLOR_BGR2LAB).astype(np.float32)
    kapak_n, kapak_m = np.asarray(kitap["kapak_normal"]), np.asarray(kitap["kapak_merkez"])

    yan = (kitap["kitap_maske"] > 0) & (kitap["kapak_maske"] == 0)
    ys, xs = np.nonzero(yan)
    P_yan = np.column_stack([xs, ys]).astype(float)

    # 1) Her kenar için: dışarı bakan normal + kenarın orta kısmından cetvel
    cetveller, normaller = [], []
    for j in range(4):
        a, b = K[j], K[(j + 1) % 4]
        u = (b - a) / np.linalg.norm(b - a)
        n = np.array([-u[1], u[0]])
        if (merkez_2d - a) @ n > 0:
            n = -n
        t = ((P_yan - a) @ (b - a)) / np.linalg.norm(b - a) ** 2
        d = (P_yan - a) @ n
        yan_gorunuyor = ((t > 0) & (t < 1) & (d > 0) & (d < YAN_DERINLIK_PX)).sum() >= EN_AZ_YAN_PIKSEL
        tler, nok = kenar_noktalari(lab, a, b, n, 2 if yan_gorunuyor else 1)
        nok = nok.copy()
        nok[(tler < ORTA_BAS) | (tler > ORTA_SON)] = np.nan          # sadece kenarın ortası
        cetvel = cetvel_uydur(nok)
        if cetvel is not None:
            _, cetvel = paralel_cizgiyi_ayikla(nok, cetvel, n)
        cetveller.append(cetvel)
        normaller.append(n)

    harita = np.full(lab.shape[:2], np.nan, dtype=np.float32)
    bolge_sonuclari = {}

    # 2) Her köşe: K_i, kenar_(i-1) ile kenar_i'nin birleştiği yer
    for i in range(4):
        c1, c2 = cetveller[(i - 1) % 4], cetveller[i]
        ad = f"kose_{i}"
        if c1 is None or c2 is None:
            bolge_sonuclari[ad] = {"skor": None, "kaynak": "cetvel uydurulamadı"}
            continue
        P = _kesisim(c1, c2)
        if P is None:
            bolge_sonuclari[ad] = {"skor": None, "kaynak": "cetveller paralel"}
            continue
        ic = -(normaller[(i - 1) % 4] + normaller[i])               # açıortay, kapağın içine doğru
        ic = ic / np.linalg.norm(ic)

        # P'den içeriden dışarıya renk profili; kapak -> dışarısı geçişinin EN DIŞTAKİ yeri = gerçek uç
        #  (kenar_noktalari'ndaki "en dıştaki belirgin renk değişimi" kuralının aynısı)
        sler = np.arange(TARAMA_IC, -TARAMA_DIS - ADIM, -ADIM)       # içeriden dışarıya
        renk = _renk_oku(lab, P[None, :] + sler[:, None] * ic[None, :])
        if renk is None:
            bolge_sonuclari[ad] = {"skor": None, "kaynak": "köşe görüntü dışında"}
            continue
        uc_s = None
        for k in range(2, len(sler) - 2):
            fark = np.linalg.norm(renk[k - 2:k].mean(axis=0) - renk[k:k + 2].mean(axis=0))
            if fark >= RENK_FARKI:
                uc_s = (sler[k - 1] + sler[k]) / 2                     # en dıştakini tutmak için devam
        # Kapak -> dışarısı geçişi taranan aralıkta hiç yoksa: köşe en az tarama derinliği kadar eksik
        #  (taranan yerin tamamı kapağın dışında). Uzak/yatık köşe kontrolü aşağıda yine yapılır.
        bulunamadi = uc_s is None
        eksik_px = float(TARAMA_IC) if bulunamadi else max(0.0, float(uc_s))

        # 4) Kapak düzleminde mm (ve bu köşede 1 pikselin kaç mm ettiği)
        X = isin_duzlem_kesisimi(np.array([P, P + eksik_px * ic, P + ic]), kitap["kamera"], kapak_n, kapak_m)
        eksik_mm = float(np.linalg.norm(X[1] - X[0]))
        olcek = float(np.linalg.norm(X[2] - X[0]))
        if olcek > EN_FAZLA_MM_PIKSEL:
            bolge_sonuclari[ad] = {"skor": None, "kaynak": f"köşe çok uzak/yatık (1 px = {olcek:.2f} mm)",
                                   "eksik_mm_guvenilmez": None if bulunamadi else round(eksik_mm, 1)}
            continue
        if bulunamadi:
            bolge_sonuclari[ad] = {"skor": eksik_mm, "kaynak": f"köşe ucu hiç bulunamadı: en az {eksik_mm:.0f} mm eksik",
                                   "eksik_px": round(eksik_px, 1), "mm_piksel": round(olcek, 2),
                                   "olmasi_gereken_px": [round(float(P[0]), 1), round(float(P[1]), 1)]}
            cv2.circle(harita, tuple(np.round(P).astype(int)), ipx(3), float(eksik_mm), -1)
            continue
        bolge_sonuclari[ad] = {"skor": eksik_mm, "kaynak": "köşe ucu", "eksik_px": round(eksik_px, 1),
                               "mm_piksel": round(olcek, 2),
                               "olmasi_gereken_px": [round(float(P[0]), 1), round(float(P[1]), 1)]}
        cv2.line(harita, tuple(np.round(P).astype(int)), tuple(np.round(P + eksik_px * ic).astype(int)),
                 float(eksik_mm), ipx(2))
        cv2.circle(harita, tuple(np.round(P).astype(int)), ipx(3), float(eksik_mm), -1)

    gecerli = {ad: v for ad, v in bolge_sonuclari.items() if v["skor"] is not None}
    if not gecerli:
        return sonuc(detay="köşe ucu ölçülemedi", bolgeler=bolge_sonuclari)
    en_kotu = max(gecerli, key=lambda ad: gecerli[ad]["skor"])
    genel = gecerli[en_kotu]["skor"]
    detay = f"köşe ucu en çok {en_kotu} bölgesinde eksik ≈ {genel:.1f} mm"
    return sonuc(genel, "mm", detay, harita, bolge_sonuclari)
