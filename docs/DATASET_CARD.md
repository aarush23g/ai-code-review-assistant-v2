# Quality corpus 1.0.0

[Inputs](../evaluation/quality_v1/inputs.json), [manifest](../evaluation/quality_v1/manifest.json) and [reference annotations](../evaluation/quality_v1/annotations.json) join by case_id. New-file unified patches use one-based RIGHT coordinates. The input projection contains only diff and optional in-memory repository files. Model inputs use neutral titles and fixed repository coordinates. The historical Python groups remain separate. See [audit](EVALUATION_AUDIT.md).

Codex authored all 20 synthetic examples and reference labels before measurement. Eight Python, four JavaScript, four TypeScript and four Java cases include 13 positive changes with 14 reference findings and seven clean changes. Ten development cases include the fixed four-case smoke subset Q01–Q04. Validation and held-out each contain five. Sampling is small and purposive. Small snippets dominate. The largest change spans a 13-line import loop. No project-scale or private data.

| Area | Examples |
|---|---|
| Boundary, zero, null and conversion | Q01, Q02, Q04, Q13, Q19 |
| Return value and unused local | Q05, two findings |
| Redundant configuration, unused import | Q07, Q10 |
| Repeated work and quadratic lookup | Q08, Q18 |
| Exception handling, missing cap test, duplicated normalization | Q11, Q15, Q16 |
| Clean expectations | Q03, Q06, Q09, Q12, Q14, Q17, Q20 |

Q15 and Q20 change two files. Q13 imports supporting code. Clean means no issue under the selected contract. Correctness, scope and semantic acceptability need independent review.

test_executable_contracts verifies AST equivalence between four frozen examples and locally authored test functions. It executes only literal functions in tests. Q01 raises on an empty list and Q05 returns 8 for three units at 8. Q06 preserves first-occurrence order. Q17 handles the final partial page and rejects size zero. These are narrow programmatic checks. The annotation status remains provisional across all cases. No independent human adjudication has occurred.
