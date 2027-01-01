# Kitap Kapağı Ölçüm ve Hasar Tespiti

Azure Kinect ile **tek bir çapraz çekimden** bir cismin **en, boy ve kalınlığını** ölçen ve **köşe ve kenarlarındaki hasarları** bulan bir görüntü işleme sistemi. Sistem kural tabanlı ve geometriktir, eğitilmiş bir model kullanmaz.

Asıl hedef bir kartonpiyer üreticisi için kalite kontrol. Numuneler gelene kadar sistem kitap kapaklarıyla geliştirildi ve test edildi.

<p align="center">
<img src="gorseller/kamera_gorusu.jpg" width="49%"> <img src="gorseller/olcum_kontrol.jpg" width="49%">
</p>
<p align="center"><i>Solda kameranın gördüğü sahne, sağda sistemin bulduğu kapak dörtgeni.</i></p>

## Nasıl çalışır

```mermaid
flowchart LR
    C["Çekim<br/>RGB 720p + derinlik<br/>5 kare"] --> H["Hizalama ve<br/>5 karenin medyanı"]
    H --> M["Masa ve kitap<br/>RANSAC masa düzlemi"]
    M --> O["Ölçüm<br/>en · boy · kalınlık"]
    O --> D["Hasar<br/>6 kontrol"]
    D --> K{"Karar"}
    K -->|"bir kontrol eşiği aştı"| HS["HASARLI"]
    K -->|"hiçbiri aşmadı"| SG["SAĞLAM"]
```

1. **Çekim:** Kamera cisme ~47° açıyla, 60–67 cm'den bakar. Çekim programı açıyı ve uzaklığı derinlikten canlı ölçer.
2. **Masa ve kitap:** Derinlikten masa düzlemi bulunur. Masadan yüksekte kalan her şey cisimdir.
3. **Ölçüm:** Kapak düzlemi ve kaba dörtgen derinlikten, kenarlar renkli görüntüden bulunur. Köşeler 3D'ye çevrilip milimetre olarak ölçülür.
4. **Hasar:** Kapak 9 bölgeye ayrılır (4 köşe, 4 kenar, orta) ve 6 kontrol ayrı ayrı bakar:

| Kontrol | Ne arar | Veri |
|---|---|---|
| Burkulma | Kapağın bükülmesi | derinlik |
| Ezilme | Yerel çukur | derinlik |
| Köşe–kenar | Kenar çizgisinde çentik, kopma | renkli |
| Köşe ucu | Köşenin eksik ya da yuvarlanmış olması | renkli |
| Yüzey | Köşeden başlayan aşınma, renk değişimi | renkli |
| Alttaki kapak köşesi | Masaya yatan kapağın yan yüzden görünen köşeleri | renkli + 3D geometri |

Her kontrol farklı bir hasar türüne bakar. Tek başına hiçbiri kusursuz değil, birlikte birbirlerinin açığını kapatıyorlar. Burkulma, yüzey ve alttaki kapak kontrollerinin eşikleri sabit değil, her görüntünün kendi gürültüsünden hesaplanıyor. Böylece sistem tek bir açıya ya da kapağa "ezber" yapmıyor.

<p align="center">
<img src="gorseller/bolgeler.jpg" width="32%"> <img src="gorseller/kose_ucu_harita.jpg" width="32%"> <img src="gorseller/v3_alt_kose.jpg" width="32%">
</p>
<p align="center"><i>9 bölge · köşe ucu kontrolü · alttaki kapak kontrolü</i></p>

## Sonuçlar

8 kitap üzerinde test edildi: sistemin ayarlandığı 3 kitap (5 açıdan 54 çekim) ve sistemin hiç görmediği 5 kitap (3 test, 15 çekim). Gerçek ölçüler cetvelle, gerçek hasarlar kitaplara bakılarak yazıldı.

**Ölçüm** (ortalama mutlak hata):

| | En | Boy | Kalınlık |
|---|---|---|---|
| 3 eski kitap, 54 çekim | 2.1 mm | 0.9 mm | 2.0 mm |
| 5 yeni kitap, en iyi düzen* | 2.0 mm | 1.3 mm | 2.7 mm (hep fazla) |

**Hasar:**

| | Eski kitaplar | Yeni kitaplar |
|---|---|---|
| Hasarlı kitabı çekimde "hasarlı" bulma | 51/54 (%94) | 9/9 (%100) |
| Görüntüdeki hasarlı köşeleri bulma | 109/162 (%67) | 13/15 (%87) |
| Her açıda, hasarlı köşeyi en az bir çekimde bulma | 44/45 | – |
| Sağlam kitabı "sağlam" bulma | – | 2/3 |
| Yanlış alarm | 8 | 11* |

\* Koyu kapaklı bir kitap hariç. Koyu kapak siyah zeminde ölçülemiyor (bkz. [v3](surumler/v3_yeni_kitaplar/README.md#7-koyu-kapak-siyah-zeminde-ölçülemiyor)).

## Sürümler

```mermaid
flowchart LR
    V1["v1 · Temel sistem<br/>720p, 3 kitap, 5 açı"] --> V2["v2 · 1440p denemesi"]
    V2 -. "kazanç yok,<br/>720p'ye dönüş" .-> V3["v3 · Alttaki kapak<br/>+ 5 yeni kitap"]
    V1 --> V3
    V3 --> V4["Sıradaki<br/>Kartonpiyer"]
```

| Sürüm | Tarih | Ne değişti | Öne çıkan |
|---|---|---|---|
| [**v1** · Temel sistem](surumler/v1_temel/README.md) | Ekim – 30 Kasım 2026 | Uçtan uca akış, 5 hasar kontrolü, görüntüye göre eşikler | Görünen hasarların %82'si bulundu, boy %98 oranında ±3 mm içinde |
| [**v2** · 1440p denemesi](surumler/v2_1440p/README.md) | 4 – 14 Aralık | Renkli çözünürlük iki katına çıkarıldı | Hasar bulma artmadı, en ölçümü bozuldu → 720p'ye dönüldü |
| [**v3** · Alttaki kapak ve yeni kitaplar](surumler/v3_yeni_kitaplar/README.md) | 15 Aralık – 1 Ocak 2027 | Alttaki kapak kontrolü, derinlik bekçisi, gri gölge kuralı, 5 yeni kitapla test | Her açıda hasarlı köşe bulma 34/45 → 44/45; yeni kitaplarda hasarlı kitapların hepsi bulundu |
| Sıradaki · Kartonpiyer | – | Ürün profili, sağlam numunelerden eşik, hibrit anomali modeli | – |

Her sürüm notunda karşılaşılan sorunlar, bulunan sebepler, çözümler, denenip işe yaramayanlar ve çekim çekim sonuç tabloları var.

## Kurulum ve Çalıştırma

Gerekenler: Windows, Azure Kinect, [Azure Kinect SDK 1.4.0](https://github.com/microsoft/Azure-Kinect-Sensor-SDK), Python 3.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install opencv-python numpy pyyaml pyk4a
```

**Çekim:** kitap adları komut satırından verilir. `s` tuşu 5 kare kaydeder.

```powershell
python capraz_cek5.py kitap1 kitap2 kitap3
```

**Analiz:** çekim grubu `capraz_cekim_kod/ayarlar.yaml` içine yazılır, sonra:

```powershell
python capraz_cekim_kod/hepsini_calistir.py test3_aci_46_derece     # tek grup
python capraz_cekim_kod/hepsini_calistir.py                         # bütün gruplar
```

Sonuçlar `capraz_cekim_kod/ciktilar/<grup>/` altına düşer: `olcum/*/olcum.json`, `hasar/tahminler.json` ve kontrol görüntüleri.

## Klasör Yapısı

```
goruntu_isleme/
├── capraz_cek5.py              # çekim programı (açı ve uzaklığı canlı ölçer)
├── capraz_cek3.py, capraz_cek4.py   # eski çekim programları (v1: 720p, v2: 1440p)
├── capraz_cekim_kod/
│   ├── ayarlar.yaml            # çekim grupları ve eşikler
│   ├── hepsini_calistir.py     # a02 → a06, seçilen gruplar
│   ├── adimlar/                # a01 kalibrasyon … a06 hasar
│   ├── araclar/                # geometri, kenar bulma, bölgeler, grup ayarları
│   │   └── hasar/              # 6 hasar kontrolü
│   ├── veri/                   # kalibrasyon, gerçek ölçüler, gerçek hasarlar
│   ├── ciktilar/               # her grubun ölçüm ve hasar çıktıları
│   └── sonuc_dosyalari/        # açı gruplarının özet tabloları (v1)
├── surumler/                   # sürüm notları ve çekim çekim sonuç tabloları
└── gorseller/                  # README görselleri
```

Ham çekimler (`vision/`, ~2 GB) repoda yok.

## Bilinen Sınırlar

- **Zemin ile cisim arasında renk farkı olmalı.** Koyu kapak siyah zeminde ölçülemiyor.
- **Kalınlık ~2–3 mm fazla** çıkıyor; sabit bir düzeltme gerekiyor.
- **Çekim düzeni önemli.** Açı, uzaklık ve cismin zemindeki yeri en ölçümünü doğrudan etkiliyor.
- **Veri az:** 8 kitap. Burkulma, ezilme ve köşe–kenar kontrollerinin bulma gücü ölçülemedi, çünkü kitaplarda bu türde hasar yoktu.
