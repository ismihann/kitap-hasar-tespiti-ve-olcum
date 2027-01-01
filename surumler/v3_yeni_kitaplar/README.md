# v3: Alttaki Kapak Kontrolü ve Yeni Kitaplarla Test

15 Aralık 2026 – 1 Ocak 2027. Bu sürümün iki amacı vardı:

1. **Alt kapaktaki hasarları yakalamak.** v1'de ve v2'de sistemin en zayıf noktası buydu.
2. **Sistemi hiç görmediği kitaplarda denemek.** 5 yeni kitap, eşikler değiştirilmeden test edildi.

Kitap bölümünün son hâli budur. Sonraki iş kartonpiyer.

**Kısaca sonuç:**
- **Alttaki kapak kontrolü** eklendi. Artık her çekimde iki kapak birden kontrol ediliyor. Eski kitaplarda her açıda hasarlı köşelerin bulunması **34/45 → 44/45**'e çıktı.
- **Yeni 5 kitapta**, eşikler değiştirilmeden: hasarlı kitapların **hepsi** (9/9 çekim) "hasarlı" bulundu. Görüntüdeki hasarlı köşelerin **13/15**'i bulundu.
- **En iyi çekim düzeninde** (test 3) en **2.0 mm**, boy **1.3 mm** hatayla ölçüldü. v1'de 3 kitaptan bulunan boy düzeltme çarpanı yeni kitaplarda da tuttu.
- **Zayıf noktalar:** yeni kitaplarda yanlış alarm (koyu kapaklı kitap hariç 11), koyu kapağın siyah zeminde ölçülememesi, kalınlığın hep ~2.7 mm fazla çıkması.

Bu sürümün kodu: `v3` etiketi. Önceki sürümler: [v1](../v1_temel/README.md) · [v2](../v2_1440p/README.md)

---

## Bu sürümde ne değişti

| Değişiklik | Dosya | Ne yapar |
|---|---|---|
| **Alttaki kapak kontrolü** | `araclar/hasar/alt_kose.py` | Masaya yatan kapağın, yan yüzden görünen köşelerinde eksik/ezik arar |
| **Derinlik bekçisi** | `adimlar/a05_olcum.py` | Arka kenar yanlış çizgiye oturursa derinlikten bulunan kenarla düzeltir |
| **Gri gölge kuralı** | `araclar/hasar/yuzey.py`, `ayarlar.yaml` (`gri_golge_c`) | Köşedeki renksiz koyulaşmayı (gölge) hasar saymaz |
| **Okunur çıktı adları** | `araclar/grup.py` | `aci23_beyaz` → `58_beyaz_ust_1` (açı_kitap_kapak_sıra) |
| **Yeni çekim programı** | `capraz_cek5.py` | Kitap adları komut satırından; eski klasörlerle numara çakışmasını önler |
| **Yeni kitapların gerçek değerleri** | `veri/gercek_olculer.csv`, `veri/gercek_hasar.csv` | 5 kitabın cetvel ölçüleri ve köşe köşe hasarları |
| **3 test grubu** | `ayarlar.yaml` | `test_aci_50_derece`, `test2_aci_48_derece`, `test3_aci_46_derece` |

### Güncel mimari

Yeşil kutular bu sürümde eklenenler.

```mermaid
flowchart LR
    subgraph A05["a05 Ölçüm"]
        direction TB
        O1["Kapak düzlemi (RANSAC)<br/>+ kaba dörtgen (derinlik)"] --> O2["Kenarları renkli görüntüde<br/>hassaslaştır"]
        O2 --> O3{"Derinlik bekçisi<br/>arka kenar, derinlik kenarından<br/>3 px'ten uzak mı?"}
        O3 -->|hayır| O4["Kenar aynen kalır"]
        O3 -->|evet| O5["Derinliğe en yakın aday<br/>(yoksa derinlik kenarı)"]
        O4 --> O6["Köşeler 3D'ye → en, boy, kalınlık"]
        O5 --> O6
    end
    subgraph A06["a06 Hasar"]
        direction TB
        subgraph UST["Üstteki kapak (9 bölge)"]
            H1["Burkulma"]
            H2["Ezilme"]
            H3["Köşe–kenar"]
            H4["Köşe ucu"]
            H5["Yüzey<br/>+ gri gölge kuralı"]
        end
        subgraph ALT["Alttaki kapak"]
            H6["Alttaki kapak köşesi"]
        end
    end
    A05 --> A06
    A06 --> K{"Bir kontrol<br/>eşiği aştı mı?"}
    K -->|evet| HS["HASARLI"]
    K -->|hayır| SG["SAĞLAM"]
    classDef yeni fill:#d8f5d0,stroke:#3a8a2e,color:#000
    class O3,O5,H5,H6 yeni
```

---

## Yeni kitaplarla test

### Kitaplar

Gerçek ölçüler 30 cm'lik cetvelle alındı. Gerçek hasarlar kitaplara bakılarak köşe köşe yazıldı.

| Kitap | Adı | Kapak | En × Boy × Kalınlık (mm) | Gerçek hasar |
|---|---|---|---|---|
| kitap1 | Telecommunications Technologies Reference | kalın cilt, açık renk | 190 × 238 × 46 | üst ve alt kapakta ağız–alt köşe |
| kitap2 | Voice over IP Fundamentals | kalın cilt, açık renk | 189 × 238 × 30 | **sağlam** |
| kitap3 | Makina Elemanları | ince, **koyu** | 159 × 232 × 35 | **sağlam** |
| kitap4 | The Road to IP Telephony | ince, açık renk | 187 × 230 × 24 | üst kapakta ağız–alt köşe (yuvarlanmış) |
| kitap5 | Makina Elemanları Problemleri | ince, açık renk, tam kapanmıyor | 192.6 × 274 × 32 | alt kapakta ağız–üst ve ağız–alt köşe (kabarık) |

> **Dürüstlük notu:** kitap4'ün ve kitap5'in hasarları ilk etiketlemede gözden kaçmıştı. Sistem bu köşeleri işaretleyince kitaplara yeniden bakıldı ve hasarlar doğrulandı: kitap4'te köşe yuvarlanmış, kitap5 tam kapanmıyor. Ayrıca **derinlik bekçisi** ile **gri gölge kuralı** yeni kitapların sonuçlarına bakılarak eklendi. Bu yüzden aşağıdaki yeni kitap sonuçları tamamen "kör" değil. Eşikler ise hiç değiştirilmedi.

### Üç test çekimi

Her testte 5 kitap, üst kapak yukarıda, birer kez çekildi (toplam 15 çekim). Testler arasında sadece kameranın açısı, uzaklığı ve kitabın örtü üzerindeki yeri değişti.

| Test | Görüş açısı | Kameranın uzaklığı | Kitabın yeri |
|---|---|---|---|
| Test 1 | 50.0°–52.4° | 71–75 cm | örtünün arka kenarına yakın |
| Test 2 | 46.2°–50.2° | 68–71 cm | biraz daha yakın |
| Test 3 | 44.9°–47.8° | 64–68 cm | **örtünün ortası, arkada siyah pay** |

![Üç test çekimi](../../gorseller/v3_cekim_duzeni.jpg)

*Aynı kitap (kitap4) üç testte. Kitap örtünün ortasına geldikçe ve kamera yaklaştıkça en ölçümü düzeliyor.*

---

## Sonuçlar

### Ölçüm: yeni kitaplar

Ortalama mutlak hata (mm), koyu kapaklı kitap3 hariç. Kalınlıkta işaretli ortalama verildi, çünkü hata her çekimde aynı yönde (fazla).

| Test | En | Boy | Kalınlık |
|---|---|---|---|
| Test 1 | 4.6 | 1.5 | +3.2 |
| Test 2 | 4.1 | 1.5 | +2.5 |
| **Test 3** | **2.0** | **1.3** | **+2.7** |

Test 3'te kitap kitap (gerçek / sistem / fark, mm):

| Kitap | En | Boy | Kalınlık |
|---|---|---|---|
| kitap1 | 190.0 / 184.3 / **−5.7** | 238.0 / 237.9 / −0.1 | 46.0 / 48.6 / +2.6 |
| kitap2 | 189.0 / 187.2 / −1.8 | 238.0 / 237.2 / −0.8 | 30.0 / 31.9 / +1.9 |
| kitap3 | 159.0 / 133.9 / **−25.1** | 232.0 / 232.8 / +0.8 | 35.0 / 38.9 / +3.9 |
| kitap4 | 187.0 / 186.9 / −0.1 | 230.0 / 231.6 / +1.6 | 24.0 / 26.0 / +2.0 |
| kitap5 | 192.6 / 193.1 / +0.5 | 274.0 / 271.4 / −2.6 | 32.0 / 36.1 / +4.1 |

- **Boy** bütün kitaplarda ±3 mm içinde. v1'de yalnız 3 eski kitaptan bulunan düzeltme çarpanı (0.9813) yeni kitaplarda da geçerli çıktı.
- **En** test 3'te kitap1 ve kitap3 dışında ±2 mm içinde. kitap1 her üç testte de 6–8 mm kısa çıkıyor. Kalın cildin sırtı yuvarlak olduğu için cetvel ölçümünün sırtı da kapsıyor olması olası; kontrol edilecek.
- **Kalınlık** her kitapta 2–4 mm fazla. Hata hep aynı yönde olduğu için sabit bir düzeltmeyle giderilebilir (kartonpiyerde sağlam numunelerden).

![Ölçüm örneği](../../gorseller/v3_olcum_kitap1.jpg)

### Ölçüm: eski kitaplar (v3 koduyla yeniden)

| Açı grubu | En | Boy | Kalınlık |
|---|---|---|---|
| ~47° | **0.9** | **0.7** | **1.7** |
| ~57° | 2.4 | 1.3 | 1.9 |
| ~58° | 1.6 | 0.2 | 2.0 |
| ~59° | 3.3 | 1.5 | 2.1 |
| ~70° | 2.9 | 1.5 | 2.1 |

±3 mm içindeki çekimler: **en %85, boy %98, kalınlık %83.** Bu oranlar v1'dekiyle birebir aynı: v3'teki değişiklikler eski ölçümleri bozmadı. En iyi açı ~47°; kartonpiyer düzeni buna göre seçildi.

### Hasar: eski kitaplar (alttaki kapak eklenince)

- **Üstteki kapak:** çekimde yukarı bakan kapak. Ters çekimde bu, kitabın alt kapağıdır.
- **Alttaki kapak:** masaya yatan kapak. Köşeleri yan yüzden görünür.

| Açı | Üstteki kapak | Alttaki kapak | Yanlış alarm | Hasarlı köşe, o açıda en az bir çekimde bulundu |
|---|---|---|---|---|
| ~47° | 9/13 | 8/14 | 0 | 8/9 (v1: 5/9) |
| ~57° | 11/13 | 8/14 | 3 | 9/9 (v1: 7/9) |
| ~58° | 23/26 | 11/28 | 4 | 9/9 (v1: 8/9) |
| ~59° | 10/13 | 9/14 | 1 | 9/9 (v1: 7/9) |
| ~70° | 11/13 | 9/14 | 0 | 9/9 (v1: 7/9) |
| **Toplam** | **64/78 (%82)** | **45/84 (%54)** | **8** | **44/45 (v1: 34/45)** |

- Hasarlı kitabın çekimde "hasarlı" bulunması: **51/54** çekim.
- Sistem "hasar var" dediğinde haklı olma: 109 / (109 + 8) = **%93**.

Hangi kontrol ne buldu (eski kitaplar, görüntü başına):

| Kontrol | Bulduğu hasar | Yanlış alarm | Yalnızca onun bulduğu |
|---|---|---|---|
| Yüzey | 60 | 7 | 38 |
| Alttaki kapak köşesi | 45 | **0** | 45 |
| Köşe ucu | 26 | 1 | 4 |
| Burkulma, ezilme, köşe–kenar | 0 | 0 | 0 |

Alttaki kapak kontrolü eski kitaplarda hiç yanlış alarm vermeden 45 hasar ekledi. Bulduklarının hepsi yeni: üstteki kapak kontrolleri o köşelere hiç bakmıyor.

### Hasar: yeni kitaplar

| Kitap | Gerçek hasar | Test 1 | Test 2 | Test 3 |
|---|---|---|---|---|
| kitap1 | 2 köşe | 2/2 · 1 YA | 2/2 | 2/2 · 2 YA |
| kitap2 (sağlam) | – | ✓ sağlam | ✓ sağlam | 1 YA |
| kitap3 (sağlam, koyu) | – | 3 YA | 4 YA | 2 YA |
| kitap4 | 1 köşe | 1/1 · 1 YA | 1/1 · 1 YA | 1/1 · 1 YA |
| kitap5 | 2 köşe | 1/2 | 2/2 · 2 YA | 1/2 · 2 YA |

*YA = yanlış alarm (sağlam bir bölgeye "hasar" denmesi).*

| Başarı ölçüsü | Sonuç |
|---|---|
| Hasarlı kitabın çekimde "hasarlı" bulunması | **9/9 (%100)** |
| Görüntüdeki hasarlı köşelerin bulunması | **13/15 (%87)** |
| Sağlam kitap2'nin "sağlam" bulunması | 2/3 |
| Kitap bazında doğru karar (kitap3 hariç) | **11/12 (%92)** |
| Yanlış alarm | 11 (kitap3 dahil 20) |
| "Hasar var" dediğinde haklı olma (kitap3 hariç) | 13 / (13 + 11) = %54 |

Yanlış alarmların kaynağı (kitap3 hariç 11): **yüzey 7**, alttaki kapak köşesi 3, ezilme 1.
- Yüzeydeki yanlış alarmlar beyaz kapaklarda. Köşedeki sıyrılma ile gölge/ton değişimi tam ayrılamıyor (bkz. sorun 10).
- Alttaki kapak alarmları hep aynı köşede: kalın ciltli kitaplarda ön-sağ köşe (bkz. sorun 9).

![Alttaki kapak kontrolü](../../gorseller/v3_alt_kose.jpg)

Çekim çekim bütün karşılaştırmalar (eski + yeni, 69 çekim): [ölçüm](gercek_vs_sistem_olcum.csv) · [hasar](gercek_vs_sistem_hasar.csv)

---

## Karşılaşılan Sorunlar ve Çözümleri

| # | Sorun | Çözüm | Sonuç |
|---|---|---|---|
| 1 | Alt kapaktaki hasarlar kaçıyordu | Alttaki kapak kontrolü (`alt_kose`) | ✅ Fiziksel köşe 34/45 → 44/45 |
| 2 | Çıktı adları anlaşılmıyordu | Okunur adlar | ✅ |
| 3 | Çekimde kitap adları karışıyordu | `capraz_cek5.py` | ✅ (adlar elle düzeltildi) |
| 4 | En ölçümü çekimden çekime oynuyordu | Çekim düzeni kuralı | ✅ En 4.6 → 2.0 mm |
| 5 | Arka kenar yanlış çizgiye oturuyordu | Derinlik bekçisi | ✅ −19.0 → −7.7 mm |
| 6 | Sağlam kitapta yanlış alarm | Gri gölge kuralı | ✅ 5 yanlış alarm kalktı |
| 7 | Koyu kapak ölçülemiyor | – | ❌ Sınır olarak kaldı |
| 8 | Kalınlık hep fazla | Sabit düzeltme (kartonpiyerde) | ⏳ |
| 9 | Alttaki kapakta ön-sağ köşe yanlış alarmı | Denendi, eklenmedi | ❌ |
| 10 | Beyaz kapakta yüzey yanlış alarmı | Denendi; kartonpiyerde yüzey kapalı | ⏳ |

### 1. Alt kapaktaki hasarlar kaçıyordu
- **Sorun:** v1'de alt kapak hasarlarının %57'si, v2'de %53'ü bulunuyordu.
- **Sebep:** Bütün kontroller yalnızca yukarı bakan kapağa bakıyordu. Alt kapaktaki bir hasar ancak kitap ters çevrilince görülüyordu. v2 gösterdi ki çözünürlüğü artırmak da bunu çözmüyor.
- **Çözüm:** Çapraz çekimde kamera kitabın yan yüzünü de görür, yani alttaki kapağın kameraya bakan köşeleri görüntüdedir. Yeni kontrol şöyle çalışıyor:
  1. Üst kapağın 3D köşeleri masa düzlemine indiriliyor. Böylece alttaki kapağın köşeleri bulunuyor.
  2. Görünen her köşede kitabın masaya karşı dış çizgisi (silueti) çıkarılıyor.
  3. Kenarların köşeden uzak, sağlam kısmına birer düz çizgi ("cetvel") uyduruluyor.
  4. Köşedeki eksik alan, o kenarın kendi gürültüsüne bölünüyor. Sonuç 2'den büyükse "hasar".
- **Etki:** Her çekimde iki kapak birden kontrol ediliyor. Her açıda hasarlı köşelerin bulunması 34/45'ten **44/45**'e çıktı. Eski kitaplarda 45 yeni hasar bulundu, yanlış alarm 0.

### 2. Çıktı adları anlaşılmıyordu
- **Sorun:** `aci23_beyaz` gibi bir klasör adından hangi açı, hangi kapak, kaçıncı çekim olduğu anlaşılmıyordu.
- **Çözüm:** Çıktılar `açı_kitap_kapak_sıra` biçiminde adlandırılıyor: `58_beyaz_ust_1`, `47_mor_alt`. Ham çekim adları aynı kalıyor, eşleşme `tahminler.json` içindeki `cikti_adlari` alanında.

### 3. Çekimde kitap adları karışıyordu
- **Sorun:** Eski çekim programında kitap her çekimden önce bir tuşla seçiliyordu. Tuşa basılmadığı bir seferde 5 kitabın hepsi `kitap1` adıyla kaydedildi.
- **Çözüm:** `capraz_cek5.py` yazıldı:
  - Kitap adları komut satırından verilir: `python capraz_cek5.py kitap1 kitap2 kitap3 kitap4 kitap5`.
  - Çekim numarası eski klasörlerdeki numaralarla çakışmasın diye eski klasörler de taranır.
  - Açı ve uzaklık canlı gösterilir ve çekimle birlikte kaydedilir.
  - Yanlış kaydedilen adlar kapak görüntülerine bakılarak düzeltildi.
- **Kalan öneri:** Ad seçilmeden kaydetmeyi engellemek.

### 4. En ölçümü çekimden çekime oynuyordu
- **Sorun:** Aynı kitaplarda test 1'de en hatası ortalama 4.6 mm'ydi.
- **İnceleme:** Olası sebepler tek tek denendi:
  - Kapağın masaya göre eğikliği: etkisi yok.
  - Kitabın masada dönük durması: etkisi yok.
  - Kitabın görüntüdeki yüksekliği ve kameranın uzaklığı: kısmen etkili.
  - **Kitabın örtü üzerindeki yeri: en belirgin etken.** Kitap örtünün arka kenarına yakınsa, arka kenarın hemen dışında açık renkli zemin başlıyor ve kenar aramasının renk testi şaşıyor.
- **Çözüm:** Bir çekim düzeni kuralı konuldu: görüş açısı ~46–48°, kamera 64–68 cm uzakta, kitap örtünün ortasında, arkasında siyah pay kalacak.
- **Etki:** En hatası 4.6 → 4.1 → **2.0 mm** (test 1 → 2 → 3). Bu, v2'deki uzak kenar hatasıyla da aynı kaynaklı bir sorun ([v2, sorun 2](../v2_1440p/README.md)).

### 5. Arka kenar yanlış çizgiye oturuyordu (derinlik bekçisi)
- **Sorun:** Test 2'de kitap1'in eni **19 mm** kısa ölçüldü.
- **Sebep:** Arka kenarda renkli görüntü birkaç aday çizgi veriyor ve kapağın iç tarafının kapak renginde olduğu kontrol edilerek biri seçiliyor. Bu çekimde kitap örtünün arka kenarına çok yakındı. Kapağın hemen arkasında açık renk zemin başlıyordu, renk testi şaştı ve yanlış aday seçildi.
- **Çözüm:** Arka kenar için derinlikten ikinci, bağımsız bir kenar bulunuyor: kenar boyunca yüksekliğin kitap kalınlığının yarısının altına düştüğü noktalara bir doğru uyduruluyor. Seçilen renkli kenar çizgisi bu doğrudan **3 pikselden** uzaksa:
  - derinlik doğrusuna en yakın renkli aday seçiliyor,
  - hiç aday yoksa derinlik doğrusu kullanılıyor.
- **Neden sadece arka kenar:** Ön kenarlarda renkli kenar zaten güvenilir. Derinlik ise kenarda ~1.5 cm bulanık, onu her kenara uygulamak ölçümü bozar.
- **Etki:** 69 çekimin **yalnızca 1'inde** devreye girdi: kitap1'in en hatası −19.0 → **−7.7 mm**. Diğer 68 çekimde hiçbir şey değişmedi. Derinlik kenarının bulunamadığı 19 eski çekimde (derinlik gölgesi) bekçi sessiz kalıyor.
- **Denenen:** Eşik 2 piksele düşürülünce kitap5'in ölçümü bozuldu, 3 pikselde kalındı.

### 6. Sağlam kitapta yanlış alarm (gri gölge kuralı)
- **Sorun:** Sağlam kitap2'de yüzey kontrolü 5 yanlış alarm verdi.
- **Sebep:** Köşe yakınında gri bir gölge ya da ton değişimi vardı. Renk farkı ölçüldü:
  - kitap2'nin yanlış alarmlarında renk farkı (a, b kanalları) **0.3–0.7**,
  - koyulaşan gerçek hasarlarda **≥ 2.1**.
  
  Yani gölge "renksiz koyulaşma", gerçek aşınma ise rengi de değiştiriyor.
- **Çözüm:** Köşedeki en uzun renk değişimi hem **koyulaşma** (parlaklık düşüyor) hem de **renksiz** (a, b farkı < 1.5) ise hasar sayılmıyor. Eşik `ayarlar.yaml` içinde: `yuzey_uyarlamali.gri_golge_c: 1.5`.
- **Etki:** 69 çekimde kitap2'nin 5 yanlış alarmı kalktı. **Hiçbir gerçek hasar kaybolmadı.** kitap2 artık 3 testin 2'sinde "sağlam".
- **Not:** 1.5 eşiği mevcut verilere bakılarak seçildi. Kartonpiyer numuneleriyle doğrulanmalı.

### 7. Koyu kapak siyah zeminde ölçülemiyor
- **Sorun:** Koyu kapaklı kitap3'ün eni 17–25 mm kısa ölçüldü. Her testte 2–4 yanlış alarm verdi.
- **Sebep:** Koyu kapak siyah örtüden renkle ayrışmıyor. Kenar araması da renk testi de kapakla zemini ayıramıyor.
- **Karar:** Yazılımla çözülmedi, bilinen sınır olarak kaydedildi. Kartonpiyer beyaz olduğu için bu durum beklenmiyor. Yine de sonraki düzenekte siyah yerine **koyu gri mat** zemin önerildi.

### 8. Kalınlık hep fazla çıkıyor
- **Sorun:** Yeni kitapların hepsinde kalınlık 2–4 mm fazla (ortalama +2.7 mm). Eski kitaplarda turkuaz ve beyazda ~2.5–3 mm fazla, morda doğru.
- **Karar:** Hata hep aynı yönde olduğu için kartonpiyerde sağlam numunelerden sabit bir düzeltme (`kalinlik_ekle_mm`) hesaplanacak.

### 9. Alttaki kapakta ön-sağ köşe yanlış alarmı
- **Sorun:** Kalın ciltli kitaplarda (kitap1, kitap2) alttaki kapağın ön-sağ köşesi sağlamken "hasarlı" çıkabiliyor.
- **Sebep:** Kalın ciltte sayfa bloğu kapaktan içeride kalıyor ve o köşede yan yüz görünüyor. Siluet köşede "eksik" gibi görünüyor.
- **Denenenler:**
  - eşiği 4'e / 6'ya çıkarmak: eski kitaplarda bulunan 45 hasar 38'e / 28'e düştü,
  - farklı gürültü formülleri: gerçek hasarları kaçırttı.
- **Karar:** Eklenmedi. Kartonpiyer düz ve ince olduğu için bu durum beklenmiyor. Ama şu an kontrol ~25 mm'den ince cisimlerde çalışmıyor (dikey kenar 20 mm'den kısa); kartonpiyerde bu sınır ayarlanacak.

### 10. Beyaz kapakta yüzey yanlış alarmı
- **Sorun:** Yeni kitaplardaki yanlış alarmların çoğu (7/11) beyaz kapaklarda yüzey kontrolünden geliyor.
- **Denenenler:**

| Denenen | Fikir | Sonuç |
|---|---|---|
| Renk farkına alt sınır (ΔE 6 / 8 / 10) | Küçük farkları saymamak | Eski kitaplarda bulunan hasar 109 → 108 / 103 / 97 |
| Yüzey kontrolünü tamamen kapatmak | Sorunun kaynağını kaldırmak | Hasarlı kitap yakalama 51 → 45 (eski kitaplar) |
| Beyaz kapakta otomatik kapatmak | Sadece beyazda kapat | Turkuaz kitabın kenarları da beyaz çıktı → aynı kayıp |

- **Karar:** Kitaplarda yüzey kontrolü açık kalıyor, çünkü eski kitaplardaki hasarların çoğunu o buluyor. Kartonpiyerde renk hasarı önemsenmediği için **yüzey kontrolü kapalı** olacak.

---

## Denenip Eklenmeyenler

Hepsi asıl koda dokunmadan, kodun bir deneme kopyasında, 69 çekimin tamamında denendi.

| Denenen | Sonuç |
|---|---|
| Kenar aramada içeri arama 3 / 4 piksel | Etkisiz |
| Canny eşiklerini düşürmek | Eski kitapların ölçümü bozuldu |
| İç renk testini kapatmak | Eski kitapların ölçümü bozuldu |
| Derinlik bekçisi 2 piksel | kitap5 bozuldu |
| Yüzey renk alt sınırı, yüzeyi kapatmak, beyazda kapatmak | Gerçek hasar kaybı (sorun 10) |
| Alttaki köşe eşiği 4 / 6, gürültü formülleri | Gerçek hasar kaybı (sorun 9) |

### Kontrolleri birleştirme denemesi: üç seviyeli karar

Şu an tek bir kontrol eşiği aşarsa karar "hasarlı". Bunun yerine her kontrolün skoru kendi eşiğine bölündü (oran) ve üç seviye denendi:

| Oran | Karar |
|---|---|
| ≥ 2 | HASARLI |
| 1–2 | ŞÜPHELİ (insana sor) |
| < 1 | SAĞLAM |

Yeni kitaplarda (kitap3 hariç 12 karar), yüzey kapalı + üç seviye: **9 doğru, 2 şüpheli, 1 yanlış**. Beyaz ürün için uygun görünüyor, ama veri az olduğu için koda eklenmedi. Kartonpiyerde tekrar denenecek.

---

## Başarı Metrikleri: v1 → v3

| Ölçü | v1 | v2 | v3 |
|---|---|---|---|
| Görünen hasarlı köşeler (üstteki kapak) | %82 (64/78) | %78 (32/41) | %82 (64/78) |
| Alttaki kapak köşeleri (yan yüzden) | yok | yok | %54 (45/84) |
| Her açıda hasarlı köşe bulunması | 34/45 | – | **44/45** |
| Yanlış alarm, eski kitaplar | 8 | 3 (28 çekimde) | 8 |
| En, ±3 mm içinde (eski kitaplar) | %85 | %32 | %85 |
| Boy, ±3 mm içinde (eski kitaplar) | %98 | %82 | %98 |
| Yeni kitaplar: hasarlı kitabı bulma | – | – | **9/9** |
| Yeni kitaplar: en / boy hatası (test 3) | – | – | **2.0 / 1.3 mm** |

*v2 farklı açılarda ve daha az çekimle yapıldı; karşılaştırma birebir değil.*

---

## Bilinen Sınırlar

- **Koyu kapak siyah zeminde ölçülemiyor.** Zemin ile cisim arasında renk farkı olmalı.
- **Kalınlık ~2–3 mm fazla.** Sabit bir düzeltme gerekiyor.
- **Beyaz kapakta yüzey kontrolü** sıyrılma ile gölgeyi tam ayıramıyor.
- **Alttaki kapak kontrolü** kalın ciltte ön-sağ köşede yanlış alarm verebiliyor. ~25 mm'den ince cisimlerde çalışmıyor.
- **Çekim düzeni önemli.** Açı, uzaklık ve cismin zemindeki yeri en ölçümünü doğrudan etkiliyor.
- **Veri az:** 8 kitap (3 eski + 5 yeni). Burkulma, ezilme ve köşe–kenar kontrollerinin bulma gücü hâlâ ölçülemedi; veri setinde bu türde hasar yok.

---

## Sonraki Adım: Kartonpiyer

Kitap bölümü bu hâliyle donduruldu. Kartonpiyer numuneleri geldiğinde plan:

**1. Ürün profili**
- Yüzey kontrolü kapalı (renk hasarı önemsenmiyor).
- Burkulma, ezilme, köşe ucu ve köşe–kenar açık. Kartonpiyerde beklenen hasarlar zaten bunlar.
- İnce parça için `a04` (masadan en az 10 mm) ve alttaki köşe (20 mm) sınırları yeniden ayarlanacak.

**2. Eşikler sağlam numunelerden**
- Eşik = max(k × sağlam numunelerdeki gürültü, ürün toleransı). Yani "sağlamda en fazla bu kadar sapma oluyor, bunun dışı hasar".
- Eşikler bir grup numuneyle seçilecek, **ayrı tutulan** numunelerle doğrulanacak.

**3. Hibrit karar:** geometrik kontroller + sağlam numunelerden öğrenen bir anomali modeli (PatchCore / PaDiM, renkli görüntü + yükseklik haritası).

```mermaid
flowchart LR
    G["Geometrik kontroller<br/>burkulma · ezilme · köşe · kenar"] --> K{Karar}
    A["Anomali modeli<br/>sağlam numunelerden öğrenir"] --> K
    K -->|"geometri toleransı aştı"| H["HASARLI"]
    K -->|"yalnız anomali skoru yüksek"| S["ŞÜPHELİ"]
    K -->|"ikisi de normal"| OK["SAĞLAM"]
```

Sistem çalışırken biriken veriyle (insanın onayladığı kararlar) küçük bir karar modeli de eğitilebilir.

**4. Kalite sınıfı**

| Durum | Sınıf |
|---|---|
| Hasar yok, ölçüler toleransta | 1. kalite |
| Hasar yok, ölçüler tolerans dışında | 2. kalite |
| Hasar var | 3. kalite |

**5. Düzenek**
- Kamera ve parça yeri bantla işaretlenecek, köşe dayama kullanılacak.
- Sabit ~47°, 60–67 cm.
- Koyu gri mat zemin.
- Gerçek ölçüler kumpasla alınacak.

**6. Şirketten istenecekler:** parça boyutu ve kalınlığı, ölçü toleransı, üç kalite sınıfının tanımı, çok sayıda sağlam numune.
