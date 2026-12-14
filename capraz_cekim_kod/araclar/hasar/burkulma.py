"""
Burkulma: Kapak (ve özellikle köşeler/kenarlar) yumuşakça bükülmüş mü?
Kapağın ortasından düzlem uydur, her noktanın bu düzlemden sapmasını hesapla,
sapmayı HER BÖLGE için ayrı skorla (4 köşe + 4 kenar + orta).
"""
import cv2
import numpy as np

from araclar.geometri import ransac_duzlem, duzleme_yukseklik
from araclar.hasar.ortak import sonuc, kenar_payini_olc
from araclar.grup import ipx, alan

KOYU_SINIR = 80        # gri değeri bundan küçük pikseller skora girmez (koyu baskı depth'i şaşırtıyor)
EN_AZ_PIKSEL = alan(100)   # bir bölgede bundan az güvenilir piksel varsa o bölge "hesaplanamadı" (720p: 100)
IC_PAY = ipx(30)           # düzlem için kapak kenarlarından içeri aşındırma (720p: 30 px)

# Eşik görüntüye göre (30 Kasım): bir bölge, AYNI fotoğraftaki diğer bölgelerden belirgin yüksekse burkulma.
#   eşik = bölge skorlarının ortancası + K * 1.4826 * MAD   (MAD en az 0.05 mm sayılır)
# Derinlik titrek olan fotoğrafta bütün bölgeler yüksek çıkar -> eşik kendiliğinden yükselir.
# 5 açı grubu (54 çekim): K >= 10'da turkuaz sırt-üst köşedeki 4 yanlış alarm kalkıyor, başka değişiklik yok.
# Not: veride gerçek bükülme örneği yok; büyük bükülmeyi yakaladığı ayrıca test edilmeli.
GURULTU_K = 10.0
EN_AZ_MAD_MM = 0.05
try:
    import yaml
    from pathlib import Path as _P
    _a = (yaml.safe_load((_P(__file__).resolve().parents[2] / "ayarlar.yaml").read_text(encoding="utf-8")) or {}).get("burkulma_uyarlamali") or {}
    GURULTU_K = float(_a.get("k", GURULTU_K))
except Exception:
    pass


def burkulma(kitap):
    # 0) Koyu pikseller: gri değeri sınırın altında olanlar
    gri = cv2.cvtColor(kitap["rgb"], cv2.COLOR_BGR2GRAY)
    koyu = gri < KOYU_SINIR

    # 1) İç bölge: kapak maskesini kenarlarından içeri aşındır
    cekirdek = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (IC_PAY, IC_PAY))
    ic_bolge = cv2.erode(kitap["kapak_maske"], cekirdek)

    # 2) İç bölgedeki (koyu olmayan) 3D noktalara düzlem uydur  ("düz cam")
    secilen = (ic_bolge > 0) & (kitap["depth"] > 0) & ~koyu
    normal, merkez, uyan = ransac_duzlem(kitap["noktalar"][secilen], 3.0)

    # 3) Kapağın her noktasının bu düzleme uzaklığı = sapma haritası (mm, + yukarı / - aşağı)
    sapma = duzleme_yukseklik(kitap["noktalar"], normal, merkez).astype(np.float32)

    # 4) Kapak dışını ve depth'i bilinmeyenleri boş (NaN) yap
    sapma[(kitap["kapak_maske"] == 0) | (kitap["depth"] == 0)] = np.nan

    # 5) Kenar payı: kenardaki bulanık şeridin genişliğini bu görüntüde ölç (sabit sayı yok)
    bilinen = ~koyu & ~np.isnan(sapma)
    kenar_payi, kenar_olcumu = kenar_payini_olc(sapma, kitap["kapak_maske"], bilinen)

    #    Güvenilir pikseller: kenara en az kenar_payi uzak, koyu olmayan, değeri bilinen
    kenara_uzaklik = cv2.distanceTransform(kitap["kapak_maske"], cv2.DIST_L2, 5)
    guvenilir = (kenara_uzaklik >= kenar_payi) & bilinen

    # 6) Her bölge için ayrı skor
    bolge_sonuclari = {}
    for ad, bolge in kitap["bolgeler"].items():
        degerler = sapma[bolge & guvenilir]
        if len(degerler) < EN_AZ_PIKSEL:
            bolge_sonuclari[ad] = {"skor": None, "yon": "", "piksel": int(len(degerler))}
            continue
        skor = float(np.percentile(np.abs(degerler), 98))          # bölgedeki en büyük sapmalar
        en_buyukler = degerler[np.abs(degerler) >= skor]            # o en büyük sapmalar yukarı mı aşağı mı?
        yon = "yukarı" if np.mean(en_buyukler) > 0 else "aşağı"
        bolge_sonuclari[ad] = {"skor": skor, "yon": yon, "piksel": int(len(degerler))}

    # 7) Bu görüntünün eşiği: bölge skorlarının ortancası + K * gürültü
    gecerli = {ad: s for ad, s in bolge_sonuclari.items() if s["skor"] is not None}
    skorlar = np.array([v["skor"] for v in gecerli.values()])
    ortanca = float(np.median(skorlar))
    oynama = max(1.4826 * float(np.median(np.abs(skorlar - ortanca))), EN_AZ_MAD_MM)
    esik = ortanca + GURULTU_K * oynama

    # 8) Genel skor: en kötü bölge
    en_kotu = max(gecerli, key=lambda ad: gecerli[ad]["skor"])
    genel = gecerli[en_kotu]["skor"]
    detay = (f"en büyük sapma {en_kotu} bölgesinde ≈ {genel:.1f} mm ({gecerli[en_kotu]['yon']}), "
             f"kenar payı {kenar_payi} px, görüntü eşiği {esik:.1f} mm")

    s = sonuc(genel, "mm", detay, sapma, bolge_sonuclari)
    s["esik"] = esik                          # a06 kararı bu eşikle verir (sabit eşik yerine)
    s["esik_hesabi"] = {"ortanca_mm": round(ortanca, 2), "oynama_mm": round(oynama, 2), "k": GURULTU_K}
    s["kenar_payi_px"] = kenar_payi          # ezilme de aynı payı kullanır
    s["kenar_olcumu"] = kenar_olcumu
    return s
