# v2: 1440p Denemesi

4–14 Aralık 2026. v1'in sonunda kaçırılan hasarların görüntüde neredeyse hiç iz bırakmadığı görülmüştü. Bu sürümde tek bir soru soruldu:

> **Renkli kameranın çözünürlüğünü 720p'den 1440p'ye çıkarırsak kaçırılan hasarlar görünür hale gelir mi?**

Aynı 3 kitap, renkli görüntü 2560×1440 çekilerek yeniden çekildi ve sistem bu çekimlerde çalıştırıldı.

**Kısaca sonuç:**
- **Hasar bulma artmadı:** görünen hasarların **%78**'i bulundu (v1: %82). Asıl hedef olan alt kapakta **%53** (v1: %57).
- **Ölçüm bozuldu:** en ±3 mm içinde çekimlerin yalnızca **%32**'sinde (v1: %85).
- **Maliyet arttı:** her renkli kare ~4 kat büyük, kontrol resimleri ~125 MB.
- **Karar: 720p'ye geri dönüldü.** v2'den çıkan ders, sorunun çözünürlükte değil **çekim düzeninde** olduğuydu. Bu ders v3'e taşındı.

Bu sürümün kodu: `v2` etiketi. Önceki: [v1](../v1_temel/README.md) · Sonraki: [v3](../v3_yeni_kitaplar/README.md)

---

## Fikir ve Beklenti

![720p ile 1440p](../../gorseller/v2_cozunurluk.jpg)

*Aynı kitabın aynı köşesi. 1440p'de köşe her yönde iki kat, toplamda dört kat fazla piksel kaplıyor.*

Beklenenler:
- Alt kapaktaki soluk yan yüz hasarlarının görünür hale gelmesi
- Köşe ucunda doğal yuvarlaklık ile hafif hasarın ayrışması
- Köşe şekil analizinin (kenarların cetvelden ayrılması, eksik alan) anlamlı hale gelmesi

Derinlik kamerasının çözünürlüğü aynı kaldığı için derinliğe dayalı kontroller (burkulma, ezilme, kalınlık) için değişiklik beklenmiyordu.

## Kodda ne değişti

| Değişiklik | Dosya |
|---|---|
| 1440p çekim programı | `capraz_cek4.py` |
| Her grup için çözünürlük ayarı (`cozunurluk: 1440`) | `ayarlar.yaml` |
| 1440p kalibrasyonu | `veri/kalibrasyon_1440p.json` |
| Piksel cinsinden bütün ayarlar tek bir ölçek katsayısıyla (`OLCEK`, `px()`, `alan()`) çözünürlüğe göre büyütülüyor | `araclar/grup.py` |
| Büyük kontrol resimleri repodan çıkarıldı (sonuçlar json'da) | `.gitignore` |

Böylece aynı kod hem 720p (v1) hem 1440p (v2) gruplarını çalıştırabiliyor. Grupta `cozunurluk` yazmıyorsa 720p kabul ediliyor. 720p'de ölçek katsayısı 1 olduğu için v1 sonuçları hiç değişmiyor. Milimetre cinsinden ayarlar (ör. hasar eşikleri) ölçeklenmiyor.

```mermaid
flowchart LR
    Y["ayarlar.yaml<br/>cozunurluk: 1440"] --> G["araclar/grup.py<br/>OLCEK = 2"]
    G --> P["px(8) → 16 piksel<br/>alan(100) → 400 piksel"]
    G --> K["kalibrasyon_1440p.json"]
    P --> A["a02 … a06<br/>aynı kod"]
    K --> A
```

## Düzenek ve Veri

- Renkli kamera **2560×1440**, derinlik NFOV unbinned (v1 ile aynı)
- Aynı siyah örtü, aynı 3 kitap (mor, turkuaz, beyaz), her çekimde 5 kare
- Her kitap her açıda 2 kez normal + 1 kez ters (50°'de mor 3 kez normal)

| Grup | Görüş açısı | Kameranın uzaklığı | Çekim sayısı |
|---|---|---|---|
| ~50° | 48.2°–50.7° | 62–67 cm | 10 (mor 4 kez) |
| ~55° | 53.6°–56.0° | 55–57 cm | 9 |
| ~59° | 57.3°–60.3° | **80–83 cm** | 9 |
| **Toplam** | | | **28** |

Kamera elle yerleştirildiği için v1'deki açılar (47°, 57°) birebir tutturulamadı. 59° grubunda kamera diğerlerinden belirgin şekilde uzaktı.

---

## Sonuçlar

### Ölçüm

Ortalama mutlak hata (mm):

| Grup | En | Boy | Kalınlık |
|---|---|---|---|
| ~50° | 9.0 | 1.5 | 1.5 |
| ~55° | 6.1 | 1.6 | 2.2 |
| ~59° | **22.1** | 5.9 | 1.8 |
| **Toplam** | **12.3** | **2.9** | **1.8** |

±3 mm içindeki çekimler:

| | En | Boy | Kalınlık |
|---|---|---|---|
| v1 (720p, 54 çekim) | %85 | %98 | %83 |
| v2 (1440p, 28 çekim) | **%32** | %82 | %82 |

- **Mor** kitapta 50° ve 55° gruplarında en ±3 mm civarında. 59°'de ise **19–47 mm fazla**.
- **Turkuaz ve beyazda** en çoğu çekimde **16–20 mm kısa**.
- **Boy** 59° grubu dışında iyi (±2 mm). 59°'de beyaz kitapta 12 mm kısa.
- **Kalınlık** v1'e benzer: mor doğru, turkuaz ve beyaz ~2–3 mm fazla.

### Hasar tespiti

v1 ile aynı sayma yöntemi: her çekimde yukarı bakan kapaktaki hasarlı köşeler.

| Grup | Gerçek hasar | Bulunan | Yanlış alarm |
|---|---|---|---|
| ~50° | 15 | 12 | 0 |
| ~55° | 13 | 11 | 2 |
| ~59° | 13 | 9 | 1 |
| **Toplam** | **41** | **32 (%78)** | **3** |

| Kitap · kapak | Bulunan | Yanlış alarm |
|---|---|---|
| Mor · üst | 12/14 | 0 |
| Mor · alt | 4/6 | 0 |
| Turkuaz · üst | 12/12 | 0 |
| Turkuaz · alt | **1/6** | 0 |
| Beyaz · üst | – (hasar yok) | 3 |
| Beyaz · alt | 3/3 | 0 |

### v1 ile karşılaştırma

| Ölçü | v1 (720p) | v2 (1440p) | Değişim |
|---|---|---|---|
| Hasar bulma | %82 (64/78) | %78 (32/41) | ↓ |
| Üst kapak | %98 (47/48) | %92 (24/26) | ↓ |
| Alt kapak (asıl hedef) | %57 (17/30) | %53 (8/15) | ≈ |
| "Hasar var" dediğinde haklı olma | %89 | %91 | ≈ |
| En, ±3 mm içinde | %85 | %32 | ↓↓ |
| Boy, ±3 mm içinde | %98 | %82 | ↓ |
| Bir renkli karenin boyutu | ~1 MB | ~4 MB | ↑ |

*v2 farklı açılarda ve daha az çekimle yapıldı; karşılaştırma birebir değil, ama hiçbir ölçüde belirgin bir iyileşme yok.*

Çekim çekim bütün karşılaştırmalar: [ölçüm](gercek_vs_sistem_olcum.csv) · [hasar](gercek_vs_sistem_hasar.csv)

---

## Karşılaşılan Sorunlar ve Çözümleri

| # | Sorun | Ne yapıldı | Sonuç |
|---|---|---|---|
| 1 | Açılar v1 ile aynı tutturulamadı | Açı canlı ölçülüp kaydedildi | Karşılaştırma birebir değil |
| 2 | Uzak kenar örtünün dışına kaydı | v3'te çekim düzeni kuralı ve derinlik bekçisi | ✅ v3'te çözüldü |
| 3 | Açık renk kapaklarda en 16–20 mm kısa | 1440p bırakıldığı için ayrıca düzeltilmedi | ❌ |
| 4 | Alt kapak hasarları yine kaçtı | v3'te alttaki kapak için ayrı kontrol | ✅ v3'te çözüldü |
| 5 | Dosyalar çok büyüdü | Kontrol resimleri repodan çıkarıldı | ✅ |

### 1. Açılar v1 ile aynı tutturulamadı
- **Sorun:** Kamera tripodsuz, elle yerleştiriliyor. Hedef v1'deki açıları tekrarlamaktı ama 47° ve 57° yerine 50°, 55° ve 59° çıktı.
- **Ne yapıldı:** Çekim programı açıyı ve uzaklığı derinlikten canlı ölçüp her çekimle birlikte kaydetti. Böylece hangi çekimin hangi koşulda yapıldığı kesin olarak biliniyor.
- **Sonuç:** v1 ile karşılaştırma birebir değil. v3'te bu yüzden tek ve sabit bir çekim düzeni seçildi; kartonpiyerde kamera ve parça yeri bantla işaretlenecek.

### 2. Uzak kenar örtünün dışına kaydı
- **Sorun:** 59° grubunda morun eni **19–47 mm fazla** ölçüldü.
- **Sebep:** Kamera 80–83 cm uzaktaydı ve kitap örtünün arka kenarına çok yakındı. Kapağın arka kenarının hemen arkasında zemin başlıyordu. Kenar araması kapak ile zemini karıştırdı ve uzak kenarı örtünün dışına, zemine oturttu.

![v2 uzak kenar hatası](../../gorseller/v2_uzak_kenar_hatasi.jpg)

- **Çözüm (v3'te):** Aynı sorun v3'te yeni kitaplarda da görüldü ve iki şekilde çözüldü:
  - **Çekim düzeni kuralı:** kamera 64–68 cm, kitap örtünün ortasında, arkasında siyah pay.
  - **Derinlik bekçisi:** arka kenar derinlikten bulunan kenardan 3 pikselden fazla uzaksa düzeltiliyor.

  Ayrıntılar: [v3, sorun 4 ve 5](../v3_yeni_kitaplar/README.md#karşılaşılan-sorunlar-ve-çözümleri).

### 3. Açık renk kapaklarda en 16–20 mm kısa
- **Sorun:** Turkuaz ve beyaz kitapta en, çoğu çekimde tutarlı şekilde 16–20 mm kısa çıktı. v1'de (720p) aynı kitaplarda en hatası ±2 mm civarındaydı.
- **Gözlem:** Ölçüm kısa olduğuna göre kapak dörtgeninin en az bir kenarı kapağın içindeki bir çizgiye oturuyor. İki kitabın kapak kenarı da açık renkli.
- **Olası sebep:** Piksel cinsinden ayarlar 2 ile çarpıldı, geri kalan ayarlar (ör. Canny kenar eşikleri) v1'deki gibi kaldı. Kenar aramasının ayarları 1440p için yeniden seçilmedi.
- **Sonuç:** 1440p'den vazgeçildiği için ayrıca incelenmedi ve düzeltilmedi.

### 4. Alt kapak hasarları yine kaçtı
- **Sorun:** v2'nin asıl hedefi alt kapaktaki soluk hasarlardı. Sonuç %53 (v1: %57). Turkuazın alt kapağında 6 hasardan yalnız 1'i bulundu.
- **Sebep:** Bu hasarlar kapak kartonunun yan yüzünde. Yan yüz masaya çok yatık ve gölgede kalıyor. Sorun piksel sayısı değil, yüzeyin kameraya göre duruşu.
- **Çözüm (v3'te):** Alt kapağı renkle aramak yerine geometriyle kontrol eden ayrı bir kontrol yazıldı: **alttaki kapak köşesi**. Kitabın masaya karşı silueti çıkarılıyor ve köşede eksik alan ölçülüyor. Her açıda hasarlı köşe bulunması 34/45'ten 44/45'e çıktı ([v3, sorun 1](../v3_yeni_kitaplar/README.md#1-alt-kapaktaki-hasarlar-kaçıyordu)).

### 5. Dosyalar çok büyüdü
- **Sorun:** Bir renkli kare ~4 MB oldu. Üç grubun ölçüm ve hasar kontrol resimleri ~125 MB tuttu.
- **Çözüm:** Bu resimler `.gitignore` ile repodan çıkarıldı. Sonuçlar json dosyalarında duruyor, örnek resimler `gorseller/` klasörüne ayrıca kondu.

---

## Karar ve Çıkarılan Ders

```mermaid
flowchart LR
    H["Hipotez<br/>hasarlar piksel azlığından kaçıyor"] --> D["Deney<br/>1440p, 28 çekim"]
    D --> S1["Hasar bulma artmadı<br/>%82 → %78"]
    D --> S2["En ölçümü bozuldu<br/>±3 mm: %85 → %32"]
    D --> S3["Veri 4 kat büyüdü"]
    S1 --> K["720p'ye dönüş"]
    S2 --> K
    S3 --> K
    K --> V3["v3: çekim düzeni +<br/>alt kapak için geometrik kontrol"]
```

**720p'ye geri dönüldü.** Sebepler:
1. Hasar bulmada kazanç yok. Asıl hedef olan alt kapakta da yok.
2. En ölçümü belirgin şekilde kötüleşti. 1440p'yi kullanmak bütün kenar ayarlarının yeniden seçilmesini gerektirirdi.
3. Veri ve işlem yükü dört kat arttı.

**Çıkarılan ders:**
- Kaçırılan hasarlar piksel azlığından değil, hasarın **nerede durduğundan** (yan yüz, gölge) kaçıyordu. Çözüm daha fazla piksel değil, o bölgeye **başka bir yöntemle** bakmaktı.
- Ölçüm hatalarında çözünürlükten çok **çekim düzeni** (kameranın uzaklığı, cismin zemindeki yeri) belirleyici.

İkisi de v3'in yönünü belirledi.
