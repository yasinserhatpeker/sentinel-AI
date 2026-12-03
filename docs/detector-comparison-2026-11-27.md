# Same-window detector comparison — 27 November 2026

Command: `python manage.py compare_fault_detectors --start 2026-11-26T00:00:00Z --end 2026-11-27T12:30:00Z`. This is a read-only comparison on completed local fault experiments. It uses persisted decisions from the current active model, Static Threshold and Median/MAD. A named, trained candidate can be added with `--service SERVICE --candidate-version VERSION` after a later eligible candidate exists. The candidate is scored **in memory** on the same complete feature rows; no candidate decisions are persisted, and no artifact is fitted or activated. A missing or invalid candidate artifact fails the command rather than producing an invented score.

All metrics below use the **same service and five-minute windows** within each service. Normal labels contaminated by another service's fault or the following 60 minutes are excluded. A window must have five source minutes and a stored decision from every compared method. Experiments that began before active-model activation or optional candidate creation are excluded. The JSON report lists omitted windows and missing decisions. Detection delay is measured in five-minute window starts, so `0 seconds` means detection in the first labelled fault window, not instant response.

| Service | Experiments | Common windows (fault/normal) | Method | TP | FN | FP | F1 | Median detection delay |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| orders-api | 1 | 4 (2/2) | Active Isolation Forest | 2 | 0 | 0 | 100% | 0 s |
| orders-api | 1 | 4 (2/2) | Static Threshold | 0 | 2 | 0 | 0% | Not detected |
| orders-api | 1 | 4 (2/2) | Median/MAD | 2 | 0 | 0 | 100% | 0 s |
| payments-api | 2 | 6 (4/2) | Active Isolation Forest | 3 | 1 | 0 | 85.7% | 0 s |
| payments-api | 2 | 6 (4/2) | Static Threshold | 3 | 1 | 0 | 85.7% | 0 s |
| payments-api | 2 | 6 (4/2) | Median/MAD | 2 | 2 | 0 | 66.7% | 0 s |
| inventory-api | 2 | 4 (4/0) | Active Isolation Forest | 4 | 0 | 0 | 100% | 0 s |
| inventory-api | 2 | 4 (4/0) | Static Threshold | 4 | 0 | 0 | 100% | 0 s |
| inventory-api | 2 | 4 (4/0) | Median/MAD | 2 | 2 | 0 | 66.7% | 0 s |
| notifications-api | 1 | 2 (2/0) | Active Isolation Forest | 2 | 0 | 0 | 100% | 0 s |
| notifications-api | 1 | 2 (2/0) | Static Threshold | 2 | 0 | 0 | 100% | 0 s |
| notifications-api | 1 | 2 (2/0) | Median/MAD | 0 | 2 | 0 | 0% | Not detected |
| reporting-worker | 1 | 2 (2/0) | Active Isolation Forest | 2 | 0 | 0 | 100% | 0 s |
| reporting-worker | 1 | 2 (2/0) | Static Threshold | 0 | 2 | 0 | 0% | Not detected |
| reporting-worker | 1 | 2 (2/0) | Median/MAD | 0 | 2 | 0 | 0% | Not detected |

The comparison includes seven experiments and 18 common service-windows, only **four normal windows**. Three services have no normal controls in this cohort. Therefore zero observed false alarms does not establish a reliable false-alarm rate, and the 100% F1 figures are narrow synthetic-fault observations rather than a general accuracy claim. One orders label lacked all five source minutes and was dropped. There is currently **no qualifying new trained candidate** from the corrected later-day data gate, so no new-candidate outcome is reported.

Next steps remain conditional: finish clean later-day collection, pass the preregistered fit/calibration/validation gate, train an inactive candidate, then run fresh faults that start after that candidate was created. The existing planned scenarios include orders error burst (0.15), notifications 300 ms latency and inventory 250 ms database slowdown. Additional fault intensities should be registered before testing and kept separate from any future threshold tuning. Incident context already includes bounded metrics, technical log/span metadata and deployment references for LLM analysis; improve the visible evidence mapping separately from detector scoring.
