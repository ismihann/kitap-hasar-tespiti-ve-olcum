"""
Alttaki kapağın köşeleri (15 Aralık): masaya yatan kapağın köşesi eksik / ezik mi?

Çapraz çekimde kamera kitabın yan yüzlerini de görür: alttaki kapağın kameraya bakan köşeleri
görüntüde, kitabın masaya değdiği yerde durur. Üst kapak kontrolleri buraya bakmaz.

Yöntem:
  1) Üst kapağın 3D köşeleri masa düzlemine indirilir -> alttaki kapağın 3D köşeleri.
     Görüntüye izdüşürülür; üst kapağın arkasında kalan köşeler (görünmeyenler) atlanır.
  2) Her görünen köşede kitabın masaya karşı dış çizgisi (siluet) bulunur:
     köşeden çıkan 3 kenardan (iki alt kenar + dikey kenar) masayı çevreleyen ikisi siluettir.
     Eşik: köşe çevresinde Otsu (kitap / masa), sonra masa seviyesine yaklaştırılır
     (koyu sayfalar / gölge kitap tarafında kalsın diye).
  3) Bu iki kenarın köşeden UZAK kısmına (sağlam kısım) birer düz çizgi uydurulur.
     Kesişimleri = köşenin OLMASI GEREKEN yeri (E).
  4) Gürültü: sınır noktalarının bu düz çizgilerden sapması -> sigma = 1.4826 * MAD (mm).
  5) E çevresinde (15 mm) olması gerekip de masa görünen alan = eksik alan (mm2).
     Ortalama eksik derinlik = eksik alan / 15 mm.
  6) Skor = eksik derinlik / sigma  ("gürültünün kaç katı"). Skor > k (ayarlar: hasar_esikleri.alt_kose) -> VAR.
     Eşik her köşede o kenarın kendi gürültüsüne göre değişir.

Bölge adları: "alt_kose_0".."alt_kose_3" (görüntüdeki K0..K3'ün altındaki köşe).
a06 bunları "alttaki_kapak_<köşe adı>" yapar (ör. alttaki_kapak_agiz_ust_kose).
Not: alttaki kapak = normal çekimde kitabın alt kapağı, ters çekimde üst kapağı.
Eşikler 3 kitaba bakılarak seçildi (15 Aralık) -> yeni kitaplarla doğrulanacak.
"""
import cv2
import numpy as np

from araclar.hasar.ortak import sonuc
from araclar.grup import px, ipx

PENCERE = ipx(50)              # köşe çevresinde Otsu penceresi (yarıçap, px; 720p: 50)
TARAMA = ipx(25)               # sınırı ararken kenara dik tarama (± px; 720p: 25)
ADIM = px(0.5)                # tarama adımı (720p: 0.5 px)
MASAYA_YAKIN = 0.35           # eşik = masa + 0.35 * (Otsu - masa)
DIKEY_ARALIK_MM = (20, None)  # dikey kenarda cetvel: köşeden 20 mm ... kenarın %80'i
ALT_ARALIK_MM = (30, 90)      # alt kenarda cetvel: köşeden 30-90 mm (en fazla kenarın %60'ı)
EN_AZ_NOKTA = 6
AYIKLA_PX = px(2.5)           # cetvelden bu kadar uzak noktalar atılır, cetvel yeniden uydurulur
YARICAP_MM = 15.0             # eksik alanın arandığı daire
GURULTU_TABANI_MM = 0.1       # kenar çok düz ölçülürse gürültü 0 çıkmasın
UC_TARAMA_PX = ipx(40)


def _izdusur(P, kamera):
    K = np.array([[kamera["fx"], 0, kamera["cx"]], [0, kamera["fy"], kamera["cy"]], [0, 0, 1]])
    D = np.array(kamera["bozulma_katsayilari"])
    return cv2.projectPoints(np.asarray(P, float), np.zeros(3), np.zeros(3), K, D)[0].reshape(-1, 2)


def _sinir_bul(V, esik, p0, nrm):
    """p0'dan kenara dik (nrm = masa tarafı) tarayıp kitap -> masa geçişini bul."""
    s = np.arange(-TARAMA, TARAMA + 1)
    pts = p0[None, :] + s[:, None] * nrm[None, :]
    x = np.clip(pts[:, 0].round().astype(int), 0, V.shape[1] - 1)
    y = np.clip(pts[:, 1].round().astype(int), 0, V.shape[0] - 1)
    b = V[y, x] > esik
    idx = np.where(b[:-1] & ~b[1:])[0]
    if len(idx) == 0:
        return None
    return p0 + (s[idx[-1]] + 0.5) * nrm


def _cizgi(pts):
    m = pts.mean(0)
    _, _, vt = np.linalg.svd(pts - m)
    return m, vt[0]


def _kesisim(m1, d1, m2, d2):
    A = np.array([d1, -d2]).T
    t = np.linalg.lstsq(A, m2 - m1, rcond=None)[0]
    return m1 + t[0] * d1


def _kose_olc(V, c, pu, pb, U, B):
    yon = {"once": pb[(c - 1) % 4], "sonra": pb[(c + 1) % 4], "dikey": pu[c]}
    uz3 = {"once": np.linalg.norm(B[c] - B[(c - 1) % 4]), "sonra": np.linalg.norm(B[c] - B[(c + 1) % 4]),
           "dikey": np.linalg.norm(B[c] - U[c])}
    dirs = {k: (v - pb[c]) / np.linalg.norm(v - pb[c]) for k, v in yon.items()}
    ang = {k: np.arctan2(d[1], d[0]) for k, d in dirs.items()}
    ks = sorted(ang, key=ang.get)
    a = [ang[x] for x in ks]
    bosluk = [(a[(i + 1) % 3] - a[i]) % (2 * np.pi) for i in range(3)]
    i = int(np.argmax(bosluk))
    e1, e2 = ks[i], ks[(i + 1) % 3]                              # masayı çevreleyen iki kenar = siluet
    disari = np.array([np.cos(a[i] + bosluk[i] / 2), np.sin(a[i] + bosluk[i] / 2)])

    x0, y0 = int(pb[c][0]), int(pb[c][1])
    loc = V[max(0, y0 - PENCERE):y0 + PENCERE, max(0, x0 - PENCERE):x0 + PENCERE]
    if loc.size == 0:
        return None
    t0, _ = cv2.threshold(loc.astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    masa = np.median(loc[loc < t0]) if (loc < t0).any() else 0
    esik = masa + MASAYA_YAKIN * (t0 - masa)

    cizgiler, gurultu = {}, []
    for e in (e1, e2):
        d = dirs[e]
        L = np.linalg.norm(yon[e] - pb[c])
        mmpx = uz3[e] / L
        nrm = np.array([-d[1], d[0]])
        if nrm @ disari < 0:
            nrm = -nrm
        if e == "dikey":
            bas, son = DIKEY_ARALIK_MM[0] / mmpx, 0.8 * L
        else:
            bas, son = ALT_ARALIK_MM[0] / mmpx, min(0.6 * L, ALT_ARALIK_MM[1] / mmpx)
        pts = [q for s in np.arange(bas, son, ADIM) if (q := _sinir_bul(V, esik, pb[c] + s * d, nrm)) is not None]
        if len(pts) < EN_AZ_NOKTA:
            return None
        pts = np.array(pts)
        m, dd = _cizgi(pts)
        r = (pts - m) @ np.array([-dd[1], dd[0]])
        m, dd = _cizgi(pts[np.abs(r) < AYIKLA_PX])
        r2 = (pts - m) @ np.array([-dd[1], dd[0]])
        gurultu.append(np.abs(r2 - np.median(r2)) * mmpx)
        cizgiler[e] = (m, dd, nrm, mmpx)

    E = _kesisim(cizgiler[e1][0], cizgiler[e1][1], cizgiler[e2][0], cizgiler[e2][1])
    mmpx = np.mean([cizgiler[e][3] for e in cizgiler])
    sigma = max(1.4826 * float(np.median(np.concatenate(gurultu))), GURULTU_TABANI_MM)

    # Eksik alan: E çevresinde, iki cetvelin kitap tarafında kalıp da masa görünen pikseller
    R = int(YARICAP_MM / mmpx) + 2
    ys, xs = np.mgrid[-R:R + 1, -R:R + 1]
    P = np.stack([xs.ravel() + E[0], ys.ravel() + E[1]], 1)
    daire = np.hypot(xs.ravel(), ys.ravel()) <= YARICAP_MM / mmpx
    kama = np.ones(len(P), bool)
    for e in (e1, e2):
        m, dd, nrm, _ = cizgiler[e]
        kama &= ((P - m) @ nrm) < 0
    X = np.clip(P[:, 0].round().astype(int), 0, V.shape[1] - 1)
    Y = np.clip(P[:, 1].round().astype(int), 0, V.shape[0] - 1)
    eksik_mm2 = float((daire & kama & ~(V[Y, X] > esik)).sum() * mmpx ** 2)
    derinlik = eksik_mm2 / YARICAP_MM

    # Bilgi için: köşe ucu E'den kaç mm içeride (karara girmiyor)
    uc = UC_TARAMA_PX
    for s in np.arange(0, UC_TARAMA_PX, ADIM):
        q = E - s * disari
        if V[min(max(int(round(q[1])), 0), V.shape[0] - 1), min(max(int(round(q[0])), 0), V.shape[1] - 1)] > esik:
            uc = s
            break

    return {"skor": derinlik / sigma, "eksik_alan_mm2": round(eksik_mm2, 1), "eksik_derinlik_mm": round(derinlik, 2),
            "gurultu_mm": round(sigma, 3), "uc_mm": round(float(uc * mmpx), 1),
            "_cizim": (E, [(cizgiler[e][0], cizgiler[e][1]) for e in (e1, e2)])}


def alt_kose(kitap):
    U = np.asarray(kitap["koseler_3d"], float)
    n, p = kitap["masa_normal"], kitap["masa_merkez"]
    B = U - ((U - p) @ n)[:, None] * n                       # masa düzlemine indirilmiş köşeler
    pu, pb = _izdusur(U, kitap["kamera"]), _izdusur(B, kitap["kamera"])
    V = cv2.GaussianBlur(kitap["rgb"].max(axis=2), (3, 3), 0)
    ust = pu.astype(np.float32).reshape(-1, 1, 2)

    bolgeler, cizim = {}, kitap["rgb"].copy()
    for c in range(4):
        if cv2.pointPolygonTest(ust, (float(pb[c][0]), float(pb[c][1])), True) > -px(3):
            continue                                             # üst kapağın arkasında: görünmüyor
        r = _kose_olc(V, c, pu, pb, U, B)
        if r is None:
            bolgeler[f"alt_kose_{c}"] = {"skor": None}
            continue
        E, cz = r.pop("_cizim")
        for m, dd in cz:
            cv2.line(cizim, tuple((m - px(150) * dd).astype(int)), tuple((m + px(150) * dd).astype(int)), (0, 255, 0), 1)
        cv2.circle(cizim, tuple(E.astype(int)), 4, (0, 0, 255), -1)
        cv2.putText(cizim, f"{r['skor']:.1f}", tuple((E + px(8)).astype(int)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        bolgeler[f"alt_kose_{c}"] = r

    skorlar = [b["skor"] for b in bolgeler.values() if b["skor"] is not None]
    if not skorlar:
        return dict(sonuc(None, "x gürültü", "alttaki kapağın köşesi görünmüyor / ölçülemedi", None, bolgeler or None),
                    kontrol=cizim)
    en = max(bolgeler, key=lambda k: bolgeler[k]["skor"] if bolgeler[k]["skor"] is not None else -1)
    detay = (f"en büyük: {en} eksik {bolgeler[en]['eksik_alan_mm2']} mm2 (derinlik {bolgeler[en]['eksik_derinlik_mm']} mm, "
             f"gürültü {bolgeler[en]['gurultu_mm']} mm)")
    return dict(sonuc(max(skorlar), "x gürültü", detay, None, bolgeler), kontrol=cizim)
