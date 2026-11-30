# Görüntü İşleme ile Ürün Kalite Kontrolü (Azure Kinect)

Azure Kinect derinlik kamerasıyla bir ürünün **en, boy ve kalınlığını ölçen** ve **yüzeydeki hasarları tespit eden** bir görüntü işleme sistemi.

Asıl hedef, **kartonpiyer** ürünlerini kalite sınıflarına ayırmak. Geliştirme ve test aşamasında ürün yerine **ciltli kitaplar** kullanıldı: düz, dikdörtgen, köşeleri ve kenarları hasar görebilen nesneler oldukları için iyi bir model oluşturdular.

## Amaç

Her ürün için sistem iki soruyu cevaplar:

1. **Ölçüler doğru mu?** En, boy ve kalınlık milimetre cinsinden ölçülür.
2. **Hasar var mı, nerede?** Köşe ve kenarlardaki aşınma, ezilme, eksilme ve bükülme aranır.

Bu iki cevaptan ürünün **kalite sınıfı** çıkar:

| Sınıf | Koşul |
|---|---|
| **Sınıf 1** | Hasar yok, en ve boy tolerans içinde |
| **Sınıf 2** | Hasar yok, ama en ya da boy tolerans dışında |
| **Sınıf 3** | Hasar var |

## Donanım ve Düzenek 
- **Kamera:** Microsoft Azure Kinect DK
  - Renkli kamera: 1280×720 (720p)
  - Derinlik kamerası: NFOV unbinned (640×576), ışık uçuş süresi (ToF) prensibi
- **Düzenek:** Ürün siyah bir masanın üzerinde, kamera ürüne çapraz açıyla (~45°–70°) bakıyor.
- **Mesafe:** Ürünün kameraya en yakın noktası en az 50 cm uzakta olmalı (Kinect derinliği bunun altında güvenilir değil).
- **Çekim:** Her çekimde 5 kare alınır; titreşim ve gürültü bu karelerin birleştirilmesiyle azaltılır.

![Kameranın görüşü](gorseller/kamera_gorusu.jpg)

## Sistem Mimarisi
Sistem birbirini izleyen adımlardan oluşur. Her adım bir öncekinin çıktısını kullanır.

```mermaid
flowchart LR
    C[Çekim<br/>capraz_cek3.py] --> A1[a01<br/>Kalibrasyon]
    A1 --> A2[a02<br/>Derinliği renkli<br/>görüntüye hizala]
    A2 --> A3[a03<br/>5 kareyi hizala<br/>ve birleştir]
    A3 --> A4[a04<br/>Masa düzlemi<br/>ve kitap maskesi]
    A4 --> A5[a05<br/>En, boy,<br/>kalınlık ölçümü]
    A5 --> A6[a06<br/>Hasar tespiti]
```

| Adım | Ne yapar |
|---|---|
| **Çekim** (`capraz_cek3.py`) | 5 kare renkli + derinlik görüntüsü kaydeder. Görüş açısını ve mesafeyi canlı ölçüp kaydeder. |
| **a01** Kalibrasyon | Kameranın fabrika kalibrasyonunu (odak uzaklığı, optik merkez, lens bozulması) okur. Bir kez çalıştırılır. |
| **a02** Hizalama | Derinlik görüntüsünü renkli kameranın bakış açısına dönüştürür; her renkli pikselin derinliği bilinir hale gelir. |
| **a03** Kare birleştirme | 5 kareyi birbirine hizalar (ORB + homografi), derinliğin medyanını ve rengin ortalamasını alır. Gürültü azalır. |
| **a04** Masa ve kitap | RANSAC ile masa düzlemini bulur, her pikselin masadan yüksekliğini hesaplar, ürün maskesini çıkarır. |
| **a05** Ölçüm | Kapağın kenarlarını renkli görüntüde hassas bulur, köşeleri 3D'ye taşır; en, boy ve kalınlığı mm cinsinden ölçer. |
| **a06** Hasar | Kapağı bölgelere ayırır (4 köşe, 4 kenar, orta), 5 hasar kontrolünü çalıştırır, bölge bölge karar verir. |

| Masa ve kitap ayrımı (a04) | Köşe ve kenarlar (a05) |
|---|---|
| ![a04](gorseller/masa_kitap_kontrol.jpg) | ![a05](gorseller/olcum_kontrol.jpg) |

**Temel fikir:** Derinlik kamerası şekli ve yüksekliği verir ama kenarlarda bulanıktır; renkli kamera kenarları keskin gösterir ama mesafe bilgisi vermez. Sistem ikisini birleştirir: **kenarların yeri renkli görüntüden, milimetre karşılığı derinlikten bulunan düzlemlerden** gelir.

## Hasar Kontrolleri

Kapak önce bölgelere ayrılır: 4 köşe, 4 kenar ve orta. Her hasar kontrolü sonucunu bu bölgelere göre verir; böylece hasarın **nerede** olduğu da bilinir.

![Kapağın bölgeleri](gorseller/bolgeler.jpg)

| Kontrol | Neyi arar | Neye bakar |
|---|---|---|
| **Yüzey** | Köşelerde aşınma, solma, kartonun açılması | Renkli görüntü: köşeden itibaren kenar boyunca renk değişimi |
| **Köşe ucu** | Ezik, yuvarlanmış ya da kopmuş köşe | Renkli görüntü: köşenin olması gereken yere kadar uzanıp uzanmadığı |
| **Köşe kenarı** | Kenar çizgisinde çentik, göçük | Renkli görüntü: kenarın düz çizgiden sapması |
| **Burkulma** | Kapağın geniş bir bölümünün bükülmesi, kalkması | Derinlik: kapak düzleminden sapma |
| **Ezilme** | Kapakta küçük, keskin çukur | Derinlik: yakın çevresine göre alçak bölgeler |

| Yüzey: köşede aşınma | Köşe ucu: eksik köşe |
|---|---|
| ![yüzey](gorseller/yuzey_harita.jpg) | ![köşe ucu](gorseller/kose_ucu_harita.jpg) |

*Solda kırmızı işaretler, köşeden itibaren rengi değişmiş (aşınmış) şeridi gösteriyor. Sağda sarı nokta köşenin olması gereken ucu; gerçek uç bunun içinde kalıyor.*

Eşikler mümkün olduğunca **her görüntünün kendi gürültüsüne göre** hesaplanır; böylece sistem farklı açılarda ve farklı kapak renklerinde de çalışır.

## Kullanılan Yöntemler

**Görüntü işleme**
- Lab renk uzayında renk farkı (parlaklık ve renk ayrı ağırlıklı)
- Otsu eşikleme, morfolojik işlemler (açma, kapama, aşındırma)
- ORB öznitelik eşleme ve homografi ile kare hizalama
- Alt piksel kenar bulma, kenar boyunca renk profilleri
- Bant geçiren filtre (iki farklı bulanıklaştırmanın farkı)

**3D geometri**
- İğne deliği kamera modeli, lens bozulması düzeltme
- Nokta bulutu oluşturma
- RANSAC ile düzlem ve doğru uydurma, SVD ile hassaslaştırma
- Işın–düzlem kesişimi (pikselden kapak üzerindeki mm konuma)

**İstatistik ve değerlendirme**
- Medyan ve MAD (medyan mutlak sapma) ile gürültüye dayanıklı eşik
- Duyarlılık, kesinlik, gerçek ölçülerle karşılaştırma
- Açı gruplarına ve kitaplara göre çapraz test

**Araçlar:** Python, OpenCV, NumPy, pyk4a (Azure Kinect SDK), PyYAML

## Klasör Yapısı

```
goruntu_isleme/
├── README.md                 ← bu dosya
├── capraz_cek3.py            ← çekim programı
├── gorseller/                ← README görselleri
├── capraz_cekim_kod/
│   ├── hepsini_calistir.py   ← bütün adımları bütün açı gruplarında çalıştırır
│   ├── ayarlar.yaml          ← açı grupları, eşikler, ölçüm düzeltmesi
│   ├── adimlar/              ← a01 … a06
│   ├── araclar/              ← ortak araçlar (geometri, kenar bulma, bölgeler …)
│   │   └── hasar/            ← 5 hasar kontrolü
│   ├── veri/                 ← kalibrasyon, gerçek ölçüler, gerçek hasar etiketleri
│   └── ciktilar/             ← her açı grubunun ölçüm ve hasar sonuçları
└── surumler/                 ← her sürümün açıklaması ve sonuçları
    └── v1_temel/
```

> Ham çekimler (`vision/`) ve ara adım çıktıları boyutları nedeniyle depoya eklenmedi; kod bunları çekimlerden yeniden üretebilir.

## Kurulum ve Çalıştırma

**Gereksinimler**
- Windows
- [Azure Kinect SDK v1.4.0](https://github.com/microsoft/Azure-Kinect-Sensor-SDK)
- Python 3.10+

```bash
pip install opencv-python numpy pyyaml pyk4a
```

**1) Kalibrasyon** (bir kez)
```bash
python capraz_cekim_kod/adimlar/a01_kalibrasyon_al.py
```

**2) Çekim**
```bash
python capraz_cek3.py
```

| Tuş | İşlev |
|---|---|
| `1` / `2` / `3` | Ürünü seç |
| `t` | Ürün ters mi (alt yüz üstte) |
| Sol tık (derinlik penceresinde) | Açının ölçüleceği nokta (ürünün ortası) |
| `s` | 5 kare kaydet |
| `q` | Çıkış |

**3) Analiz** (bütün açı gruplarında bütün adımlar)
```bash
python capraz_cekim_kod/hepsini_calistir.py
```

Sadece bir grubu ya da bir adımdan itibaren çalıştırmak için:
```bash
python capraz_cekim_kod/hepsini_calistir.py aci_58_derece
python capraz_cekim_kod/hepsini_calistir.py --adim a06
```

Açı grupları, eşikler ve ölçüm düzeltmesi `capraz_cekim_kod/ayarlar.yaml` dosyasından ayarlanır.

## Sürümler

Her sürüm bir deney: neyin değiştirildiği, sonucun nasıl etkilendiği ve karşılaşılan sorunlar o sürümün klasöründe anlatılıyor. Her sürümün kodu aynı adlı Git etiketinde (`v1`, `v2` …) saklanıyor.

| Sürüm | Değişiklik | Hasar bulma | Yanlış alarm | En / boy hatası (tipik) |
|---|---|---|---|---|
| [**v1**](surumler/v1_temel/README.md) | Temel sistem: 720p, siyah masa, 3 kitap, 5 açı grubu (54 çekim) | %82 (64/78) | 8 | 1.6 / 0.8 mm |
| v2 | *(planlanan)* Renkli kamerada 1440p çözünürlük | | | |

> **Not:** Sonuçlar 3 kitap üzerinde elde edildi. Daha geniş bir veri setiyle doğrulanması planlanıyor.
