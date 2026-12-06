# SentinelAI

SentinelAI, yerel Docker ortamında çalışan bir observability ve anomaly-detection
prototipidir. Beş demo servisin gerçek HTTP, database, runtime ve queue telemetry'sini
OpenTelemetry ile toplar. Bu veriden beş dakikalık feature pencereleri üretir, baseline
detector'lar ve Isolation Forest ile anomali arar, ilişkili anomalileri olaylara (incident)
bağlar. Bir olayın kök nedeni için dış bir LLM API'sinden öneri istenebilir. Bu öneri yalnızca
tavsiye niteliğindedir ve hiçbir işlemi otomatik başlatmaz.

Arayüz Türkçedir. `Service`, `latency`, `queue`, `p95` ve `error rate` gibi teknik terimler
İngilizce kalır.

> Bu repository yerel development ve demo ortamı içindir. Production deployment içermez.
> Fault injection yalnızca allowlisted yerel demo servislerde çalışır.

## Mimari

```text
             Vue 3 dashboard (localhost:5174)
                         │
         Django REST API + JWT (localhost:8000)
            │                      │
   PostgreSQL                Redis + Celery worker + Celery Beat
   raw event → minute aggregate → features.v2 → detection → incident
            ▲
   OpenTelemetry Collector (4317 / 4318)
            ▲
   orders-api → payments-api → inventory-api → notifications-api → reporting-worker
```

Demo servisler telemetry'yi OTLP ile Collector'a gönderir. Collector bunu kimliği doğrulanmış
`/api/otlp/` uç noktasıyla API'ye iletir. Celery Beat her dakika aggregate üretir, her beş
dakikada feature penceresi oluşturup skorlar ve süresi dolan raw event'leri siler.

## Repository haritası

| Klasör | İçerik |
|---|---|
| `backend/` | Django projesi (`config/`) ve tek uygulama `demo/` |
| `backend/demo/views/` | API uç noktaları, alana göre: `ingestion`, `telemetry`, `overview`, `incidents`, `detection`, `faults`, `orders`, `health` |
| `backend/demo/models/` | Veri modelleri: `telemetry`, `detection`, `incidents`, `experiments`, `orders` |
| `backend/demo/telemetry_pipeline/` | Raw event saklama, dakika aggregate'i, feature pencereleri, veri kalitesi |
| `backend/demo/detection/` | Baseline detector'lar, Isolation Forest, değerlendirme, model hazırlığı |
| `backend/demo/` (diğer) | `otlp_ingestion.py`, `incidents.py`, `incident_analysis.py`, `faults.py`, `tasks.py` (Celery) |
| `backend/demo/management/commands/` | Deney ve değerlendirme komutları (aşağıdaki tablo) |
| `frontend/src/views/` | Sayfalar: landing, giriş, iletişim ve panel ekranları |
| `frontend/src/components/` | `public/` (landing ve iletişim), `dashboard/` (panel), `shared/` (ortak parçalar) |
| `frontend/src/styles/` | `tokens`, `base`, `app`, `public`, `dashboard` stilleri, `styles.css` sırayla yükler |
| `frontend/src/stores/`, `telemetry/`, `analysis/` | Pinia store'ları, API istemcileri ve ekran mantığı |
| `demo-services/` | Beş bağımsız Django demo servis ve worker'ları |
| `telemetry/` | OpenTelemetry Collector yapılandırması |
| `workload/` | Gerçek sipariş trafiği üreten workload runner |
| `docs/` | Rehberler ve geçmiş raporlar, giriş noktası [docs/README.md](docs/README.md) |
| `specs/` | Spec'ler, aktif işler ve `archive/` altında tamamlananlar |

## Gereksinimler

- Git
- Docker Desktop veya Compose plugin'i ile Docker Engine
- Docker için en az 6 GB boş RAM
- Boş portlar: `5174`, `8000`, `4317`, `4318`

Host makinede Python, Node.js, PostgreSQL veya Redis kurulumu gerekmez.

## Hızlı başlangıç

### 1. Repository'yi klonlayın

```bash
git clone https://github.com/yasinserhatpeker/sentinel-AI.git
cd sentinel-AI
```

### 2. Yerel environment değerlerini oluşturun

```bash
cp .env.example .env
```

`.env` içindeki bütün placeholder değerleri değiştirin. Bu değerler yalnızca yerel ortam
içindir ve Git'e commit edilmez. Rastgele bir değer üretmek için:

```bash
openssl rand -hex 32
```

Zorunlu anahtarlar `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `POSTGRES_DB`, `POSTGRES_USER` ve
`POSTGRES_PASSWORD` değerleridir. `SENTINEL_OTLP_INGEST_KEY` boş kalırsa OTLP yolu kapalı
kalır ve dashboard'a telemetry gelmez. Olay analizi için LLM anahtarı isteğe bağlıdır.

### 3. Stack'i başlatın

```bash
docker compose up -d --build
docker compose ps
```

İlk build birkaç dakika sürebilir. API açılırken migration'ları kendi çalışma alanında üretip
uygular. Migration dosyaları repository'de tutulmaz.

### 4. Yerel hesabınızı oluşturun

Hesaplar Git'te veya `.env` içinde tutulmaz. Geliştirici hesabı için:

```bash
docker compose exec api python manage.py createsuperuser
```

Ardından [http://localhost:5174](http://localhost:5174) adresinden giriş yapın. Giriş ekranı
username veya e-posta kabul eder. Son kullanıcı için süper kullanıcı yerine
[operatör hesabı](docs/guides/operator-access.md) açın. Operatör izleme ve olay ekranlarını
görür, geliştirici işlemlerine erişemez.

### 5. Gerçek trafik üretin

```bash
docker compose --profile workload up -d --build workload-runner
```

Runner, sipariş akışına sınırlı ve gerçek istekler gönderir. Dashboard yalnızca bu
isteklerden ve tamamlanan background job'lardan gelen telemetry'yi gösterir. Ayrıntılar
[docs/detection/model-readiness-workload.md](docs/detection/model-readiness-workload.md)
içindedir.

## Dashboard ekranları

| Ekran | Gösterdiği |
|---|---|
| Ana sayfa | Sistemin kısa özeti ve Sentinel'in son bulguları |
| Genel durum | Bütün servislerin sağlığı, en yavaş `p95 latency`, aktif fault'lar |
| Servisler | Seçilen servisin HTTP, runtime, database ve queue metrikleri |
| Olaylar | İlişkili anomaliler, teknik kanıtlar ve kök neden önerisi |
| Deneyler | Kontrollü fault deneyleri (yalnızca geliştirici) |

Bir metrik henüz gözlemlenmediyse arayüz sıfır uydurmaz, eksik veri olarak gösterir.

## Telemetry ve anomaly pipeline

```text
Raw telemetry event (varsayılan 3 gün, RAW_TELEMETRY_RETENTION_DAYS)
        ↓
1 dakikalık aggregate
        ↓
5 dakikalık features.v2 penceresi (lag, rolling, zaman ve bağımlılık bağlamı)
        ↓
Static threshold / Median-MAD / aktif Isolation Forest
        ↓
Detection decision → incident → isteğe bağlı kök neden önerisi
```

Eksik sinyaller sıfır yerine `NULL` kalır. Yeni bir Isolation Forest modeli eğitilir, ama
aktif hale getirmek ayrı ve insan onaylı bir adımdır. Ayrıntılar:

- [Telemetry ve OTLP](telemetry/README.md)
- [Feature pipeline](docs/telemetry/feature-pipeline.md)
- [Anomali tespiti ve kontrollü fault'lar](docs/detection/anomaly-detection-and-faults.md)
- [Olay korelasyonu](docs/incidents/correlation.md)

Var olan aggregate geçmişinden feature pencerelerini hemen üretmek için (tekrar çalıştırmak
güvenlidir, satırlar upsert edilir):

```bash
docker compose exec api python manage.py shell -c '
from demo.models import TelemetryAggregate
from demo.telemetry_pipeline import backfill_feature_windows
first = TelemetryAggregate.objects.order_by("window_start").values_list("window_start", flat=True).first()
last = TelemetryAggregate.objects.order_by("-window_start").values_list("window_start", flat=True).first()
print(backfill_feature_windows(first, last) if first and last else 0)
'
```

## Yönetim komutları

Hepsi `docker compose exec api python manage.py <komut>` ile çalışır.

| Komut | Ne yapar |
|---|---|
| `verify_fault_experiments` | Sekiz fault türünü kısa süreli dener (smoke doğrulaması) |
| `run_full_fault_holdout` | Sekiz fault türünü gerçek trafik altında altışar dakika çalıştırır, modeli aktive etmez |
| `finalize_fault_evaluations` | Tamamlanan pencereleri skorlar ve fault ground truth'una göre değerlendirir |
| `show_model_scores` | Aktif model ve baseline'lar için F1 ve recall gösterir |
| `compare_fault_detectors` | Aynı fault pencerelerinde detector'ları karşılaştırır |
| `model_data_growth` | Normal veri birikimini ve eğitim kapısını raporlar (salt okuma) |
| `benchmark_rcaeval` | Isolation Forest'ı RCAEval veri setiyle dışarıda doğrular (salt okuma) |
| `ensure_local_additive_schema` | Entrypoint'in kullandığı yerel şema onarımı, elle çalıştırılmaz |

Sekiz fault türü: `high_latency`, `error_burst`, `database_slowdown`, `queue_backlog`,
`cpu_spike`, `database_load`, `memory_pressure`, `task_failure`.

## Development komutları

Backend kodu image içine kopyalanır. Backend değişikliğinden sonra yeniden build edin:

```bash
docker compose up -d --build api worker beat
```

Frontend bind-mount ile çalışır, Vite değişiklikleri kendisi yeniler.

Testler ve kontroller:

```bash
docker compose run --rm --build --no-deps api python manage.py test demo --settings=config.test_settings
PYTHONPATH=demo-services python3 -m unittest common.test_fault common.test_telemetry
docker compose run --rm frontend npm test
docker compose run --rm frontend npm run build
docker compose config --quiet
```

`npm run build` önce `vue-tsc --noEmit` ile tip kontrolü yapar.

Loglar:

```bash
docker compose logs -f api worker beat
docker compose logs -f orders-api
```

Durdurmak için `docker compose down` yeterlidir. `docker compose down -v` bütün yerel
veritabanlarını, hesapları ve telemetry'yi kalıcı olarak siler.

## Sorun giderme

| Belirti | Kontrol |
|---|---|
| Dashboard açılmıyor | `docker compose ps` ile `api` ve `frontend` servislerinin çalıştığını doğrulayın |
| Giriş başarısız | Hesabı `createsuperuser` ile oluşturun veya [operatör grubunu](docs/guides/operator-access.md) kontrol edin |
| Telemetry görünmüyor | `SENTINEL_OTLP_INGEST_KEY` dolu mu, trafik üretiliyor mu, `docker compose logs otel-collector api` |
| Collector eski ayarla çalışıyor | `docker compose restart otel-collector` |
| Backend kodu eski görünüyor | `docker compose up -d --build api worker beat` |
| Bir port kullanımda | Çakışan süreci durdurun veya `docker-compose.yml` içindeki host portunu değiştirin |

## Katkı akışı

Değişiklikten önce [CLAUDE.md](CLAUDE.md) dosyasını okuyun. `AGENTS.md` yalnızca ona yönlendirir.
Kapsamlı işler [specs/README.md](specs/README.md) içindeki spec akışını izler:
`draft → active → done`, tamamlanan spec'ler `specs/archive/` altına taşınır.

Yeni işler `feature/<konu>`, hata düzeltmeleri `fix/<konu>`, araç ve bakım işleri
`chore/<konu>` dalında yapılır. Dallar `core-development` dalından açılır ve pull request ile
yine `core-development` dalına birleştirilir. `core-development`, istendiğinde `main` dalına
birleştirilir. Birleştirilen dal silinir.

## CI

[`.github/workflows/ci.yml`](.github/workflows/ci.yml), `core-development` ve `main` dallarına
açılan her pull request'te ve bu dallara her push'ta üç işi paralel çalıştırır:

| İş | Ne yapar |
|---|---|
| `backend` | Django testleri (SQLite, `config.test_settings`) ve demo servis testleri |
| `frontend` | `npm ci`, `npm test`, `npm run build` (vue-tsc ve Vite) |
| `runtime-smoke` | Değişen satırlarda boşluk kontrolü, Compose doğrulaması, stack'i `.env.example` ile ayağa kaldırma, API ve dashboard yanıtı, her durumda temizlik |

Üç iş de iki dalda zorunlu kontroldür. CI yalnızca `.env.example` içindeki örnek değerleri
kullanır, hiçbir secret ya da dış servis gerektirmez. Yayınlama ve sunucuya kurulum (CD)
uygulama canlıya alınırken ayrı bir spec ile eklenecek.
