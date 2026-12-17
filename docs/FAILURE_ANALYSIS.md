# Observed failures

| Case and evidence | Expected and observed | Likely cause, improvement and uncertainty |
|---|---|---|
| [May archive](EVALUATION_AUDIT.md), all 84 | Both stages should construct prompts. Each failed before inference. | Keyword mismatch. Retain signature regression checks. Provider behavior remains unknown. |
| [Ruff cases](../evaluation/reports/v1-baseline/cases.csv) Q01, Q05 | Catch the empty sample and invoice quantity. No Q01 diagnostic. Only unused subtotal reported on Q05. | Selected lint rules lack business intent. Add contract checks or contextual review. Input assumptions still need independent sign-off. |
| Same run Q15, Q18 | Detect missing cap coverage and repeated list search. Both returned empty. | These rules do not measure test completeness or algorithmic work. Evaluate test context and data size separately. Workload sizes remain unknown. |
| [Fixture ablation](../evaluation/reports/v1-ablation/cases.csv) Q01 | One supported finding. B and C include an out-of-range claim and a duplicate. D removes the former. E removes both. | Controlled invalid fixture responses exercise filtering. Retain evidence and duplicate checks. No estimate of real model error rates. |
| [Queue fixture](../evaluation/reports/v1-queue/cases.csv) Q01–Q04 | Warm calls should bypass the provider. They did, but end-to-end mean rose by 3.16 ms. | Local queue and setup variability can dominate the fast mock. Repeat paired trials on controlled hardware before making a performance claim. Four pairs cannot isolate the cause. |

The invalid JSON in test_no_leakage and timeout in test_worker_recovery are injected failures. Real provider outages, semantic false positives, cost overruns, context omissions and live tail latency remain unmeasured risks. Twelve Ruff language skips stay visible and contribute no TN.
