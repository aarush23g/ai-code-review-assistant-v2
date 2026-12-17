# Historical evaluation audit

Both original evaluation/dataset files are inherited Python snippets with no documented per-case provenance, licensing trail or independent annotation record. The 84 IDs, 84 code strings and 84 whitespace-stripped strings are distinct. No empty required fields found. All annotated lines fall within their snippets. Descriptions and IDs can disclose targets. The legacy evaluator builds a synthetic patch and uses any finding for detection. These labels cannot establish general code-quality accuracy.

| Group | Rows | SHA-256 |
|---|---:|---|
| vulnerable_snippets.json | 59 | c26dd17043faa4c9801ee23bdd2e63d4174db9dde4b02fe4a4f2f88059240b72 |
| safe_snippets.json | 25 | fb17bbbd877b36f4da6e843d846c41838f9f377ddef78545165a4d421e574d22 |

The 25 negatives have group labels only. The other records include severity, description, lines and 13 historical types. Counts are sql_injection 7, command_injection 6, broken_access_control 6, ssrf 6, path_traversal 5, xss 5, insecure_deserialization 5, hardcoded_secrets 5, auth_bypass 4, unsafe_regex 4, weak_crypto 3, information_disclosure 2 and misconfiguration 1. No original snippet was executed or submitted.

The May run contains 84 summary and 84 inline argument-binding errors, zero recorded tokens and zero predictions. The archived 59 FN and 25 TN are invalid. Recalculation excludes every case. See [diagnostics](EVALUATION_BASELINE_DIAGNOSTICS.md). test_historical_failures and test_evaluation exercise error exclusion and the corrected pr_context and review_chunk calls. All three June JSON runs identify base_url as simulated, matching simulate_benchmark.py. Their randomized timings and quality values cannot support model comparisons. The separate quality corpus excludes the archives.
