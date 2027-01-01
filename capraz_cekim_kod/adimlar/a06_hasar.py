"""
a06_hasar.py
Her açı için 6 hasar fonksiyonunu (burkulma, ezilme, köşe-kenar, köşe ucu, yüzey, alttaki kapağın köşeleri) çalıştırır, eşiklerle karar verir, sonuçları kaydeder.
Girdi : ciktilar/kare_medyan, ciktilar/masa_kitap, ciktilar/olcum
Çıktı : ciktilar/hasar/aciXX/{hasar.json, <hasar>_harita.jpg, bolgeler.jpg}
        ciktilar/hasar/tahminler.json   (kör değerlendirme için TÜM tahminler tek dosyada)
"""
import sys
import json
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from araclar.dosya import resim_oku, resim_yaz
from araclar.geometri import piksel_isinlari, nokta_bulutu
from araclar.hasar import burkulma, ezilme, kose_kenar, kose_ucu, yuzey, alt_kose
from araclar.bolgeler import bolgeleri_ayir, bolgeleri_ciz

import cv2
import numpy as np
import yaml

# ---- Yollar ve ayarlar ----
KOD_KLASORU = Path(__file__).resolve().parent.parent
from araclar.grup import GIRDI as GRUP_GIRDI, CIKTILAR, ACILAR as GRUP_ACILAR, kose_isimleri, okunur_ad, KALIBRASYON
MEDYAN = CIKTILAR / "kare_medyan"
MASA_KITAP = CIKTILAR / "masa_kitap"
OLCUM = CIKTILAR / "olcum"
CIKTI = CIKTILAR / "hasar"

ayarlar = yaml.safe_load((KOD_KLASORU / "ayarlar.yaml").read_text(encoding="utf-8")) or {}
ACILAR = GRUP_ACILAR
kamera = json.loads(KALIBRASYON.read_text(encoding="utf-8"))["rgb"]      # grubun çözünürlüğüne göre

# Eşikler: ayarlar.yaml'da "hasar_esikleri" varsa onlar, yoksa bu başlangıç değerleri
ESIKLER = {"burkulma": 3.0, "ezilme": 2.0, "kose_kenar": 50.0, "kose_ucu": 2.5, "yuzey": 5.0, "alt_kose": 2.0}
ESIKLER.update(ayarlar.get("hasar_esikleri") or {})

HASARLAR = {"burkulma": burkulma, "ezilme": ezilme, "kose_kenar": kose_kenar, "kose_ucu": kose_ucu, "yuzey": yuzey,
            "alt_kose": alt_kose}

# Köşe isimleri: görüntüdeki K0..K3 -> kitaptaki gerçek köşe (ayarlar.yaml "kose_isimleri")
KOSE_ISIMLERI = kose_isimleri()               # + ters çekimler olcum.json'dan


def isim_tablosu(aci):
    """Bu açı için bölge adı çeviri tablosu: kose_0 -> sirt_alt_kose, kenar_0 -> sirt_kenar ...
    Kenar j, K(j) ile K(j+1) arasındadır; adı iki köşenin ortak kelimesinden çıkar."""
    koseler = KOSE_ISIMLERI.get(aci) or KOSE_ISIMLERI.get("varsayilan")
    if not koseler:
        return {}                                          # tablo yoksa eski adlar kalır
    tablo = {"orta": "orta"}
    for i in range(4):
        tablo[f"kose_{i}"] = f"{koseler[i]}_kose"
        a, b = koseler[i].split("_"), koseler[(i + 1) % 4].split("_")
        ortak = [k for k in a if k in b][0]                # sirt_alt + sirt_ust -> "sirt"
        tablo[f"kenar_{i}"] = f"{ortak}_kenar"
    return tablo


def adlari_cevir(metin, tablo):
    """Bir yazının içindeki kose_0 / kenar_2 gibi adları gerçek adlarla değiştirir."""
    for eski, yeni in tablo.items():
        if eski != "orta":
            metin = metin.replace(eski, yeni)
    return metin


def kitap_verisini_yukle(aci, isinlar):
    """a03-a05 çıktılarını tek bir 'kitap' sözlüğünde toplar (hasar fonksiyonlarının girdisi)."""
    rgb = resim_oku(MEDYAN / okunur_ad(aci) / "rgb.png")
    depth = resim_oku(MEDYAN / okunur_ad(aci) / "depth_medyan.png", cv2.IMREAD_UNCHANGED)
    masa = json.loads((MASA_KITAP / okunur_ad(aci) / "masa_duzlemi.json").read_text(encoding="utf-8"))
    olcum = json.loads((OLCUM / okunur_ad(aci) / "olcum.json").read_text(encoding="utf-8"))
    return {
        "aci": aci,
        "rgb": rgb,
        "depth": depth,
        "noktalar": nokta_bulutu(depth, isinlar),
        "yukseklik": np.load(MASA_KITAP / okunur_ad(aci) / "yukseklik.npy"),
        "kitap_maske": resim_oku(MASA_KITAP / okunur_ad(aci) / "kitap_maske.png", cv2.IMREAD_GRAYSCALE),
        "kapak_maske": resim_oku(OLCUM / okunur_ad(aci) / "kapak_maske.png", cv2.IMREAD_GRAYSCALE),
        "masa_normal": np.array(masa["normal"]),
        "masa_merkez": np.array(masa["merkez_mm"]),
        "kapak_normal": np.array(olcum["kapak_normal"]),
        "kapak_merkez": np.array(olcum["kapak_merkez_mm"]),
        "koseler_piksel": np.array(olcum["koseler_piksel"]),
        "koseler_3d": np.array(olcum["koseler_3d_mm"]),
        "kalinlik": olcum["kalinlik_mm"],
        "kamera": kamera,
    }


def karar_ver(ad, skor, esik=None):
    """Bir skoru eşikle karşılaştırır. Fonksiyon kendi (görüntüye göre) eşiğini verdiyse o kullanılır."""
    if skor is None:
        return "hesaplanmadı"
    return "VAR" if skor > (ESIKLER[ad] if esik is None else esik) else "yok"


def harita_ciz(rgb, harita, sinir=10.0):
    """Sapma haritasını (mm, NaN = boş) RGB üstüne renkli bindirir: mavi = çukur, kırmızı = kalkık."""
    gecerli = ~np.isnan(harita)
    normal = np.clip((np.nan_to_num(harita) + sinir) / (2 * sinir) * 255, 0, 255).astype(np.uint8)
    renkli = cv2.applyColorMap(normal, cv2.COLORMAP_JET)
    sonuc = rgb.copy()
    sonuc[gecerli] = (0.3 * rgb[gecerli] + 0.7 * renkli[gecerli]).astype(np.uint8)
    return sonuc


tum_tahminler = {"tarih": datetime.now().isoformat(timespec="seconds"), "esikler": ESIKLER, "acilar": {}}
isinlar = None
for aci in ACILAR:
    if isinlar is None:                                   # görüntü boyutu dosyadan (eskiden 1280x720 sabitti)
        h, w = resim_oku(MEDYAN / okunur_ad(aci) / "rgb.png").shape[:2]
        isinlar = piksel_isinlari(kamera, w, h)
    kitap = kitap_verisini_yukle(aci, isinlar)
    hedef = CIKTI / okunur_ad(aci)
    hedef.mkdir(parents=True, exist_ok=True)

    # Kapağı bölgelere ayır (4 köşe + 4 kenar + orta) ve kontrol görüntüsünü kaydet
    kitap["bolgeler"] = bolgeleri_ayir(kitap)
    resim_yaz(hedef / "bolgeler.jpg", bolgeleri_ciz(kitap["rgb"], kitap["bolgeler"], kitap["koseler_piksel"]))

    sonuclar = {}
    for ad, fonksiyon in HASARLAR.items():
        s = fonksiyon(kitap)
        if s["harita"] is not None:                       # haritayı resim olarak kaydet, json'a koyma
            resim_yaz(hedef / f"{ad}_harita.jpg", harita_ciz(kitap["rgb"], s["harita"]))
        if s.get("kontrol") is not None:                  # hazır kontrol görüntüsü (alt_kose)
            resim_yaz(hedef / f"{ad}_kontrol.jpg", s["kontrol"])

        # Bölge bölge karar (fonksiyon bölge sonucu verdiyse)
        bolgeler = None
        if s["bolgeler"] is not None:
            bolgeler = {}
            for bolge_adi, b in s["bolgeler"].items():
                bolgeler[bolge_adi] = dict(b, karar=karar_ver(ad, b["skor"], s.get("esik")))

        # Görüntü adlarını (kose_0 ...) kitaptaki gerçek adlara çevir
        tablo = isim_tablosu(aci)
        if bolgeler is not None and tablo:
            # alt_kose_i -> alttaki_kapak_<K_i'nin köşe adı> (aynı dikey kenarın altındaki köşe)
            bolgeler = {(f"alttaki_kapak_{tablo[b[4:]]}" if b.startswith("alt_kose_") else tablo[b]): v
                        for b, v in bolgeler.items()}
        detay = adlari_cevir(s["detay"], tablo) if isinstance(s["detay"], str) else s["detay"]

        hasarli_bolgeler = [b for b, v in (bolgeler or {}).items() if v["karar"] == "VAR"]
        sonuclar[ad] = {"skor": s["skor"], "birim": s["birim"], "detay": detay,
                        "karar": karar_ver(ad, s["skor"], s.get("esik")),
                        "esik": s.get("esik", ESIKLER[ad]),
                        "hasarli_bolgeler": hasarli_bolgeler,
                        "bolgeler": bolgeler}

    (hedef / "hasar.json").write_text(json.dumps(sonuclar, indent=2, ensure_ascii=False), encoding="utf-8")
    tum_tahminler["acilar"][aci] = sonuclar
    tum_tahminler.setdefault("cikti_adlari", {})[aci] = okunur_ad(aci)
    tum_tahminler.setdefault("isim_tablolari", {})[aci] = isim_tablosu(aci)

    ozet = ", ".join(f"{ad}: {v['karar']}"
                     + (f" ({v['skor']:.1f} {v['birim']})" if v["skor"] is not None else "")
                     + (f" -> {', '.join(v['hasarli_bolgeler'])}" if v["hasarli_bolgeler"] else "")
                     for ad, v in sonuclar.items())
    print(f"{okunur_ad(aci)} ({aci}): {ozet}")

(CIKTI / "tahminler.json").write_text(json.dumps(tum_tahminler, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"✅ Bitti -> {CIKTI}")
