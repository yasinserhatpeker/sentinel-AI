# Servisleri bağlamak

Kurulum sayfası (`/kurulum`) bir projeye servis bağlamayı üç adımda anlatır. Bu belge aynı
adımları ve her bağlantı yolunun ne zaman seçileceğini açıklar.

## 1. Anahtar oluşturun

Anahtar, ölçümlerin hangi projeye ait olduğunu belirler. Bir kez gösterilir. Kurulum
sayfasında kaldığınız sürece 2. adımdaki anahtar satırına kendiliğinden yazılır. Sayfadan
çıkınca yalnızca kısa öneki (`snt_ab12cd34_…`) görünür.

Anahtar her zaman bir ortam değişkeninde (`SENTINEL_INGEST_KEY`) ya da `.env` dosyasında
durur. Collector ayar dosyasına yazılmaz. Böylece ayar dosyası depoya girse bile anahtar
girmez.

## 2. Servislerinizi bağlayın

| Yol | Ne zaman | Ne kopyalanır |
|---|---|---|
| **Doğrudan** (varsayılan) | Servis OpenTelemetry kütüphanesiyle ölçüm üretiyor ve araya başka program koymak istemiyorsunuz | Servisin ortam değişkenleri |
| **Docker Compose** | Servisler Compose ile çalışıyor ve ölçümleri tek noktadan göndermek istiyorsunuz | `.env` satırı, `sentinel-collector` servisi ve `sentinel-collector.yaml` |
| **Mevcut Collector** | Zaten bir OpenTelemetry Collector çalıştırıyorsunuz | Anahtar satırı ve eklenecek processor ile exporter |

Doğrudan yolda servis `<adres>/api/otlp/v1/traces` adresine `http/protobuf` ile gönderir.
SDK bu yolu `OTEL_EXPORTER_OTLP_ENDPOINT` değerinin sonuna kendisi ekler. Bazı SDK'lar
varsayılan olarak gRPC kullandığı için `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf`
satırı gereklidir. Sentinel log almadığı için loglar kapalıdır.

Compose yolunda servisler ölçümlerini `http://sentinel-collector:4318` adresine gönderir.
Aktarıcı da onları Sentinel'e iletir.

## 3. Bağlantıyı kontrol edin

Kurulum sayfası beş saniyede bir projeyi yeniden okur ve en fazla on dakika bekler.
Sekme arka plandayken istek göndermez. Yeni bir servis geldiğinde "orders-api bağlandı"
yazar ve bir bildirim gösterir. Süre dolarsa "Yeniden kontrol et" ile tekrar başlatılır.
Kontrol, ayar parçalarından biri kopyalandığında kendiliğinden başlar.

## Ortam adı

Sentinel her ölçümde `deployment.environment.name` ister. Bu alan yoksa ölçüm reddedilir.
Üç yolun ayarı da varsayılan olarak `production` gönderir. Collector yollarında bu değer
yalnızca servis kendi ortam adını göndermiyorsa eklenir. Test ortamını ayrı görmek için
değeri örneğin `staging` yapın. Küçük harf, rakam ve tire kullanılabilir, en fazla 32
karakter.

## Sürüm yayınları

Kurulum sayfasının "Gelişmiş" bölümündeki istek, bir yayın bittiğinde servis ve sürüm
adını Sentinel'e bildirir. Ayrıntılar için [olay korelasyonu](../incidents/correlation.md)
belgesine bakın.

## Elle doğrulama (2026-12-05)

- **Doğrudan yol:** Kurulum sayfasındaki ortam değişkenleriyle çalışan bir test servisi
  (`kontrol-api`) birkaç saniyede "bağlandı" olarak göründü. Adres Docker ağının içindeki
  API'ydi.
- **Compose yolu:** Arayüzün ürettiği `sentinel-collector.yaml` ile çalışan geçici bir
  Collector üzerinden gelen `compose-kontrol` servisi göründü. Servis ortam adı
  göndermediği için Collector `production` değerini ekledi.

İki denemede de geçici anahtar kullanıldı ve iş bitince iptal edildi.
