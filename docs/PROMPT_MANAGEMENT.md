# Review prompts

app/review/prompt_builder.py owns both templates, the quality rubric and PROMPT_VERSION (quality-2.2). Keep the version stable for a release. Bump it when changing instructions or the output contract, then rerun the mock contracts and evaluation compatibility tests. Request telemetry and accepted findings record the version. The rendered prompt and version participate in cache keys.

AI_INSTRUCTIONS is operator-controlled text appended to the system message. AI_CATEGORIES is a JSON list selected from correctness, maintainability, performance, duplication, testing, readability, error_handling and conventions. The default enables all. The allowlist also filters structured inline items. Python, JavaScript, TypeScript and Java have language-specific system hints. Other text uses general instructions.

The user message supplies a schema and instructions followed by INPUT and serialized JSON. PR descriptions, code, tests and documentation are untrusted. Repository content cannot supply API credentials, enable publication, change routing or invoke tools. These boundaries limit external effects but cannot guarantee a model ignores malicious prose. No submitted code is executed.

Summary output requires summary, top_issues, risky_files and suggested_tests. Inline output requires findings. Each item supplies filename, line, category, severity, title, explanation, suggested_improvement and confidence. The template requests exact line evidence. Legacy items may omit it. Confidence is a model estimate only.

Version quality-2.1 adds impact direction, boundary and expected-result checks, currency discipline and RIGHT-line quoting instructions. AI_PROMPT_VERSION=quality-2.0 selects the preserved runtime instructions. Benchmarks select independently with --prompt-version. Both paths accept quality-2.0, quality-2.1 and quality-2.2 and default to quality-2.2 when unspecified. Start a new run ID after changing version. See [live review diagnostics](LIVE_REVIEW_DIAGNOSTICS.md) for advisory currency flags and evidence diagnostics.

Quality-2.2 retains the consistency rules and replaces the descriptive output placeholders with a Pydantic-derived JSON Schema in the rendered request before token budgeting. The schema is prompt guidance. The provider still receives JSON object mode. Local validation remains authoritative. See [structured output diagnostics](STRUCTURED_OUTPUT_DIAGNOSTICS.md) for failure categories and the next controlled check.

Select AI_PROMPT_VERSION=quality-2.3 or --prompt-version quality-2.3 for the compact inline contract. The default remains quality-2.2 for compatibility. Version 2.3 retains the 2.2 summary schema, replaces nested inline definitions with a typed example and requires every canonical field. See [contract and troubleshooting](INLINE_CONTRACT_DIAGNOSTICS.md).
