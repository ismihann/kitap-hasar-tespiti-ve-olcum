"""
Köşe / kenar hasarı (kenar hattı): kitabın dış çizgisi bozulmuş mu?
Fotoğrafta kenar çizgilerini bulur, her birine "cetvel" (düz çizgi) dayar,
cetvelden sapan yerleri ölçer (mm).

Bakılan çizgiler:
  - üst çizgi : üst kapağın kenarı (her 4 kenar için)
  - alt çizgi : görünen yan yüzün alt kenarı = alt kapağın masaya değen kenarı
"""
import cv2
import numpy as np

from araclar.kenar_cizgisi import (gecis_noktalari, kenar_noktalari, cetvel_uydur, paralel_cizgiyi_ayikla,
                                   sapmalar_px, piksel_mm, medyan_yumusat)
from araclar.hasar.ortak import sonuc
from araclar.grup import OLCEK, px, ipx, alan, gauss

EN_AZ_YAN_PIKSEL = alan(3000)   # yan yüz bundan küçükse alt çizgiye bakılmaz (720p: 3000 piksel)
YAN_DERINLIK_PX = px(150)       # kenarın dışında yan yüz kaç piksele kadar aranır (720p: 150)
KOSE_PAYI = 0.12          # çizginin ilk/son %12'si köşe sayılır
UCLARI_AT = 0.02          # çizginin en uçtaki %2'si (köşe noktasının kendisi) güvenilmez
EN_FAZLA_SAPMA_MM = 12.0  # bundan büyük sapma hasar değil, yanlış bulunmuş nokta sayılır
ALT_CIZGIYE_BAK = False   # alt kapak (yan yüzün masaya değdiği çizgi) şimdilik kapalı
EN_FAZLA_MM_PIKSEL = 1.3 / OLCEK  # kenara dik 1 piksel bundan fazla mm ediyorsa kenar bu açıdan çok yatık görünüyor
                                  # (720p için 1.3; 1440p'de 1 px yarı mm -> sınır 0.65: AYNI geometri)
DIS_RENK_ESIK = 8.0       # kenar noktasının hemen DIŞI, kenar boyunca tipik dış renkten (zemin / yan yüz) bu kadar
                          # farklıysa nokta gerçek kenar değildir (ör. kapaktaki koyu baskı bandının sınırı) -> atılır
                          # (birkaç piksellik hata birkaç mm'ye dönüşür) -> bu açıdan değerlendirilmez


def kose_kenar(kitap):
    K = np.asarray(kitap["koseler_piksel"], dtype=float)
    merkez_2d = K.mean(axis=0)
    gri = gauss(cv2.cvtColor(kitap["rgb"], cv2.COLOR_BGR2GRAY), 3).astype(np.float32)
    lab = cv2.cvtColor(gauss(kitap["rgb"], 3), cv2.COLOR_BGR2LAB).astype(np.float32)
    kapak_n, kapak_m = np.asarray(kitap["kapak_normal"]), np.asarray(kitap["kapak_merkez"])
    masa_n, masa_m = np.asarray(kitap["masa_normal"]), np.asarray(kitap["masa_merkez"])

    yan = (kitap["kitap_maske"] > 0) & (kitap["kapak_maske"] == 0)
    ys, xs = np.nonzero(yan)
    P = np.column_stack([xs, ys]).astype(float)

    harita = np.full(gri.shape, np.nan, dtype=np.float32)     # sapmaları çizgilerin üstüne boyamak için
    bolge_sonuclari = {}
    gorulemeyen = set()                                          # bu açıdan değerlendirilemeyen kenarlar

    def bolgelere_dagit(j, tler, sapma_mm, kaynak):
        if sapma_mm is None:                                     # kenar çok yatık görünüyor
            gorulemeyen.add(j)
            return
        bas = tler < KOSE_PAYI
        son = tler > 1 - KOSE_PAYI
        orta = ~bas & ~son
        for ad, secim in ((f"kose_{j}", bas), (f"kenar_{j}", orta), (f"kose_{(j + 1) % 4}", son)):
            v = np.abs(sapma_mm[secim & np.isfinite(sapma_mm)])
            if len(v) < 3:
                continue
            skor = float(np.max(v))
            if ad not in bolge_sonuclari or bolge_sonuclari[ad]["skor"] < skor:
                bolge_sonuclari[ad] = {"skor": skor, "kaynak": kaynak}

    for j in range(4):
        a, b = K[j], K[(j + 1) % 4]
        u = (b - a) / np.linalg.norm(b - a)
        n = np.array([-u[1], u[0]])
        if (merkez_2d - a) @ n > 0:
            n = -n                                               # n dışarı baksın

        # Bu kenarın yan yüzü görünüyor mu? (görünüyorsa kenar "kapak -> yan yüz", görünmüyorsa "kapak -> masa")
        t = ((P - a) @ (b - a)) / np.linalg.norm(b - a) ** 2
        d = (P - a) @ n
        bu_yan = (t > 0) & (t < 1) & (d > 0) & (d < YAN_DERINLIK_PX)
        yan_gorunuyor = bu_yan.sum() >= EN_AZ_YAN_PIKSEL

        # --- Üst çizgi: üst kapağın kenarı (a05 kenar çizgisi kaba yer + fotoğraf tam nokta) ---
        tur = 2 if yan_gorunuyor else 1
        tler, nok = kenar_noktalari(lab, a, b, n, tur)
        tler, nok = cizgiyi_isle(j, tler, nok, n, kitap, kapak_n, kapak_m, harita, bolgelere_dagit, "üst çizgi")
        if nok is None or not yan_gorunuyor:
            continue

        # --- Alt çizgi: yan yüzün masaya değen alt kenarı (şimdilik kapalı) ---
        if not ALT_CIZGIYE_BAK:
            continue
        ust_cizgi = np.nanmedian((nok - a) @ n)                  # üst çizgi kaç px dışarıda
        tler2, nok2 = gecis_noktalari(gri, a, b, n, int(ust_cizgi) + ipx(10), int(ust_cizgi) + ipx(150), ic_en_az=70)
        # Yan yüz kenar boyunca her yerde yok (perspektif): sadece yan yüzün olduğu aralığı kullan
        t_bas, t_son = np.percentile(t[bu_yan], [1, 99])
        nok2[(tler2 < t_bas + 0.02) | (tler2 > t_son - 0.02)] = np.nan
        cizgiyi_isle(j, tler2, nok2, n, kitap, masa_n, masa_m, harita, bolgelere_dagit, "alt çizgi")

    for j in gorulemeyen:                                        # raporda "bakılamadı" olarak görünsün
        bolge_sonuclari.setdefault(f"kenar_{j}", {"skor": None, "kaynak": "kenar çok yatık görünüyor"})
    if not any(v["skor"] is not None for v in bolge_sonuclari.values()):
        return sonuc(detay="kenar çizgisi bulunamadı", bolgeler=bolge_sonuclari or None)
    gecerli = {ad: v for ad, v in bolge_sonuclari.items() if v["skor"] is not None}
    en_kotu = max(gecerli, key=lambda ad: gecerli[ad]["skor"])
    genel = gecerli[en_kotu]["skor"]
    detay = (f"kenar çizgisi en çok {en_kotu} bölgesinde sapıyor ≈ {genel:.1f} mm "
             f"({bolge_sonuclari[en_kotu]['kaynak']})")
    return sonuc(genel, "mm", detay, harita, bolge_sonuclari)


def cizgiyi_isle(j, tler, nok, n, kitap, duz_n, duz_m, harita, bolgelere_dagit, kaynak):
    """Bir çizgi için: cetvel uydur -> sapma (px) -> mm -> yumuşat -> haritaya boya -> bölgelere dağıt."""
    uc = (tler < UCLARI_AT) | (tler > 1 - UCLARI_AT)
    nok = nok.copy()
    nok[uc] = np.nan
    nok = disi_zemin_olmayanlari_at(nok, n, kitap["rgb"])
    cetvel = cetvel_uydur(nok)
    if cetvel is None:
        return tler, None
    nok, cetvel = paralel_cizgiyi_ayikla(nok, cetvel, n)     # baskı bandının iç çizgisine oturan noktaları at
    s_px = sapmalar_px(nok, cetvel, n)
    olcek = piksel_mm(nok, n, kitap["kamera"], duz_n, duz_m)
    if np.nanmedian(olcek) > EN_FAZLA_MM_PIKSEL:
        bolgelere_dagit(j, tler, None, kaynak)                 # bu kenar bu açıdan değerlendirilemez
        return tler, nok
    s_ham = s_px * olcek
    s_ham[np.abs(s_ham) > EN_FAZLA_SAPMA_MM] = np.nan       # saçma büyüklükteki sapmalar = yanlış nokta
    s_mm = medyan_yumusat(s_ham)
    for (x, y), s in zip(nok, s_mm):
        if np.isfinite(x) and np.isfinite(s):
            cv2.circle(harita, (int(round(x)), int(round(y))), ipx(2), float(s), -1)
    bolgelere_dagit(j, tler, s_mm, kaynak)
    return tler, nok


def disi_zemin_olmayanlari_at(nok, n, rgb, dis_px=(ipx(3), ipx(6))):
    """
    Gerçek kapak kenarında noktanın hemen dışı zemindir (siyah örtü ya da yan yüzdeki sayfalar) ve bu renk
    kenar boyunca hep aynıdır. Kapağın üstündeki koyu bir baskı bandının sınırı yanlışlıkla kenar sanılırsa,
    o noktanın "dışı" zemin değil bandın kendisidir. Böyle noktalar atılır (NaN).
    """
    lab = cv2.cvtColor(gauss(rgb, 3), cv2.COLOR_BGR2LAB).astype(np.float32)
    h, w = lab.shape[:2]
    dis = np.full((len(nok), 3), np.nan, np.float32)
    for i, p in enumerate(nok):
        if not np.isfinite(p[0]):
            continue
        q = np.round(np.array([p + k * n for k in range(dis_px[0], dis_px[1] + 1)])).astype(int)
        if q[:, 0].min() < 0 or q[:, 1].min() < 0 or q[:, 0].max() >= w or q[:, 1].max() >= h:
            continue
        dis[i] = np.median(lab[q[:, 1], q[:, 0]], axis=0)
    gecerli = np.isfinite(dis[:, 0])
    if gecerli.sum() < 10:
        return nok
    tipik = np.median(dis[gecerli], axis=0)                     # kenar boyunca tipik dış renk
    fark = np.linalg.norm(dis - tipik, axis=1)
    temiz = nok.copy()
    temiz[gecerli & (fark > DIS_RENK_ESIK)] = np.nan
    return temiz

