# Management commands

Django finds commands only as flat modules in this folder, so they are grouped here
instead of in sub-folders. Run any of them with `python manage.py <name> --help`.

## Setup and local repair

| Command | Purpose |
|---|---|
| `rename_demo_app` | Move a database created under the old `demo` app label to `sentinel`; a no-op otherwise (run at API start) |
| `assign_demo_workspace` | Assign rows without a workspace, operator members and seen services to the demo workspace (run at API start) |
| `ensure_local_additive_schema` | Ensure allowlisted nullable columns exist after legacy local migrations (run at API start) |
| `set_account_plan` | Set the plan of all projects owned by one account (by email) |
| `set_workspace_plan` | Set the plan of one workspace (by slug) |

## Fault experiments

| Command | Purpose |
|---|---|
| `run_full_fault_holdout` | Run each of the eight local fault types on real demo traffic; never activates a model |
| `verify_fault_experiments` | Run eight distinct local-only fault experiments |
| `finalize_fault_evaluations` | Aggregate completed windows, score detectors and evaluate recent fault ground truth |

## Model and detector reports

| Command | Purpose |
|---|---|
| `show_model_scores` | Same-window precision, recall and F1 for the active model and optional candidates |
| `compare_fault_detectors` | Compare stored decisions and optional candidate scores on the same fault windows |
| `model_data_growth` | Normal-data growth and the candidate training gate (read-only) |
| `incident_noise_report` | How many incidents the correlation rule versions open and resolve over stored decisions |

## External benchmarks

| Command | Purpose |
|---|---|
| `benchmark_rcaeval` | Evaluate Isolation Forest on RCAEval repetitions (read-only) |
| `benchmark_petshop` | Evaluate Isolation Forest on the public PetShop dataset (read-only) |
| `benchmark_rcaeval_llm` | Score the root service on a sample of RCAEval cases: a no-LLM rule and the LLM |
| `show_external_scores` | Summarise the stored RCAEval and PetShop benchmark results |

## Root-cause analysis accuracy

| Command | Purpose |
|---|---|
| `show_analysis_accuracy` | Match fault experiments to incidents and report root-cause accuracy |
| `compare_analysis_context` | Compare LLM results with the raw and the grounded incident context |

`_report_text.py` is a shared helper for report wording, not a command.
