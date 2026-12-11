# Dokümantasyon

Bu klasör SentinelAI'ın güncel rehberlerini ve geçmiş kayıtlarını içerir. Kurulum ve
genel bakış için kökteki [README](../README.md) dosyasından başlayın.

## Rehberler

| Belge | Ne zaman okunur |
|---|---|
| [guides/local-dashboard.md](guides/local-dashboard.md) | Yerel dashboard'u, demo servislerini ve arıza denemelerini çalıştırırken |
| [guides/connect-services.md](guides/connect-services.md) | Bir projeye servis bağlarken: üç bağlantı yolu, anahtar ve ortam adı |
| [guides/operator-access.md](guides/operator-access.md) | Son kullanıcı için operatör hesabı açarken |
| [guides/ai-assisted-development.md](guides/ai-assisted-development.md) | Spec akışını ve AI destekli geliştirme kurallarını öğrenirken |

## Telemetri

| Belge | Ne zaman okunur |
|---|---|
| [../telemetry/README.md](../telemetry/README.md) | OpenTelemetry Collector ve OTLP ile veri alma (ana yol) |
| [telemetry/envelope.md](telemetry/envelope.md) | Doğrudan gönderim API'si `telemetry.v1` sözleşmesi |
| [telemetry/feature-pipeline.md](telemetry/feature-pipeline.md) | Saklama katmanları ve beş dakikalık feature pencereleri |

## Anomali tespiti

| Belge | Ne zaman okunur |
|---|---|
| [detection/anomaly-detection-and-faults.md](detection/anomaly-detection-and-faults.md) | Detector'lar, Isolation Forest yaşam döngüsü, kontrollü arızalar ve değerlendirme |
| [detection/model-readiness-workload.md](detection/model-readiness-workload.md) | Gerçek trafik üretimi ve modelin eğitime hazır olup olmadığı |
| [detection/external-validation.md](detection/external-validation.md) | Dış veri setiyle (RCAEval) doğrulama |

## Olaylar

| Belge | Ne zaman okunur |
|---|---|
| [incidents/correlation.md](incidents/correlation.md) | Anomalilerin olaylara bağlanması ve kök neden önerisi |

## Final değerlendirme

| Belge | Ne zaman okunur |
|---|---|
| [evaluation/protocol.md](evaluation/protocol.md) | Ölçümden önce dondurulan sürümler, veri, ölçüler ve komutlar |
| [evaluation/limits.md](evaluation/limits.md) | Sonuç tablolarının neyi göstermediği |
| [evaluation/llm-history.md](evaluation/llm-history.md) | Artık kullanılmayan dış LLM önerilerinin eski ölçümleri |

## Proje

| Belge | İçerik |
|---|---|
| [project/milestones.md](project/milestones.md) | Proje raporundaki tarihler ve teslimatlar |
| [research/observability-incident-management.md](research/observability-incident-management.md) | Başlangıç araştırması ve tasarım kararları |

## Geçmiş

[history/](history/) tarihli deney raporlarını, ham `.jsonl` çıktılarını ve eski planları
saklar. Bu belgeler yazıldıkları günün durumunu anlatır, güncel davranışı değil.
