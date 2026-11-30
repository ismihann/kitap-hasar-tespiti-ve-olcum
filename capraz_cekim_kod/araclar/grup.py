"""
Açı grubu seçimi (30 Kasım).

Her açı grubunun girdisi ve çıktısı ayrı tutulur:
    girdi : vision/<gruplar.X.girdi>/...
    çıktı : capraz_cekim_kod/ciktilar/<grup adı>/{kalibrasyon_hizali, kare_medyan, masa_kitap, olcum, hasar}

Hangi grup çalışacak?
    1) komut satırı:  python adimlar/a05_olcum.py --grup aci_47_derece
    2) yoksa ayarlar.yaml "calisma_grubu"
Hepsini sırayla çalıştırmak için: python hepsini_calistir.py
"""
import json
import sys
from pathlib import Path

import yaml

KOD_KLASORU = Path(__file__).resolve().parent.parent
PROJE_KOKU = KOD_KLASORU.parent
AYARLAR = yaml.safe_load((KOD_KLASORU / "ayarlar.yaml").read_text(encoding="utf-8")) or {}
GRUPLAR = AYARLAR.get("gruplar") or {}

# Alt kapak (ters) çekimde köşe sırası: kitabın üstü görüntünün solunda
TERS_KOSELER = ["sirt_ust", "sirt_alt", "agiz_alt", "agiz_ust"]


def _grup_adi():
    if "--grup" in sys.argv:
        i = sys.argv.index("--grup")
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return AYARLAR.get("calisma_grubu") or next(iter(GRUPLAR), None)


GRUP = _grup_adi()
if GRUP not in GRUPLAR:
    raise SystemExit(f"Grup bulunamadı: {GRUP}. ayarlar.yaml 'gruplar' içindekiler: {list(GRUPLAR)}")

_ayar = GRUPLAR[GRUP]
GIRDI = PROJE_KOKU / "vision" / _ayar["girdi"]
CIKTILAR = KOD_KLASORU / "ciktilar" / GRUP


def _cekim_klasorleri():
    """aciXX_kitap adı -> klasör (alt klasörler dahil)."""
    return {p.parent.name: p.parent for p in GIRDI.rglob("depth_raw_*.png")}


CEKIMLER = _cekim_klasorleri()
ACILAR = _ayar.get("acilar") or sorted(CEKIMLER, key=lambda a: int(a[3:].split("_")[0]))


def kose_isimleri():
    """Genel kose_isimleri + bu gruptaki ters çekimler (olcum.json 'ters': true) otomatik."""
    tablo = dict(AYARLAR.get("kose_isimleri") or {})
    for ad, klasor in CEKIMLER.items():
        bilgi = klasor / "olcum.json"
        if ad not in tablo and bilgi.exists():
            try:
                if json.loads(bilgi.read_text(encoding="utf-8")).get("ters"):
                    tablo[ad] = TERS_KOSELER
            except Exception:
                pass
    return tablo


print(f"== Grup: {GRUP}  ({len(ACILAR)} çekim, girdi: vision/{_ayar['girdi']}, çıktı: ciktilar/{GRUP})")
