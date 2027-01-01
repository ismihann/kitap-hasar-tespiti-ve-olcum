# v1: Temel Sistem

Projenin ilk sürümü. Çekimden hasar kararına kadar bütün akış kuruldu, 3 kitap üzerinde 5 farklı kamera açısından denendi ve sonuçlar gerçek ölçülerle karşılaştırıldı.

**Kısaca sonuç:**
- **Ölçüm:** Boy tipik olarak 0.8 mm, en 1.6 mm hatayla ölçülüyor. Çekimlerin %98'inde boy, %85'inde en gerçek değere ±3 mm yakın.
- **Hasar:** Fotoğraflarda görünen hasarların **%82'si** bulundu, sistem "hasar var" dediğinde **%89** haklı. Kitaplardaki 9 hasarlı köşenin **9'u da** en az bir açıdan tespit edildi.
- **Zayıf noktalar:** Alt kapaktaki, kartonun yan yüzündeki soluk hasarlar ve beyaz kapakta bir köşedeki yanlış alarm.

Bu sürümün kodu: `v1` etiketi. Sonraki sürümler: [v2](../v2_1440p/README.md) · [v3](../v3_yeni_kitaplar/README.md)

---

## Sistem Mimarisi

Tek bir çapraz çekimden (renkli görüntü + derinlik, 5 kare) başlayıp hasar kararına kadar giden akış. Her adım ayrı bir betik, çıktısını bir sonraki adıma bırakır.

```mermaid
flowchart LR
    C["Çekim<br/>capraz_cek3.py<br/>720p + derinlik, 5 kare,<br/>açı canlı ölçülür"] --> A2["a02<br/>Derinliği renkli<br/>görüntüye hizala"]
    A2 --> A3["a03<br/>5 karenin<br/>medyanı"]
    A3 --> A4["a04<br/>Masa düzlemi (RANSAC)<br/>kitap = masadan 10–150 mm"]
    A4 --> A5["a05<br/>Kapak düzlemi + kenarlar<br/>→ en, boy, kalınlık"]
    A5 --> A6["a06<br/>5 hasar kontrolü<br/>× 9 bölge"]
    A6 --> K{"Bir kontrol<br/>eşiği aştı mı?"}
    K -->|evet| H["HASARLI"]
    K -->|hayır| S["SAĞLAM"]
```

| Adım | Ne yapar | Kontrol görüntüsü |
|---|---|---|
| a04 Masa ve kitap | Derinlikten masa düzlemi bulunur; masadan 10–150 mm yüksekteki noktalar kitaptır | <img src="../../gorseller/masa_kitap_kontrol.jpg" width="320"> |
| a05 Ölçüm | Kapak düzlemi ve kaba dörtgen derinlikten, kenarlar renkli görüntüden hassaslaştırılır; köşeler ışın–düzlem kesişimiyle milimetreye çevrilir | <img src="../../gorseller/olcum_kontrol.jpg" width="320"> |
| a06 Hasar | Kapak 9 bölgeye ayrılır (4 köşe, 4 kenar, orta); her bölgeye 5 kontrol bakar | <img src="../../gorseller/bolgeler.jpg" width="320"> |

### Hasar kontrolleri

| Kontrol | Ne arar | Veri | Eşik |
|---|---|---|---|
| Burkulma | Kapağın yumuşakça bükülmesi | derinlik | görüntüye göre (bölge skorlarının ortancası + 10 × gürültü) |
| Ezilme | Keskin, yerel çukur | derinlik | 2 mm |
| Köşe–kenar | Kenar çizgisinin düz "cetvelden" sapması (çentik, kopma) | renkli | 5 mm |
| Köşe ucu | Köşenin olması gereken noktaya kadar uzanıp uzanmadığı | renkli | 2.5 mm |
| Yüzey | Köşeden başlayan renk değişimi (aşınma, açılmış karton) | renkli (Lab) | renk: görüntüye göre; uzunluk: 5 mm |

<p align="center">
<img src="../../gorseller/kose_ucu_harita.jpg" width="45%"> <img src="../../gorseller/yuzey_harita.jpg" width="45%">
</p>
<p align="center"><i>Solda köşe ucu (sarı: köşenin olması gereken yeri), sağda yüzey kontrolü (kırmızı: köşeden itibaren rengi değişmiş şerit).</i></p>

### Başarı nasıl ölçüldü

Sistem önce körlemesine çalıştırıldı, sonra sonuçları cetvel ölçüleri ve kitaplara bakılarak yazılan gerçek hasarlarla karşılaştırıldı.

| Ölçü | Tanım | v1 sonucu |
|---|---|---|
| Ölçüm hatası | Sistem − cetvel (mm); "tipik" = ortanca | en 1.6, boy 0.8, kalınlık 2.5 mm |
| ±3 mm içinde | Gerçek değere 3 mm'den yakın çekimlerin oranı | en %85, boy %98, kalınlık %83 |
| Hasar bulma | Fotoğrafta görünen hasarlı köşelerden bulunanların oranı | %82 (64/78) |
| Haklı olma | Sistem "hasar var" dediğinde gerçekten hasar olma oranı | %89 |
| Açı bazında köşe | Her hasarlı köşenin o açıdaki çekimlerden en az birinde bulunması | 34/45 |

## Düzenek ve Veri

**Çekim düzeni**
- Renkli kamera 1280×720 (720p), derinlik NFOV unbinned
- Siyah masa, kamera kitaba çapraz açıyla bakıyor
- Her çekimde 5 kare; her kitap her açıda **2 kez normal + 1 kez ters** (alt kapak üstte) çekildi

**Kitaplar ve gerçek ölçüleri** (cetvelle ölçüldü)

| Kitap | En | Boy | Kalınlık |
|---|---|---|---|
| Mor | 193 mm | 251 mm | 60 mm |
| Turkuaz | 208 mm | 241 mm | 45 mm |
| Beyaz | 191 mm | 238 mm | 51 mm |

**Gerçek hasarlar** (kitaplara bakılarak etiketlendi)

| Kitap | Üst kapak | Alt kapak | Toplam |
|---|---|---|---|
| Mor | ağız-üst, ağız-alt köşeleri | ağız-üst, ağız-alt köşeleri | 4 köşe |
| Turkuaz | ağız-üst, ağız-alt köşeleri | ağız-üst, ağız-alt köşeleri (kartonun yan yüzünde) | 4 köşe |
| Beyaz | hasar yok | ağız-alt köşesi (kartonun yan yüzünde) | 1 köşe |

*Köşe adları: **sırt** = kitabın cilt tarafı, **ağız** = sayfaların açıldığı taraf; **üst / alt** = kitabın üst ve alt kenarı.*

**Açı grupları**

Görüş açısı, kameradan kitaba giden doğrunun dikeyle yaptığı açı (0° = tam tepeden).

| Grup | Görüş açısı | Kitaba uzaklık | Çekim sayısı |
|---|---|---|---|
| ~47° | 45.6°–48.7° | 60–66 cm | 9 |
| ~57° | 56.1°–57.5° | 60–63 cm | 9 |
| ~58° | ~58° (ilk çekimler) | ~63 cm | 18 |
| ~59° | 58.2°–59.6° | 63–66 cm | 9 |
| ~70° | 69.5°–71.3° | 56–59 cm | 9 |
| **Toplam** | | | **54** |

Sistemin eşikleri ve ayarları başlangıçta yalnızca **~58° çekimlerine** bakılarak geliştirildi; diğer açılar sistemin farklı koşullarda nasıl davrandığını görmek için sonradan eklendi.

## Sonuçlar

### Ölçüm

| Kitap | En: tipik / en kötü hata | Boy: tipik / en kötü hata | Kalınlık: tipik / en kötü hata |
|---|---|---|---|
| Mor | 2.5 / +7.3 mm | 1.1 / +3.1 mm | 0.3 / +1.6 mm |
| Turkuaz | 1.4 / −2.7 mm | 0.8 / +2.0 mm | 3.0 / +3.7 mm |
| Beyaz | 1.6 / −14.4 mm* | 0.6 / +2.4 mm | 2.5 / +3.0 mm |
| **Toplam** | **1.6 mm** | **0.8 mm** | **2.5 mm** |

Gerçek değere ±3 mm yakın çekimler: **en %85, boy %98, kalınlık %83.**

\* Tek bir bozuk ölçüm (70°, kitap kameraya 50 cm'den yakın). Bu çekim dışında beyazın en hatası ±3 mm içinde.

- **Boy** her açıda ve her kitapta tutarlı şekilde iyi ölçülüyor.
- **En**, mor kitapta 57° ve 59° açılarında 4–6 mm fazla çıkıyor; diğer durumlarda ±2 mm civarında.
- **Kalınlık** turkuaz ve beyazda her açıda ~2.5–3 mm fazla, morda doğru. Hatanın açıdan bağımsız ve sabit olması, kaynağın büyük olasılıkla cetvelle yapılan gerçek ölçüm olduğunu düşündürüyor.

### Hasar Tespiti: Açı Bazında

Kitaplardaki 9 hasarlı köşenin her açıda kaçının bulunduğu (bir köşe o açıdaki çekimlerden en az birinde bulunduysa "bulundu" sayıldı):

| Açı | Gerçek hasar | Bulunan | Yanlış alarm |
|---|---|---|---|
| ~47° | 9 | 5 | 0 |
| ~57° | 9 | 7 | 2 |
| **~58°** | 9 | **8** | 1 |
| ~59° | 9 | 7 | 1 |
| ~70° | 9 | 7 | 0 |

Çekim bazında (her fotoğraftaki her hasarlı köşe ayrı sayıldığında):

| Açı | Hasar bulma | "Hasar var" dediğinde haklı olma |
|---|---|---|
| ~47° | %69 (9/13) | %100 |
| ~57° | %85 (11/13) | %79 |
| ~58° | %88 (23/26) | %85 |
| ~59° | %77 (10/13) | %91 |
| ~70° | %85 (11/13) | %100 |
| **Toplam** | **%82 (64/78)** | **%89** |

### Kitap ve kapak bazında

| Kitap | Bulunan | Yanlış alarm |
|---|---|---|
| Mor | 33/36 (%92) | 0 |
| Turkuaz | 27/36 (%75) | 0 |
| Beyaz | 4/6 (%67) | 8 |

| Kapak | Bulunan | Yanlış alarm |
|---|---|---|
| Üst kapak | 47/48 (%98) | 8 |
| Alt kapak | 17/30 (%57) | 0 |

Kaçırılan hasarların neredeyse tamamı **alt kapakta**, yanlış alarmların tamamı **beyaz kitabın üst kapağında**.

### Hangi kontrol ne buldu

| Kontrol | Bulduğu hasar | Yanlış alarm | Yalnızca onun bulduğu |
|---|---|---|---|
| Yüzey | 60 | 7 | 38 |
| Köşe ucu | 26 | 1 | 4 |
| Burkulma, ezilme, köşe kenarı | 0 | 0 | 0 |

Bu kitaplardaki hasarların çoğu köşe aşınması olduğu için asıl işi **yüzey** kontrolü yapıyor. **Köşe ucu** çoğunlukla aynı hasarları ikinci kez doğruluyor ve en az yanlış alarm veren kontrol. Burkulma, ezilme ve köşe kenarının hiç hasar bulmaması yöntemlerinin hatası değil: bu kitaplarda onların aradığı türde (bükülme, çukur, kenar çentiği) hasar yok.

Çekim çekim bütün karşılaştırmalar: [ölçüm](gercek_vs_sistem_olcum.csv) · [hasar](gercek_vs_sistem_hasar.csv)

## Karşılaşılan Sorunlar ve Çözümleri

| # | Sorun | Çözüm | Etki |
|---|---|---|---|
| 1 | Ölçümler çekimden çekime tutarsızdı | En az 50 cm'den çekim, a05'te mesafe uyarısı | Yakın çekimler uyarıyla ayıklanıyor |
| 2 | Kamera açısı yanlış tahmin ediliyordu | Açıyı derinlikten canlı ölçen çekim programı | Her çekimin açısı kayıtlı |
| 3 | Bazı çekimlerde en ve boy 12–17 mm hatalı | Kenar başına RANSAC, renkli görüntüde kenar arama, iç renk testi | En tipik 1.6 mm |
| 4 | Boy her kitapta ~%1.9 fazla | Boy düzeltme çarpanı 0.9813 | Boy tipik 0.8 mm (v3'te yeni kitaplarda da tuttu) |
| 5 | Köşe ucundaki hasarlar görülmüyordu | Yeni "köşe ucu" kontrolü | 26 hasar, 1 yanlış alarm |
| 6 | Baskı bandı kenar sanılıyordu | Kenarın dış tarafı tipik renkte değilse noktayı at | 2 kitaptaki yanlış alarm kalktı |
| 7 | İlk yüzey yöntemi çok yanlış alarm veriyordu | Köşe rengini aynı kenarın ortasıyla karşılaştır | Kapak deseni karışmıyor |
| 8 | Eşikler tek bir açıyı ezberlemişti | Eşikler her görüntüden hesaplanıyor | Hatalar açılara eşit dağıldı |
| 9 | Burkulma turkuazda sürekli alarm veriyordu | Burkulma eşiği de görüntüye göre | 4 yanlış alarm kalktı |
| 10 | Büyük kopmuş köşeler kaçabiliyordu | Köşe ucu arama aralığı 15 → 60 piksel | 4 cm'lik kopma bile ölçülüyor |

### 1. Ölçümler çekimden çekime tutarsızdı
- **Sorun:** Aynı kitabın boyu bir çekimde 233, bir diğerinde 244 mm çıkıyordu.
- **Sebep:** Kamera bazı çekimlerde kitaba 50 cm'den yakındı; Azure Kinect derinliği bu mesafenin altında güvenilir değil.
- **Çözüm:** Çekimler en az 50 cm'den tekrarlandı. Ölçüm adımı (a05) kitabın en yakın köşesi 50 cm'den yakınsa uyarı veriyor; çekim programı mesafeyi canlı gösteriyor.

### 2. Kamera açısı yanlış tahmin ediliyordu
- **Sorun:** Kameranın kendi eğimi "görüş açısı" sanılıyordu; gözle yapılan tahminler de yanlıştı.
- **Çözüm:** Görüş açısı, kameradan kitaba giden doğrunun kapak düzlemine göre açısı olarak tanımlandı (cos açı = yükseklik / uzaklık). Çekim programına (`capraz_cek3.py`) derinlikten düzlem uydurarak açıyı **canlı ölçen** bir özellik eklendi; ölçülen açı her çekimle birlikte kaydediliyor.

### 3. Bazı çekimlerde en ve boy 12–17 mm hatalıydı
- **Sebep:** Kapağın kaba dörtgeni bazen yan yüze ya da masanın kenarına kayıyordu.
- **Çözüm:** a05'te her kenar için ayrı RANSAC doğrusu uydurulup en iyi dörtgen seçiliyor. Kenar renkli görüntüde, kapak içine doğru ve dışa doğru farklı genişlikte bir bantta aranıyor; bulunan noktanın iç tarafının gerçekten kapak renginde olduğu kontrol ediliyor.

### 4. Boy her kitapta ~%1.9 fazla çıkıyordu
- **Çözüm:** Boy, 3 kitabın ortalamasından hesaplanan bir düzeltme çarpanıyla (0.9813) düzeltildi.
- **Not:** Bu çarpan aynı 3 kitaptan bulunduğu için yeni kitaplarla doğrulanmalı. Yeni açılarda boyun yine +1–2 mm çıkması, düzeltmenin açıya bağlı olabileceğini gösteriyor.

### 5. Köşe ucundaki hasarlar görülmüyordu
- **Sebep:** Köşe kenarı kontrolü, güvenilmez olduğu için kenarın en ucundaki birkaç milimetreyi atlıyordu; hasarlar ise tam oradaydı.
- **Çözüm:** Yeni bir **köşe ucu** kontrolü eklendi: kenarların sağlam orta kısmına birer "cetvel" uydurulup kesişim noktası (köşenin olması gereken yeri) bulunuyor, gerçek ucun bu noktadan ne kadar içeride kaldığı ölçülüyor.

### 6. Kapaktaki baskı bandı kenar sanılıyordu
- **Sorun:** Arka kapaklarda kenara paralel koyu bir baskı bandı, iki farklı kitapta aynı yerde yanlış alarm veriyordu.
- **Çözüm:** Gerçek kenarda noktanın hemen dışı her yerde aynı renktedir (masa ya da sayfalar). Dışı bu tipik renkten farklı olan noktalar atılıyor.

### 7. İlk yüzey yöntemi çok yanlış alarm veriyordu
- **Sorun:** Köşe bölgesinin ortalama renginden farklı "lekeleri" arayan ilk yöntem, kapağın baskısını da hasar sanıyordu.
- **Çözüm:** Yöntem değiştirildi: köşeden itibaren kenar boyunca ince şeritler okunuyor ve köşedeki renk **aynı kenarın ortasındaki renkle** karşılaştırılıyor. Böylece kapağın kendi rengi ve deseni karşılaştırmayı bozmuyor.

### 8. Eşikler tek bir açıyı "ezberlemişti"
- **Sorun:** Eşikler ~58° çekimlerine bakılarak seçildiği için sistem 58°'de %96 bulurken diğer açılarda belirgin şekilde kötüleşiyordu.
- **Çözüm:** Yüzey kontrolünün eşiği **her görüntünün kendisinden** hesaplanır hale getirildi:
  - her kenarın eşiği = o kenarın renk oynamasının ortancası + 8 × gürültü (MAD)
  - ayrıca o fotoğraftaki bütün kenar eşiklerinin %90'lık değeri bir taban olarak kullanılıyor
- **Etki:** Toplam hata neredeyse aynı kaldı, ama hatalar açılara eşit dağıldı; sistem artık tek bir açıyı kayırmıyor.

### 9. Burkulma turkuaz kitapta sürekli alarm veriyordu
- **Sorun:** Sabit 3 mm eşikle burkulma, turkuazın sırt-üst köşesinde 4 kez alarm verdi.
- **İnceleme:** Turkuaz kitabın kapağı bütünüyle 2–3 mm kavisli çıktı; kitap ters çevrilince kavis kayboluyor. Gerçek ama gözle fark edilmeyen bir eğrilik.
- **Çözüm:** Burkulma eşiği de görüntüye göre yapıldı: bir bölge **aynı fotoğraftaki diğer bölgelerden** belirgin şekilde yüksekse alarm. Kapağın genel kavsi artık hasar sayılmıyor.
- **Etki:** Turkuazdaki 4 yanlış alarm kalktı, başka hiçbir sonuç değişmedi.

### 10. Büyük kopmuş köşeler gözden kaçabiliyordu
- **Sorun:** Görüntüde yapay olarak "koparılan" köşelerle yapılan testte, 2 cm'den büyük kopmalar "ölçülemedi" sayılıp kaçırılıyordu.
- **Sebep:** Köşe ucu, gerçek ucu yalnızca olması gereken noktadan 15 piksel içeriye kadar arıyordu.
- **Çözüm:** Arama aralığı 60 piksele çıkarıldı; bu aralıkta hiç kapak bulunamazsa köşe "en az bu kadar eksik" sayılıyor.
- **Etki:** 4 cm'lik kopma bile doğru ölçülüyor; mevcut 54 çekimin sonuçlarında hiçbir değişiklik olmadı.

## Denenip İşe Yaramayanlar

Bu sürümde birçok iyileştirme fikri denendi. Asıl koda dokunmadan, kodun bir **deneme kopyası** üzerinde her fikir 54 çekimin tamamında çalıştırılıp sonuçları karşılaştırıldı (deneme kopyasının asıl sistemle birebir aynı sonucu verdiği önceden doğrulandı). Aşağıdakiler sonucu iyileştirmediği için asıl koda eklenmedi.

### Beyaz kapaktaki yanlış alarmları kaldırmak

Beyaz kitabın üst kapağında, sağlam bir köşede sistem tutarlı şekilde "aşınma var" diyor.

| Denenen | Fikir | Sonuç |
|---|---|---|
| Eşik ayarları (taban yükseltme, tavan, parlaklık ağırlığı, yerel gürültü) | Eşiği daha temkinli yapmak | Yanlış alarm azalınca turkuaz alt kapaktaki soluk gerçek hasarlar da kayboluyor; toplam hata iyileşmiyor |
| En küçük renk farkı (5–7) | Gözün fark edemeyeceği farkları saymamak | Küçük kazanç (toplam hata 26 → 24–25), sorunu çözmüyor |
| Derinlik maskesiyle ayıklama | Köşedeki farklı görünen bölge kitaba değil masaya ait olabilir | Derinlik kenarda ~1.5 cm bulanık; birkaç piksellik bölgeyi ayırt edemiyor |
| Masa rengindeki pikselleri saymamak | O bölge masa renginde olabilir | Ezik karton da koyu göründüğü için gerçek hasarlar da kayboluyor |
| Simetri (karşı köşeyle karşılaştırma) | Kitabın yapısından gelen fark iki köşede de aynı olur | Mor ve turkuazda iki köşe de hasarlı, birbirini götürüyor; etki tek köşede |
| Şekil doğrulaması | Renk alarmı köşenin şekli de bozuksa geçerli sayılsın | Sağlam köşeler de doğal olarak yuvarlak; yanlış alarm azalırken gerçek hasar da kayboluyor |
| Dış şeritte daha yüksek alt sınır | Kapak kenarının dışını daha temkinli değerlendirmek | Beyaz alt kapaktaki gerçek hasar yanlış alarmla aynı görünüyor; ikisi birlikte kayboluyor |

**Önemli bir bulgu:** Başta bu alarmın, ciltli kitapta kapağın sayfalardan taşmasıyla köşede görünen siyah masa parçasından ("kama") geldiği düşünüldü. Ayrıntılı ölçüm, alarm veren bölgenin aslında **daha parlak** olduğunu gösterdi; büyük olasılıkla kapak kartonunun açık renkli kalınlık kenarı. Bu bölge, beyaz alt kapaktaki **gerçek** hasarla neredeyse aynı görünüyor. Bu çözünürlükte ikisini ayırt etmek mümkün olmadı. Bir ihtimal de o köşede gözden kaçmış hafif bir aşınma olması.

### Köşe ucunu iyileştirmek

| Denenen | Sonuç |
|---|---|
| Köşenin şekline bakmak (kenarların cetvelden ayrılma mesafesi, asimetri, eksik alan) | Sağlam ve hasarlı köşeleri ayırma gücü şimdiki yöntemden düşük (AUC 0.58–0.64, şimdiki 0.66). 1 piksel ≈ 1 mm'de doğal yuvarlaklık ile hafif hasar aynı birkaç pikselde kalıyor |
| Eşiği piksel boyuna göre ölçeklemek | İyileşme yok |

### Diğer kontrollerde görüntüye göre eşik

| Kontrol | Sonuç |
|---|---|
| Ezilme, köşe kenarı | Sabit eşikle zaten alarm vermiyorlardı; görüntüye göre eşik sadece yanlış alarm ekledi |
| Burkulmaya köşede renkli görüntüden destek | Derinliğin kenar yakınındaki sistematik hatası yüzünden hasarlı ve sağlam köşeler ayrışmadı (turkuazın genel kavisini ortaya çıkardı) |

### Alt kapaktaki hasarları yakalamak

| Denenen | Fikir | Sonuç |
|---|---|---|
| Normal çekimde yan yüzün alt kenarına bakmak | Alt kapağın kenarı normal çekimde de görünür | Kenar masaya çok yatık ve gölgede; çoğu çekimde bulunamadı ya da güvenilir ölçülemedi |
| Dış şeridi daha derine uzatmak | Yan yüzdeki ezilme daha geniş alanda görünür | Alt kapakta bulunan 17 → 26, ama beyazda yanlış alarm 8 → 31: her köşeye "hasar" diyor |
| Zayıf kanıtları birleştirmek | Eşiğin altındaki iki zayıf iz birlikte hasar sayılsın | Değişiklik yok: kaçırılan köşelerde zayıf bir iz bile yok |

### Öğrenen yaklaşımların riski

Ayarları 2 kitaba bakarak seçip 3. kitapta denemek ("bir kitabı dışarıda bırak"), mor ve turkuaz için seçilen ayarın genelleştiğini gösterdi. Beyaz kitap dışarıda bırakıldığında ise baskılı kapaklardan öğrenilen ayar beyaz kapakta **26 yanlış alarm** verdi. 3 kitapla veriden öğrenen yöntemler (makine öğrenmesi gibi) ezber riski taşıyor; bu yüzden v1'de az parametreli, her görüntünün kendisinden hesaplanan eşikler tercih edildi.

### Çıkarılan sonuç

Alt kapaktaki kaçırmalar ve beyaz kapaktaki yanlış alarm için denenen yazılım çözümlerinin hiçbiri işe yaramadı; çünkü sorun **görüntünün içindeki bilgide**. Bu hasarlar 720p'de 1–2 piksel kaplıyor ya da hiç iz bırakmıyor. Çözüm yazılımda değil çekimde: daha yüksek çözünürlük (v2), yan ışık ya da daha uygun bir zemin.

## Bilinen Sınırlar

- **Alt kapaktaki yan yüz hasarları:** Kartonun yan yüzündeki ezilmeler yalnızca orta açılarda (~57–59°) görünüyor; çok tepeden (47°) ya da çok yandan (70°) bakınca kaçırılıyor.
- **Beyaz kapakta yanlış alarm:** Temiz, açık renkli kapaklarda bir köşede tutarlı yanlış alarm var.
- **Test edilemeyen kontroller:** Burkulma, ezilme ve köşe kenarının doğru tespit yeteneği ölçülemedi; veri setinde bu türde hasar yok.
- **Sağlam köşe örneği az:** Ölçülebilen sağlam köşelerin hepsi beyaz kitaptan. Yanlış alarm oranı başka kapaklarda farklı olabilir.
- **Küçük veri seti:** Sonuçlar 3 kitaba dayanıyor; boy düzeltme çarpanı gibi ayarlar yeni kitaplarla doğrulanmalı.
- **Tek yüz:** Tek çekim ürünün yalnızca görünen yüzünü kontrol eder; iki yüz için ürün çevrilip iki kez çekilmeli.

## Sonraki Adım: v2

Denenen yazılım çözümleri kaçırılan hasarların görüntüde neredeyse hiç iz bırakmadığını gösterdi. v2'de kamera yerinden oynatılmadan renkli kameranın çözünürlüğü **720p'den 1440p'ye** çıkarılacak. Aynı köşe iki kat daha fazla piksel kaplayacak.

Beklenen:
- Alt kapaktaki soluk yan yüz hasarlarının görünür hale gelmesi
- Köşe ucunda doğal yuvarlaklık ile hafif hasarın ayrışması
- Köşe şekil analizinin anlamlı hale gelmesi

Derinliğe dayalı ölçümler (burkulma, ezilme, kalınlık) değişmeyecek; derinlik kamerasının çözünürlüğü aynı kalıyor.

**Sonuç:** 1440p beklenen kazancı getirmedi, 720p'ye geri dönüldü. Ayrıntılar: [v2 notu](../v2_1440p/README.md).