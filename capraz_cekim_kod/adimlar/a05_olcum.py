"""
a05_olcum.py
Kitabın geometrisi: üst kapak, kalınlık, köşeler, en ve boy.
  1) Üst kapağı ayır + kapak düzlemi (RANSAC)
  2) Kalınlık (kapağın masadan yüksekliği) + kapak-masa paralelliği
  3) Kapak sınırı: depth'ten kaba dörtgen -> RGB kenarlarıyla (Canny) her kenarı hassaslaştır
  4) Köşeler 3D'ye: ışın-düzlem kesişimi (köşede depth gerekmez)
  5) En ve boy
Girdi : ciktilar/kare_medyan/aciXX/rgb.png, depth_medyan.png
        ciktilar/masa_kitap/aciXX/{yukseklik.npy, kitap_maske.png, masa_duzlemi.json}
Çıktı : ciktilar/olcum/aciXX/{olcum.json, kapak_maske.png, kontrol.jpg}
"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from araclar.dosya import resim_oku, resim_yaz
from araclar.geometri import (piksel_isinlari, nokta_bulutu, ransac_duzlem,
                              duzleme_yukseklik, isin_duzlem_kesisimi)

import cv2
import numpy as np
import yaml

# ---- Yollar ve ayarlar ----
KOD_KLASORU = Path(__file__).resolve().parent.parent
from araclar.grup import GIRDI as GRUP_GIRDI, CIKTILAR, ACILAR as GRUP_ACILAR, kose_isimleri, okunur_ad, KALIBRASYON, px, ipx, tek
MEDYAN = CIKTILAR / "kare_medyan"
MASA_KITAP = CIKTILAR / "masa_kitap"
CIKTI = CIKTILAR / "olcum"

ayarlar = yaml.safe_load((KOD_KLASORU / "ayarlar.yaml").read_text(encoding="utf-8")) or {}
ACILAR = GRUP_ACILAR
kamera = json.loads(KALIBRASYON.read_text(encoding="utf-8"))["rgb"]      # grubun çözünürlüğüne göre

KAPAK_PAYI_MM = 10.0      # 1) kitabın tepesinden en fazla bu kadar aşağısı "kapak adayı"
KAPAK_RANSAC_MM = 3.0     # 1) kapak düzlemine uyma eşiği
# Piksel ayarları 720p için yazıldı; px()/ipx() 1440p'de 2 ile çarpar (araclar/grup.py)
KENAR_BANDI_PX = px(12)       # 3) kaba kenarın iki yanında RGB kenarı arama genişliği
ICERI_ARA_PX = px(8)          # 3) RGB kenarı kaba kenarın en fazla bu kadar içinde aranır
DISARI_ARA_PX = px(20)        # 3) ... ve en fazla bu kadar dışında (iç tarafı kapağa benzemeyen çizgiler elenir)
EN_AZ_KENAR_PIKSELI = px(40)  # 3) bundan az RGB kenar pikseli bulunursa kaba kenar kullanılır
DOGRU_ESIK_PX = px(1.5)       # 3) RGB kenar piksellerine doğru uydururken uyma eşiği
KABA_DOGRU_ESIK_PX = px(2.0)  # 3) maske sınırına doğru uydururken uyma eşiği
KABA_EN_AZ_NOKTA = px(30)     # 3) bir kenarda bundan az sınır noktası varsa eski yöntem
KABA_EN_FAZLA_KAYMA = px(80)  # 3) yeni köşe kutudan bundan fazla uzaksa eski yöntem
KAPAK_ACMA, KAPAK_KAPAMA = ipx(5), ipx(15)   # 1) kapak maskesi temizliği
# Derinlik bekçisi (1 Ocak 2027): sadece ARKA (sırt) kenarda. RGB'nin seçtiği çizgi, derinlikte kapağın bittiği
# yerden (yükseklik = kalınlığın yarısı) bundan fazla uzaksa, derinliğe en yakın RGB adayı (yoksa derinlik kenarı) alınır.
# 69 çekimde (eski 3 + yeni 5 kitap) sadece kitap1 test2'de devreye girdi: en -19.0 -> -7.7 mm; diğerleri aynı.
BEKCI_ESIK_PX = px(3.0)
BEKCI_ICERI_PX, BEKCI_DISARI_PX = px(20), px(25)   # derinlik kenarı kaba kenarın bu kadar içinden/dışından aranır
BEKCI_EN_AZ_NOKTA = 10        # derinlik kenarı için en az bu kadar nokta bulunmalı
EN_YAKIN_MM = 500        # Kinect NFOV bu mesafenin altında güvenilmez -> uyarı
# Ölçüm düzeltmesi (ayarlar.yaml "olcum_duzeltme"): sistematik hatayı gidermek için çarpan / eklenti
DUZELTME = {"en_carpan": 1.0, "boy_carpan": 1.0, "kalinlik_ekle_mm": 0.0}
DUZELTME.update(ayarlar.get("olcum_duzeltme") or {})


def daire(boyut):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (boyut, boyut))


def kaba_dortgen(maske):
    """
    Maskenin dış sınırını 4 köşeli bir şekle indirger (depth'ten gelen kaba köşeler).
    Önce eski yöntem (convexHull + approxPolyDP) bir ilk tahmin verir. Sonra maskenin sınır noktaları
    4 kenara paylaştırılır ve HER KENARA AYRI DOĞRU (RANSAC) uydurulur; köşeler = doğruların kesişimi.
    Böylece maskenin bir köşesi eksik/şişkin olsa da (ör. derinlik bir köşeyi kaçırırsa) köşe doğru yerde kalır.
    İki sonuçtan maskeye daha iyi uyan (IoU) seçilir.
    """
    kontur = max(cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0],
                 key=cv2.contourArea)
    # --- eski yöntem: ilk tahmin ---
    kabuk = cv2.convexHull(kontur)
    cevre = cv2.arcLength(kabuk, True)
    for oran in np.linspace(0.01, 0.1, 46):                 # 4 köşe kalana kadar sadeleştir
        yaklasik = cv2.approxPolyDP(kabuk, oran * cevre, True)
        if len(yaklasik) == 4:
            break
    else:                                                    # olmadıysa döndürülmüş dikdörtgen
        yaklasik = cv2.boxPoints(cv2.minAreaRect(kontur))
    eski = siraya_koy(yaklasik.reshape(4, 2).astype(np.float64))

    # --- yeni yöntem: her kenara kendi noktalarından doğru ---
    P = kontur.reshape(-1, 2).astype(np.float64)
    kutu = siraya_koy(cv2.boxPoints(cv2.minAreaRect(kontur)).astype(np.float64))
    uzaklik = np.zeros((len(P), 4))
    for j in range(4):                                       # her sınır noktası en yakın kutu kenarına
        a, b = kutu[j], kutu[(j + 1) % 4]
        u = (b - a) / np.linalg.norm(b - a)
        uzaklik[:, j] = np.abs((P - a) @ np.array([-u[1], u[0]]))
    atama = np.argmin(uzaklik, axis=1)
    dogrular = []
    for j in range(4):
        Q = P[atama == j]
        if len(Q) < KABA_EN_AZ_NOKTA:
            return eski
        dogru, _ = kenara_dogru_uydur(Q, esik_px=KABA_DOGRU_ESIK_PX)
        dogrular.append(dogru)
    yeni = siraya_koy(np.array([dogru_kesisimi(dogrular[i - 1], dogrular[i]) for i in range(4)]))
    if np.linalg.norm(yeni - kutu, axis=1).max() > KABA_EN_FAZLA_KAYMA or not cv2.isContourConvex(yeni.astype(np.float32)):
        return eski                                          # güvenlik: saçma sonuç -> eski yöntem
    return yeni if maske_uyumu(yeni, maske) >= maske_uyumu(eski, maske) else eski


def siraya_koy(kose):
    """Köşeleri merkez etrafında açıya göre sırala (K0 uzak-sol, K1 uzak-sağ, K2 yakın-sağ, K3 yakın-sol)."""
    merkez = kose.mean(axis=0)
    return kose[np.argsort(np.arctan2(kose[:, 1] - merkez[1], kose[:, 0] - merkez[0]))]


def maske_uyumu(kose, maske):
    """Dörtgen ile maskenin örtüşmesi (IoU, 0-1)."""
    d = np.zeros_like(maske)
    cv2.fillPoly(d, [np.round(kose).astype(np.int32)], 255)
    a, b = d > 0, maske > 0
    return (a & b).sum() / max((a | b).sum(), 1)


def kenara_dogru_uydur(noktalar, esik_px=DOGRU_ESIK_PX, deneme=200, tohum=0):
    """
    Noktalara RANSAC ile doğru uydurur (bantta başka çizgiler de olabilir: kapak üstündeki baskı vb.).
    Döndürür: (nokta, yön), uyan noktaların maskesi.
    """
    rng = np.random.default_rng(tohum)
    en_iyi = None
    for _ in range(deneme):
        a, b = noktalar[rng.choice(len(noktalar), 2, replace=False)]
        yon = b - a
        if np.linalg.norm(yon) < 1e-6:
            continue
        dik = np.array([-yon[1], yon[0]]) / np.linalg.norm(yon)
        uyan = np.abs((noktalar - a) @ dik) < esik_px
        if en_iyi is None or uyan.sum() > en_iyi.sum():
            en_iyi = uyan
    vx, vy, x0, y0 = cv2.fitLine(noktalar[en_iyi].astype(np.float32), cv2.DIST_L2, 0, 0.01, 0.01).ravel()
    return (np.array([x0, y0]), np.array([vx, vy])), en_iyi


def dogru_kesisimi(d1, d2):
    """İki doğrunun (nokta, yön) kesişim noktası."""
    (p1, v1), (p2, v2) = d1, d2
    A = np.column_stack([v1, -v2])
    t = np.linalg.solve(A, p2 - p1)
    return p1 + t[0] * v1


def derinlik_kenari(yukseklik, kalinlik, a, b, disari):
    """Arka kenarda kapağın bittiği yer, renkten bağımsız: kenar boyunca 40 noktada dışarı doğru yürüyüp
    masadan yüksekliğin kalınlığın yarısının altına indiği noktayı bulur, bu noktalardan doğru geçirir.
    Bulunamazsa (ör. kitabın arkasındaki masa derinlikte görünmüyorsa) None döner -> bekçi karışmaz."""
    s = np.arange(-BEKCI_ICERI_PX, BEKCI_DISARI_PX + 1e-6, px(0.25))
    esik = 0.5 * kalinlik
    noktalar = []
    for t in np.linspace(0.15, 0.85, 40):
        p0 = a + (b - a) * t
        xs = (p0[0] + s * disari[0]).astype(np.float32).reshape(1, -1)
        ys = (p0[1] + s * disari[1]).astype(np.float32).reshape(1, -1)
        h = cv2.remap(yukseklik, xs, ys, cv2.INTER_LINEAR).ravel()
        gecis = [j for j in range(len(s) - 1) if h[j] >= esik and h[j + 1] < esik]
        if gecis:
            j = gecis[-1]
            sk = s[j] + (h[j] - esik) / (h[j] - h[j + 1]) * (s[j + 1] - s[j])
            noktalar.append(p0 + sk * disari)
    if len(noktalar) < BEKCI_EN_AZ_NOKTA:
        return None, None
    noktalar = np.array(noktalar, np.float32)
    vx, vy, x0, y0 = cv2.fitLine(noktalar, cv2.DIST_L2, 0, 0.01, 0.01).ravel()
    return (np.array([x0, y0], float), np.array([vx, vy], float)), noktalar


def dogruya_uzaklik(dogru, noktalar):
    """Noktaların doğruya dik uzaklıklarının ortancası (px)."""
    (p, v) = dogru
    v = v / np.linalg.norm(v)
    n = np.array([-v[1], v[0]])
    return float(np.median(np.abs((noktalar - p) @ n)))


def kenarlari_rgb_ile_hassaslastir(gri, kose, renkli=None, yukseklik=None, kalinlik=None):
    """
    Her kaba kenarın etrafındaki bantta Canny kenar piksellerini bulur,
    sadece kaba kenara paralel uzanan kenar piksellerini tutar ve RANSAC ile doğru uydurur.
    Birden fazla aday çizgi varsa: iç tarafı kapağa benzemeyenler elenir, kalanlardan en dıştaki seçilir.
    Arka (sırt) kenarda derinlik bekçisi: seçilen çizgi derinlik kenarından BEKCI_ESIK_PX'ten uzaksa
    derinliğe en yakın aday seçilir (kaynak "rgb_bekci"); hiçbiri yakın değilse derinlik kenarı ("derinlik_bekci").
    Komşu doğruların kesişimi = yeni köşeler.
    """
    yumusak = cv2.GaussianBlur(gri, (tek(5), tek(5)), 0)
    kenarlar = cv2.Canny(yumusak, 40, 120)
    gx = cv2.Sobel(yumusak, cv2.CV_32F, 1, 0)               # parlaklık değişiminin yönü (gradyan)
    gy = cv2.Sobel(yumusak, cv2.CV_32F, 0, 1)
    h, w = gri.shape
    merkez_kose = kose.mean(axis=0)
    dogrular, kaynak = [], []
    arka_i = int(np.argmin([(kose[j][1] + kose[(j + 1) % 4][1]) / 2 for j in range(4)]))   # görüntüde en üstteki kenar
    for i in range(4):
        a, b = kose[i], kose[(i + 1) % 4]
        kenar_yonu = (b - a) / np.linalg.norm(b - a)
        dik = np.array([-kenar_yonu[1], kenar_yonu[0]])
        bant = np.zeros((h, w), np.uint8)
        # Arama şeridi kapağın DIŞINA doğru daha geniş: derinlik maskesi kenarda içeride kalabilir
        disari = dik if (merkez_kose - a) @ dik < 0 else -dik      # kapağın dışına bakan yön
        serit = np.array([a - ICERI_ARA_PX * disari, b - ICERI_ARA_PX * disari,
                          b + DISARI_ARA_PX * disari, a + DISARI_ARA_PX * disari])
        cv2.fillPoly(bant, [np.round(serit).astype(np.int32)], 255)
        for k in (a, b):                                     # köşelerin hemen yanını alma
            cv2.circle(bant, tuple(np.round(k).astype(int)), int(round(2 * KENAR_BANDI_PX)), 0, -1)
        ys, xs = np.nonzero((kenarlar > 0) & (bant > 0))
        # gradyan kenara dik olmalı (yani kenar piksel çizgisi kaba kenara paralel olmalı)
        g = np.column_stack([gx[ys, xs], gy[ys, xs]])
        g_boy = np.linalg.norm(g, axis=1) + 1e-6
        paralel = np.abs(g @ dik) / g_boy > 0.9
        xs, ys = xs[paralel], ys[paralel]
        # Bantta birden fazla paralel çizgi olabilir (ör. kapaktaki koyu bant ile beyaz kısmın sınırı).
        # Hepsini sırayla bul, kapağın merkezinden EN UZAKTA olanı (en dıştakini) seç.
        noktalar = np.column_stack([xs, ys]).astype(np.float64)
        adaylar = []
        while len(noktalar) >= EN_AZ_KENAR_PIKSELI and len(adaylar) < 3:
            dogru, uyan = kenara_dogru_uydur(noktalar)
            if uyan.sum() < EN_AZ_KENAR_PIKSELI:
                break
            adaylar.append(dogru)
            noktalar = noktalar[~uyan]                         # bulunan çizgiyi çıkar, sıradakini ara
        tum_adaylar = list(adaylar)                          # bekçi için: renk testinden önceki hepsi
        if adaylar and renkli is not None:
            # Gerçek kapak kenarında çizginin İÇ tarafı kapağa benzer, DIŞ tarafı benzemez.
            # Kapağın dışındaki çizgiler (ör. siyah örtü ile yer döşemesinin sınırı) bu yüzden elenir.
            adaylar = [d for d in adaylar if ic_taraf_kapak_mi(renkli, d, a, b, merkez_kose)] or adaylar
        if adaylar:
            def merkeze_uzaklik(d):
                (p, v) = d
                n = np.array([-v[1], v[0]])
                return abs((merkez_kose - p) @ n)
            secilen = max(adaylar, key=merkeze_uzaklik)
            if i == arka_i and yukseklik is not None:
                derin, derin_noktalar = derinlik_kenari(yukseklik, kalinlik, a, b, disari)
                if derin is not None and dogruya_uzaklik(secilen, derin_noktalar) > BEKCI_ESIK_PX:
                    yakin = [d for d in tum_adaylar if dogruya_uzaklik(d, derin_noktalar) <= BEKCI_ESIK_PX]
                    if yakin:
                        dogrular.append(min(yakin, key=lambda d: dogruya_uzaklik(d, derin_noktalar)))
                        kaynak.append("rgb_bekci")
                    else:
                        dogrular.append(derin)
                        kaynak.append("derinlik_bekci")
                    continue
            dogrular.append(secilen)
            kaynak.append("rgb")
            continue
        dogrular.append((a, b - a))                          # yeterli RGB kenarı yok: kaba kenar
        kaynak.append("depth")
    yeni = np.array([dogru_kesisimi(dogrular[i - 1], dogrular[i]) for i in range(4)])
    kayma = np.linalg.norm(yeni - kose, axis=1)              # güvenlik: çok kayan köşe -> kaba köşe
    yeni[kayma > 3 * KENAR_BANDI_PX] = kose[kayma > 3 * KENAR_BANDI_PX]
    return yeni, kaynak

def ic_taraf_kapak_mi(renkli, dogru, a, b, merkez, serit=(ipx(3), ipx(7)), ref=(ipx(15), ipx(30)), adim=20):
    """Aday kenar çizgisinin iç tarafı kapağın rengine, dış tarafından daha mı yakın?
    Kapağın rengi: kaba kenarın 15-30 px (720p) içerisi (kenarın orta kısmı boyunca)."""
    (p, v) = dogru
    v = v / np.linalg.norm(v)
    n = np.array([-v[1], v[0]])
    if (merkez - p) @ n > 0:
        n = -n                                              # n dışarı baksın
    lab = cv2.cvtColor(renkli, cv2.COLOR_BGR2LAB).astype(np.float32)
    h, w = lab.shape[:2]
    def oku(noktalar):
        q = np.round(np.array(noktalar)).astype(int)
        q = q[(q[:, 0] >= 0) & (q[:, 1] >= 0) & (q[:, 0] < w) & (q[:, 1] < h)]
        return lab[q[:, 1], q[:, 0]]
    ic, dis, kapak = [], [], []
    for t in np.linspace(0.2, 0.8, adim):
        q0 = a + t * (b - a)                               # kaba kenar üstünde
        q = p + ((q0 - p) @ v) * v                         # aday çizgi üstünde
        ic += [q - k * n for k in range(serit[0], serit[1] + 1)]
        dis += [q + k * n for k in range(serit[0], serit[1] + 1)]
        kapak += [q0 - k * n for k in range(ref[0], ref[1] + 1)]
    ic, dis, kapak = oku(ic), oku(dis), oku(kapak)
    if len(ic) == 0 or len(dis) == 0 or len(kapak) == 0:
        return True
    r = np.median(kapak, axis=0)
    return float(np.linalg.norm(np.median(ic, axis=0) - r)) < float(np.linalg.norm(np.median(dis, axis=0) - r))


def kose_acisi(onceki, kendisi, sonraki):
    v1, v2 = onceki - kendisi, sonraki - kendisi
    return float(np.degrees(np.arccos(np.clip(v1 @ v2 / np.linalg.norm(v1) / np.linalg.norm(v2), -1, 1))))


def kontrol_ciz(rgb, kapak_maske, kose_kaba, kose, en, boy, kalinlik):
    sonuc = rgb.copy()
    sonuc[kapak_maske > 0] = (0.6 * sonuc[kapak_maske > 0] + [0, 60, 0]).astype(np.uint8)
    cv2.polylines(sonuc, [np.round(kose_kaba).astype(np.int32)], True, (0, 0, 255), 1)
    cv2.polylines(sonuc, [np.round(kose).astype(np.int32)], True, (0, 255, 255), 2)
    for i, k in enumerate(np.round(kose).astype(int)):
        cv2.circle(sonuc, tuple(k), 6, (255, 0, 255), -1)
        cv2.putText(sonuc, str(i), tuple(k + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 255), 2)
    yazi = f"en {en:.1f} mm   boy {boy:.1f} mm   kalinlik {kalinlik:.1f} mm"
    cv2.rectangle(sonuc, (0, 0), (len(yazi) * 14 + 20, 40), (0, 0, 0), -1)
    cv2.putText(sonuc, yazi, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    return sonuc


isinlar = None
for aci in ACILAR:
    rgb = resim_oku(MEDYAN / okunur_ad(aci) / "rgb.png")
    depth = resim_oku(MEDYAN / okunur_ad(aci) / "depth_medyan.png", cv2.IMREAD_UNCHANGED)
    yukseklik = np.load(MASA_KITAP / okunur_ad(aci) / "yukseklik.npy")
    kitap_maske = resim_oku(MASA_KITAP / okunur_ad(aci) / "kitap_maske.png", cv2.IMREAD_GRAYSCALE)
    masa = json.loads((MASA_KITAP / okunur_ad(aci) / "masa_duzlemi.json").read_text(encoding="utf-8"))
    masa_normal, masa_merkez = np.array(masa["normal"]), np.array(masa["merkez_mm"])
    h, w = depth.shape
    if isinlar is None:
        isinlar = piksel_isinlari(kamera, w, h)
    noktalar = nokta_bulutu(depth, isinlar)

    # 1) Üst kapak: kitabın en yüksek kısmı -> RANSAC ile kapak düzlemi
    kitapta = (kitap_maske > 0) & ~np.isnan(yukseklik)
    tepe = np.percentile(yukseklik[kitapta], 95)
    aday = kitapta & (yukseklik > tepe - KAPAK_PAYI_MM)
    kapak_normal, kapak_merkez, uyan = ransac_duzlem(noktalar[aday], KAPAK_RANSAC_MM)
    kapak_maske = np.zeros((h, w), np.uint8)
    satir, sutun = np.nonzero(aday)
    kapak_maske[satir[uyan], sutun[uyan]] = 255
    kapak_maske = cv2.morphologyEx(kapak_maske, cv2.MORPH_OPEN, daire(KAPAK_ACMA))
    kapak_maske = cv2.morphologyEx(kapak_maske, cv2.MORPH_CLOSE, daire(KAPAK_KAPAMA))
    kontur = max(cv2.findContours(kapak_maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0],
                 key=cv2.contourArea)
    kapak_maske[:] = 0
    cv2.fillPoly(kapak_maske, [kontur], 255)

    # 2) Kalınlık + paralellik
    kalinlik = float(np.median(yukseklik[(kapak_maske > 0) & ~np.isnan(yukseklik)]))
    egiklik = float(np.degrees(np.arccos(np.clip(abs(kapak_normal @ masa_normal), -1, 1))))

    # 3) Köşeler: depth'ten kaba dörtgen -> RGB kenarlarıyla hassaslaştır
    kose_kaba = kaba_dortgen(kapak_maske)
    gri = cv2.cvtColor(rgb, cv2.COLOR_BGR2GRAY)
    kose, kaynak = kenarlari_rgb_ile_hassaslastir(gri, kose_kaba, rgb, yukseklik.astype(np.float32), kalinlik)

    # 4) Köşeler 3D'ye: ışın-düzlem kesişimi
    kose_3d = isin_duzlem_kesisimi(kose, kamera, kapak_normal, kapak_merkez)
    en_yakin = float(np.linalg.norm(kose_3d, axis=1).min())   # kameraya en yakın köşenin uzaklığı
    mesafe_uygun = en_yakin >= EN_YAKIN_MM

    # 5) En ve boy
    kenar = [float(np.linalg.norm(kose_3d[(i + 1) % 4] - kose_3d[i])) for i in range(4)]
    cift1, cift2 = (kenar[0] + kenar[2]) / 2, (kenar[1] + kenar[3]) / 2
    en_ham, boy_ham, kalinlik_ham = min(cift1, cift2), max(cift1, cift2), kalinlik
    en = en_ham * DUZELTME["en_carpan"]                       # düzeltilmiş değerler
    boy = boy_ham * DUZELTME["boy_carpan"]
    kalinlik = kalinlik_ham + DUZELTME["kalinlik_ekle_mm"]
    acilar = [kose_acisi(kose_3d[i - 1], kose_3d[i], kose_3d[(i + 1) % 4]) for i in range(4)]

    # ---- Kaydet ----
    hedef = CIKTI / okunur_ad(aci)
    hedef.mkdir(parents=True, exist_ok=True)
    (hedef / "olcum.json").write_text(json.dumps({
        "en_mm": en, "boy_mm": boy, "kalinlik_mm": kalinlik,
        "en_ham_mm": en_ham, "boy_ham_mm": boy_ham, "kalinlik_ham_mm": kalinlik_ham,
        "duzeltme": DUZELTME,
        "kenar_uzunluklari_mm": kenar,
        "kose_acilari_derece": acilar,
        "kapak_masa_egikligi_derece": egiklik,
        "koseler_piksel": kose.tolist(),
        "koseler_3d_mm": kose_3d.tolist(),
        "kenar_kaynagi": kaynak,
        "kapak_normal": kapak_normal.tolist(),
        "kapak_merkez_mm": kapak_merkez.tolist(),
        "en_yakin_kose_mm": en_yakin,
        "mesafe_uygun": mesafe_uygun,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    resim_yaz(hedef / "kapak_maske.png", kapak_maske)
    resim_yaz(hedef / "kontrol.jpg", kontrol_ciz(rgb, kapak_maske, kose_kaba, kose, en, boy, kalinlik))

    print(f"{okunur_ad(aci)} ({aci}): en {en:.1f}  boy {boy:.1f}  kalınlık {kalinlik:.1f} mm | "
          f"köşe açıları {[round(a) for a in acilar]} | kapak eğikliği {egiklik:.1f}° | kenarlar {kaynak} | "
          f"en yakın köşe {en_yakin:.0f} mm")
    if not mesafe_uygun:
        print(f"   ⚠️  {okunur_ad(aci)} ({aci}): en yakın köşe {en_yakin:.0f} mm < {EN_YAKIN_MM} mm -> ölçüm güvenilmez, yeniden çek")

print(f"✅ Bitti -> {CIKTI}")
