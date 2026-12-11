# History: external LLM suggestions (no longer used)

Until 2026-12-11 SentinelAI could ask an external LLM (Gemini, prompt v7) for a root-cause
suggestion. On 2026-12-11 the user decided that the product no longer sends incident context
outside the system, for security and for measurable, repeatable results. The built-in engine
is now the only suggestion, and the external path stays off (`INCIDENT_LLM_ENABLED=false`).

The figures below are kept for the record. They are **not** part of the result tables: they
were measured on incidents that also shaped the prompt, and many runs were voided by provider
overload.

| Date | Set | Result |
|---|---|---|
| 2026-12-10 | 11 past single-fault incidents, prompt v6 | raw context 3/11, grounded 4/11; 6 and 5 answers were provider errors (HTTP 503), counted wrong |
| 2026-12-10 | RCAEval RE2-SS, 30 cases, seed 7, prompt v7 | void: 22 and 23 answers were 503 after three tries (answered: raw 6/8, grounded 6/7); the no-LLM rule 27/30 |
| 2026-12-10 | Same 30 cases, longer pause | void: 29/30 answers were 503 "high demand"; the rule 27/30 |
| 2026-12-11 | 11 past single-fault incidents, prompt v7 | gemini-3.5-flash-lite raw 9/11, grounded 9/11, no errors; gemini-3.1-flash-lite raw 6/11 (3 errors), grounded 9/11 |

**What this showed.** When the provider answered, the LLM matched the simple rule (9/11 each on
the past incidents) but did not beat it. The provider was unreliable under load, each answer
cost money, and the incident context had to leave the system. The deterministic engine gives
the same answer every time, costs nothing and can be scored on every public case.
