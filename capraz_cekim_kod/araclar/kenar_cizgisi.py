"""
"Cetvel" aracı: fotoğrafta bir kenar çizgisini bulur, ona düz bir çizgi (cetvel) uydurur,
her noktanın cetvelden ne kadar saptığını piksel ve mm cinsinden hesaplar.

Kenarın YERİ fotoğraftan bulunur (depth kenarda bulanık, fotoğraf keskin).
"""
import cv2
import numpy as np

from araclar.geometri import isin_duzlem_kesisimi
from araclar.grup import px, ipx

# Piksel ayarları 720p için yazıldı; 1440p'de 2 ile çarpılır (araclar/grup.py). 720p'de değerler aynı.
ADIM_PX = px(2)            # kenar boyunca kaç pikselde bir nokta
PENCERE_PX = ipx(6)        # kaba kenarın ±kaç pikselinde aranır
RENK_PENCERE = ipx(2)      # renk farkı: geçişin iki yanında kaçar piksel ortalaması
CETVEL_ESIK_PX = px(1.5)   # cetvele uyma eşiği
PARALEL_ESIK_PX = px(2.0)  # paralel ikinci çizgi ayıklama eşiği


def gecis_noktalari(gri, a, b, n, bas_px, son_px, en_az_dusus=30, adim_px=ADIM_PX, dis_en_fazla=140, ic_en_az=0):
    """
    a -> b boyunca her adim_px'te bir, n yönünde [bas_px, son_px] aralığında
    "parlaktan koyuya" en güçlü geçişi bulur.
    Geçişin hemen dışı (3 piksel) dis_en_fazla'dan koyu değilse nokta kabul edilmez
    (ör. kitabın arkasında açık renkli zemin/kutu varsa yanlış geçiş yakalanmasın).
    Geçişin hemen içi (3 piksel) ic_en_az'dan parlak değilse de kabul edilmez
    (ör. kapağın üstündeki koyu şerit/lastik kenarı şaşırtmasın).
    Dönüş: t (0..1, kenar boyunca konum) ve noktalar (N, 2); geçiş zayıfsa nokta NaN.
    """
    uzunluk = np.linalg.norm(b - a)
    tler = np.linspace(0, 1, max(int(uzunluk / adim_px), 2))
    dler = np.arange(bas_px, son_px + 1)
    noktalar = np.full((len(tler), 2), np.nan)
    for i, t in enumerate(tler):
        hat = (a + t * (b - a))[None, :] + dler[:, None] * n[None, :]
        xi = np.round(hat[:, 0]).astype(int)
        yi = np.round(hat[:, 1]).astype(int)
        icinde = (xi >= 0) & (xi < gri.shape[1]) & (yi >= 0) & (yi < gri.shape[0])
        if icinde.sum() < len(dler):
            continue
        deger = gri[yi, xi]
        dusus = deger[:-1] - deger[1:]                  # bir sonraki piksele geçince ne kadar karardı
        en = int(np.argmax(dusus))
        disari = deger[en + 1: en + 4]
        iceri = deger[max(0, en - 2): en + 1]
        if (dusus[en] >= en_az_dusus and len(disari) and disari.mean() <= dis_en_fazla
                and iceri.mean() >= ic_en_az):
            noktalar[i] = hat[en] + 0.5 * n             # geçiş iki pikselin arasında
    return tler, noktalar


def cetvel_uydur(noktalar, esik_px=CETVEL_ESIK_PX, deneme=300, tohum=0):
    """Noktalara RANSAC ile düz çizgi uydurur. Dönüş: (çizgi üstünde bir nokta, birim yön)."""
    P = noktalar[np.isfinite(noktalar[:, 0])]
    if len(P) < 10:
        return None
    rng = np.random.default_rng(tohum)
    en_iyi = None
    for _ in range(deneme):
        i, j = rng.choice(len(P), 2, replace=False)
        yon = P[j] - P[i]
        if np.linalg.norm(yon) < 1e-6:
            continue
        yon = yon / np.linalg.norm(yon)
        dik = np.array([-yon[1], yon[0]])
        uyan = np.abs((P - P[i]) @ dik) < esik_px
        if en_iyi is None or uyan.sum() > en_iyi.sum():
            en_iyi = uyan
    Q = P[en_iyi]                                        # uyanlarla en küçük kareler (SVD)
    merkez = Q.mean(axis=0)
    _, _, vt = np.linalg.svd(Q - merkez)
    return merkez, vt[0]


def sapmalar_px(noktalar, cetvel, n):
    """Her noktanın cetvele işaretli uzaklığı (piksel). + = n yönünde (dışarı), - = içeri."""
    merkez, yon = cetvel
    dik = np.array([-yon[1], yon[0]])
    if dik @ n < 0:
        dik = -dik
    return (noktalar - merkez) @ dik


def piksel_mm(noktalar, n, kamera, duzlem_normal, duzlem_merkez):
    """Her noktada n yönündeki 1 pikselin, verilen düzlem üzerinde kaç mm'ye denk geldiği."""
    olcek = np.full(len(noktalar), np.nan)
    gecerli = np.isfinite(noktalar[:, 0])
    if gecerli.sum() == 0:
        return olcek
    p0 = isin_duzlem_kesisimi(noktalar[gecerli], kamera, duzlem_normal, duzlem_merkez)
    p1 = isin_duzlem_kesisimi(noktalar[gecerli] + n, kamera, duzlem_normal, duzlem_merkez)
    olcek[gecerli] = np.linalg.norm(p1 - p0, axis=1)
    return olcek


def medyan_yumusat(x, pencere=5):
    """Tek tük hatalı noktalar için kayan medyan (NaN'ları atlar)."""
    y = np.full(len(x), np.nan)
    h = pencere // 2
    for i in range(len(x)):
        p = x[max(0, i - h): i + h + 1]
        if np.isfinite(p).sum() >= 3:
            y[i] = np.nanmedian(p)
    return y


# ---------------------------------------------------------------------------------------------
# Kenar noktalarını bulma: kaba yer (a05 kenar çizgisi) + fotoğrafta tam nokta
# ---------------------------------------------------------------------------------------------

def _hat(a, b, n, t, dler, boyut):
    """a->b kenarının t noktasından n yönünde dler kadar giden piksel hattı (sınır dışına taşarsa None)."""
    hat = (a + t * (b - a))[None, :] + dler[:, None] * n[None, :]
    xi = np.round(hat[:, 0]).astype(int)
    yi = np.round(hat[:, 1]).astype(int)
    if xi.min() < 0 or yi.min() < 0 or xi.max() >= boyut[1] or yi.max() >= boyut[0]:
        return None, None, None
    return hat, xi, yi


def kenar_noktalari(lab, a, b, n, tur, pencere=PENCERE_PX, adim_px=ADIM_PX):
    """
    Üst kapağın kenar noktalarını bulur (her adim_px'te bir).

    A) Kaba yer: a -> b çizgisi. Bu, a05'in bulduğu kenar çizgisidir: derinlikten çıkan kitap
       maskesinden başlayıp fotoğrafla düzeltilmiş, en dıştaki doğru. Arama bu çizginin
       ±pencere px çevresinde yapılır (kapağın içindeki baskılar ve dışarıdaki zemin dokusu karışmaz).
    B) Tam yer (FOTOĞRAF, her nokta için ayrı):
         tur 1 (kapak -> zemin)   : rengin belirgin değiştiği yerlerin EN DIŞTAKİ (Lab: gri + renk).
                                    Arkadaki zeminin rengine bakılmaz (masa da olabilir, yer döşemesi de).
                                    Kapak kenarında koyu bir bant varsa bandın dış çizgisi seçilir.
         tur 2 (kapak -> yan yüz) : parlaklıkta en sert düşüş (parlak kapak -> gölgedeki sayfalar).
    Dönüş: t (0..1) ve noktalar (N, 2); bulunamazsa NaN.
    """
    uzunluk = np.linalg.norm(b - a)
    tler = np.linspace(0, 1, max(int(uzunluk / adim_px), 2))
    r = RENK_PENCERE                                    # 720p: 2 piksel
    dler = np.arange(-pencere - r, pencere + r + 1)
    noktalar = np.full((len(tler), 2), np.nan)

    for i, t in enumerate(tler):
        hat, xi, yi = _hat(a, b, n, t, dler, lab.shape)
        if hat is None:
            continue
        renk = lab[yi, xi]
        if tur == 1:
            secilen = None
            for k in range(r, len(dler) - r):
                fark = np.linalg.norm(renk[k - r:k].mean(axis=0) - renk[k:k + r].mean(axis=0))
                if fark >= 20:
                    secilen = k                             # en dıştakini tutmak için devam
            if secilen is not None:
                noktalar[i] = hat[secilen] - 0.5 * n
        else:
            L = renk[:, 0]
            dusus = [L[k - r:k].mean() - L[k:k + r].mean() for k in range(r, len(dler) - r)]
            en = int(np.argmax(dusus))
            if dusus[en] >= 20:
                noktalar[i] = hat[r + en] - 0.5 * n
    return tler, noktalar


def paralel_cizgiyi_ayikla(noktalar, cetvel, n, esik_px=PARALEL_ESIK_PX, en_az_oran=0.15, en_fazla_aci=3.0):
    """
    Bazı kenar noktaları gerçek kenar yerine ona PARALEL ikinci bir çizgiye (ör. kapak kenarındaki
    baskı bandının iç sınırı) oturmuş olabilir. Gerçek bir hasar kenar boyunca uzun, düz ve paralel
    bir çizgi oluşturmaz; baskı bandı oluşturur. Bu fonksiyon:
      1) Cetvele uymayan noktalara ikinci bir cetvel uydurur
      2) İkinci cetvel birinciye paralelse ve noktaların en az %15'ini taşıyorsa -> bu bir baskı çizgisidir
      3) İki çizgiden DIŞTAKİNİ gerçek kenar sayar, içteki çizginin noktalarını atar (NaN)
    Dönüş: (noktalar, cetvel) - değişmemiş ya da ayıklanmış
    """
    s = sapmalar_px(noktalar, cetvel, n)
    gecerli = np.isfinite(s)
    disari = gecerli & (np.abs(s) > esik_px)
    if disari.sum() < en_az_oran * gecerli.sum() or disari.sum() < 10:
        return noktalar, cetvel

    ikinci = cetvel_uydur(np.where(disari[:, None], noktalar, np.nan))
    if ikinci is None:
        return noktalar, cetvel
    aci = np.degrees(np.arccos(min(1.0, abs(float(cetvel[1] @ ikinci[1])))))
    s2 = sapmalar_px(noktalar, ikinci, n)
    ikinciye_uyan = gecerli & (np.abs(s2) <= esik_px)
    if aci > en_fazla_aci or ikinciye_uyan.sum() < en_az_oran * gecerli.sum():
        return noktalar, cetvel

    # İki paralel çizgi var: hangisi dışarıda? (n yönünde daha ileride olan)
    ikinci_disarida = np.nanmedian(s[ikinciye_uyan]) > 0
    temiz = noktalar.copy()
    if ikinci_disarida:
        birinciye_uyan = gecerli & (np.abs(s) <= esik_px)
        temiz[birinciye_uyan & ~ikinciye_uyan] = np.nan
        return temiz, ikinci
    temiz[ikinciye_uyan] = np.nan
    return temiz, cetvel

