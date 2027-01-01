"""
Yüzey (aşınma, renk) - köşelerde kenar şeritleri.  (26 Kasım; eski denemeler: yuzey_deneme1.py, yedek_26kasim/yuzey_v*.py)

Her köşe için, köşeye değen iki kenar boyunca iki ince şerit incelenir:
  - İÇ şerit : kenarın 1.5-3.5 px İÇİ  -> kapağın üst yüzündeki aşınma (kaplama kalkmış, grileşmiş)
  - DIŞ şerit: kenarın 1-3 px DIŞI    -> kapak kartonunun kalınlık tarafı (ezik / açılmış karton köşede başlar)
Şeridin köşeye yakın kısmının rengi, AYNI kenarın orta kısmındaki rengiyle karşılaştırılır.
Skor = köşeden itibaren rengi belirgin farklı olan şerit uzunluğu (mm); iki şeridin ve iki kenarın en büyüğü.
Kapak baskıları genelde kenara dik kesişir; aynı kenarın kendi rengiyle karşılaştırıldığı için kapağın genel
deseni karışmaz. Köşenin ilk 4 pikseli atlanır (şerit diğer kenara / zemine değmesin).
Renk eşiği tamamen görüntüye göre: kenarın kendi gürültüsü + bu fotoğraftaki kenarlardan taban (bkz. GURULTU_K).
Kameradan uzak köşeler (iki kenarında da 1 px > 1 mm) ölçülmez.
"""
import cv2
import numpy as np

from araclar.kenar_cizgisi import kenar_noktalari, cetvel_uydur, paralel_cizgiyi_ayikla
from araclar.geometri import isin_duzlem_kesisimi
from araclar.hasar.ortak import sonuc
from araclar.grup import OLCEK, px, alan

ORTA_BAS, ORTA_SON = 0.15, 0.85
EN_AZ_YAN_PIKSEL = alan(3000)   # (720p: 3000 piksel)
YAN_DERINLIK_PX = px(150)       # (720p: 150)
# şerit adı: kenardan uzaklıklar (px; + içeri, - dışarı). 720p için yazıldı; 1440p'de 2 ile çarpılır (aynı mm).
SERITLER = {
    "ic": tuple(px(k) for k in (1.5, 2.0, 2.5, 3.0, 3.5)),
    "dis": tuple(px(k) for k in (-1.0, -1.5, -2.0, -2.5, -3.0)),
}
ORNEK_ADIM_PX = px(1.0)         # kenar boyunca örnekleme adımı (720p: 1 px)
# Renk eşiği TAMAMEN görüntüye göre (30 Kasım; elle taban yok, açıdan bağımsız):
#   kenar eşiği  = o kenarın ortasındaki dE ortancası + K * gürültü     (gürültü = 1.4826 * MAD)
#   görüntü tabanı = bu fotoğraftaki tüm ölçülen kenarların eşiklerinin %TABAN_YUZDELIK'i (iç / dış ayrı)
#   eşik = max(görüntü tabanı, kenar eşiği)
# Sakin kenar tabanın altına inemez (tek bir çok temiz kenar yüzünden hafif ışık değişimi alarm vermez),
# gürültülü kenarda eşik kendiliğinden yükselir.
# 5 açı grubu (54 çekim) birlikte denendi: K=8, %90 -> 64/78 bulundu, 12 yanlış alarm (eski sabit taban: 66/78, 13)
# Değerler ayarlar.yaml "yuzey_uyarlamali" altından değiştirilebilir.
GURULTU_K = 8.0
TABAN_YUZDELIK = 90.0
try:
    import yaml
    from pathlib import Path as _P
    _a = (yaml.safe_load((_P(__file__).resolve().parents[2] / "ayarlar.yaml").read_text(encoding="utf-8")) or {}).get("yuzey_uyarlamali") or {}
    GURULTU_K = float(_a.get("k", GURULTU_K))
    TABAN_YUZDELIK = float(_a.get("taban_yuzdelik", TABAN_YUZDELIK))
    GRI_GOLGE_C = float(_a.get("gri_golge_c", 1.5))
except Exception:
    pass
# Gri gölge kuralı (1 Ocak 2027): köşedeki renk değişimi KOYULAŞMA ve neredeyse RENKSİZ ise (Lab'da a,b farkının
# büyüklüğü < GRI_GOLGE_C) bu gölge / kalın cilt kenarındaki gri tondur, hasar sayılmaz. Gerçek sıyrılmada altındaki
# malzeme görünür ve hafif renk olur (8 kitapta gerçek hasarlarda bu değer >= 2.1, kitap2'nin gölgelerinde 0.3-0.7).
# 69 çekimde: sadece kitap2'nin 5 yanlış alarmını sildi, hiçbir gerçek hasarı elemedi. ayarlar.yaml: yuzey_uyarlamali.gri_golge_c
try:
    GRI_GOLGE_C
except NameError:
    GRI_GOLGE_C = 1.5
KOSE_MM = 12.0                  # köşeden itibaren bakılan uzunluk
UC_ATLA_PX = px(4.0)            # köşenin en ucu atlanır (720p: 4 px)
L_AGIRLIK = 0.5                 # parlaklık farkının ağırlığı (gölgeye karşı)
# mm/px sınırları 720p için; OLCEK'e bölünür -> 1440p'de aynı köşeler ölçülür (aynı geometri)
EN_FAZLA_MM_PIKSEL = 1.8 / OLCEK        # kenar boyunca 1 px bundan fazla mm ise o kenar kullanılmaz
YAKIN_KOSE_MM_PIKSEL = 1.0 / OLCEK      # köşenin en az bir kenarında 1 px bundan az mm olmalı (uzak köşeler ölçülmez)


def _kesisim(c1, c2):
    (p1, v1), (p2, v2) = c1, c2
    A = np.column_stack([v1, -v2])
    if abs(np.linalg.det(A)) < 1e-6:
        return None
    return p1 + np.linalg.solve(A, p2 - p1)[0] * v1


def _oku(lab, P):
    x, y = P[:, 0].astype(np.float32), P[:, 1].astype(np.float32)
    h, w = lab.shape[:2]
    if x.min() < 0 or y.min() < 0 or x.max() > w - 2 or y.max() > h - 2:
        return None
    return cv2.remap(lab, x.reshape(1, -1), y.reshape(1, -1), cv2.INTER_LINEAR).reshape(-1, 3)


def yuzey(kitap):
    K = np.asarray(kitap["koseler_piksel"], dtype=float)
    mer = K.mean(axis=0)
    lab8 = cv2.cvtColor(kitap["rgb"], cv2.COLOR_BGR2LAB).astype(np.float32)
    lab = np.dstack([lab8[..., 0] * 100 / 255, lab8[..., 1] - 128, lab8[..., 2] - 128])   # gerçek Lab
    kn, kmrk = np.asarray(kitap["kapak_normal"]), np.asarray(kitap["kapak_merkez"])
    yan = (kitap["kitap_maske"] > 0) & (kitap["kapak_maske"] == 0)
    ys, xs = np.nonzero(yan)
    Py = np.column_stack([xs, ys]).astype(float)

    # 1) Her kenar için kenarın orta kısmından cetvel (köşe uçlarından bağımsız, doğru kenar çizgisi)
    cetveller, disari = [], []
    for j in range(4):
        a, b = K[j], K[(j + 1) % 4]
        u = (b - a) / np.linalg.norm(b - a)
        n = np.array([-u[1], u[0]])
        if (mer - a) @ n > 0:
            n = -n
        t = ((Py - a) @ (b - a)) / np.linalg.norm(b - a) ** 2
        d = (Py - a) @ n
        yan_gorunuyor = ((t > 0) & (t < 1) & (d > 0) & (d < YAN_DERINLIK_PX)).sum() >= EN_AZ_YAN_PIKSEL
        tl, nok = kenar_noktalari(lab8, a, b, n, 2 if yan_gorunuyor else 1)
        nok = nok.copy()
        nok[(tl < ORTA_BAS) | (tl > ORTA_SON)] = np.nan
        c = cetvel_uydur(nok)
        if c is not None:
            _, c = paralel_cizgiyi_ayikla(nok, c, n)
        cetveller.append(c)
        disari.append(n)

    harita = np.full(lab.shape[:2], np.nan, np.float32)
    bolgeler = {}
    toplanan = {}                     # köşe adı -> şerit kayıtları (karar 2. turda)
    for i in range(4):
        ad = f"kose_{i}"
        j_onceki, j_sonraki = (i - 1) % 4, i
        if cetveller[j_onceki] is None or cetveller[j_sonraki] is None:
            bolgeler[ad] = {"skor": None, "kaynak": "cetvel yok"}
            continue
        P = _kesisim(cetveller[j_onceki], cetveller[j_sonraki])
        if P is None:
            bolgeler[ad] = {"skor": None, "kaynak": "cetvel paralel"}
            continue
        kenarlar = []
        for j, diger in ((j_onceki, K[j_onceki]), (j_sonraki, K[(j_sonraki + 1) % 4])):
            yon = diger - P
            boy = float(np.linalg.norm(yon))
            yon = yon / boy
            X = isin_duzlem_kesisimi(np.array([P, P + yon]), kitap["kamera"], kn, kmrk)
            kenarlar.append((j, yon, boy, float(np.linalg.norm(X[1] - X[0]))))    # mm / px bu kenar boyunca
        if min(k[3] for k in kenarlar) > YAKIN_KOSE_MM_PIKSEL:
            bolgeler[ad] = {"skor": None, "kaynak": f"uzak köşe (1 px = {min(k[3] for k in kenarlar):.2f} mm)"}
            continue

        kayitlar = []
        for j, yon, boy, mmpx in kenarlar:
            if mmpx > EN_FAZLA_MM_PIKSEL:
                continue
            n = disari[j]
            sler = np.arange(0, boy, ORNEK_ADIM_PX)                         # köşeden kenar boyunca (px)
            kose_bolum = (sler >= UC_ATLA_PX) & (sler <= KOSE_MM / mmpx)
            for serit, ofsetler in SERITLER.items():
                profil = []
                for s in sler:
                    r = _oku(lab, np.array([P + s * yon - k * n for k in ofsetler]))
                    profil.append(np.median(r, axis=0) if r is not None else [np.nan] * 3)
                profil = np.array(profil)
                orta = (sler > ORTA_BAS * boy) & (sler < ORTA_SON * boy) & np.isfinite(profil[:, 0])
                if orta.sum() < 20:
                    continue
                fark = profil - np.median(profil[orta], axis=0)                 # aynı kenarın kendi rengi
                fark_ham = fark.copy()                                          # gri gölge kuralı için (L ağırlıksız)
                fark[:, 0] *= L_AGIRLIK
                dE = np.linalg.norm(fark, axis=1)
                d_orta = dE[orta]
                gurultu = 1.4826 * float(np.median(np.abs(d_orta - np.median(d_orta))))
                kayitlar.append(dict(serit=serit, j=j, yon=yon, n=n, mmpx=mmpx, sler=sler, kose_bolum=kose_bolum,
                                     dE=dE, kenar_esigi=float(np.median(d_orta)) + GURULTU_K * gurultu,
                                     ofset=float(np.mean(ofsetler)), P=P, fark_ham=fark_ham))
        if not kayitlar:
            bolgeler[ad] = {"skor": None, "kaynak": "kenar kullanılamadı"}
            continue
        toplanan[ad] = kayitlar

    # 2) Bu görüntünün TABANI: ölçülen tüm kenar şeritlerinin eşiklerinden (şerit türüne göre ayrı) yüzdelik
    #    -> elle sabit sayı yok; kitap/ışık/açı ne olursa olsun taban bu fotoğraftan gelir.
    havuz = {"ic": [], "dis": []}
    for kayitlar in toplanan.values():
        for r in kayitlar:
            havuz[r["serit"]].append(r["kenar_esigi"])
    taban = {s: float(np.percentile(h, TABAN_YUZDELIK)) for s, h in havuz.items() if h}

    # 3) Karar: eşik = max(görüntü tabanı, o kenarın kendi eşiği)
    for ad, kayitlar in toplanan.items():
        skorlar, esikler, renkler = {}, {}, {}
        for r in kayitlar:
            esik = max(taban[r["serit"]], r["kenar_esigi"])
            esikler[f"{r['serit']}_{r['j']}"] = round(esik, 1)
            asinmis = r["kose_bolum"] & (r["dE"] > esik)
            uzunluk = float(r["sler"][asinmis].max() * r["mmpx"]) if asinmis.any() else 0.0
            skorlar[r["serit"]] = max(skorlar.get(r["serit"], 0.0), uzunluk)
            if asinmis.any():                                               # değişen kısmın ortalama renk farkı
                f = np.nanmean(r["fark_ham"][asinmis], axis=0)
                if r["serit"] not in renkler or uzunluk > renkler[r["serit"]]["uzunluk"]:
                    renkler[r["serit"]] = {"uzunluk": uzunluk, "dL": round(float(f[0]), 1),
                                           "renk": round(float(np.hypot(f[1], f[2])), 1)}
            for s in r["sler"][asinmis]:
                q = np.round(r["P"] + s * r["yon"] - r["ofset"] * r["n"]).astype(int)
                harita[q[1], q[0]] = uzunluk
        skor = float(max(skorlar.values()))
        gri_golge = False
        if renkler:                                                         # en uzun değişimin rengine bak
            baskin = renkler[max(renkler, key=lambda k: renkler[k]["uzunluk"])]
            gri_golge = baskin["dL"] < 0 and baskin["renk"] < GRI_GOLGE_C
        bolgeler[ad] = {"skor": 0.0 if gri_golge else skor, "kaynak": "köşe şeridi rengi",
                        "seritler_mm": {k: round(v, 1) for k, v in skorlar.items()},
                        "renk_farki": {k: {"dL": v["dL"], "renk": v["renk"]} for k, v in renkler.items()},
                        "gri_golge": gri_golge, "gri_golge_oncesi_skor": round(skor, 1),
                        "renk_esikleri": esikler,
                        "goruntu_tabani": {k: round(v, 1) for k, v in taban.items()}}

    gecerli = {k: v for k, v in bolgeler.items() if v["skor"] is not None}
    if not gecerli:
        return sonuc(detay="yüzey ölçülemedi", bolgeler=bolgeler)
    en = max(gecerli, key=lambda k: gecerli[k]["skor"])
    return sonuc(gecerli[en]["skor"], "mm", f"köşede renk değişimi en çok {en}: {gecerli[en]['skor']:.1f} mm",
                 harita, bolgeler)
