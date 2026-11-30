"""
hepsini_calistir.py  (30 Kasım)
Tüm açı gruplarını sırayla çalıştırır: her grup için a02 -> a06.
Çıktılar: capraz_cekim_kod/ciktilar/<grup adı>/...

Kullanım:
    python capraz_cekim_kod/hepsini_calistir.py                         # bütün gruplar
    python capraz_cekim_kod/hepsini_calistir.py aci_47_derece aci_70_derece   # sadece bunlar
    python capraz_cekim_kod/hepsini_calistir.py --adim a05              # sadece a05 ve sonrası
"""
import subprocess
import sys
import time
from pathlib import Path

import yaml

KOD = Path(__file__).resolve().parent
ADIMLAR = ["a02_kalibrasyon_hizalama.py", "a03_kare_medyan_hizalama.py", "a04_masa_kitap.py",
           "a05_olcum.py", "a06_hasar.py"]

ayarlar = yaml.safe_load((KOD / "ayarlar.yaml").read_text(encoding="utf-8")) or {}
arg = sys.argv[1:]
bas = 0
if "--adim" in arg:
    i = arg.index("--adim")
    bas = next(k for k, a in enumerate(ADIMLAR) if a.startswith(arg[i + 1]))
    del arg[i:i + 2]
gruplar = arg or list(ayarlar.get("gruplar") or {})

baslangic = time.time()
hatalar = []
for grup in gruplar:
    print(f"\n{'=' * 60}\n  {grup}\n{'=' * 60}")
    for adim in ADIMLAR[bas:]:
        print(f"\n--- {grup} / {adim}")
        r = subprocess.run([sys.executable, str(KOD / "adimlar" / adim), "--grup", grup])
        if r.returncode != 0:
            hatalar.append(f"{grup} / {adim}")
            print(f"!! {grup} / {adim} hata verdi, bu grubun kalan adımları atlandı")
            break

print(f"\nBitti ({(time.time() - baslangic) / 60:.1f} dk).")
print("Hata veren: " + ", ".join(hatalar) if hatalar else "Hepsi hatasız tamamlandı.")
