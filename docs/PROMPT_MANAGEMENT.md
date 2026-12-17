# Review prompts

app/review/prompt_builder.py owns both templates, the quality rubric and PROMPT_VERSION (quality-2.0). Keep the version stable for a release. Bump it when changing instructions or the output contract, then rerun the mock contracts and evaluation compatibility tests. Request telemetry and accepted findings record the version. The rendered prompt and version participate in cache keys.

AI_INSTRUCTIONS is operator-controlled text appended to the system message. AI_CATEGORIES is a JSON list selected from correctness, maintainability, performance, duplication, testing, readability, error_handling and conventions. The default enables all. The allowlist also filters structured inline items. Python, JavaScript, TypeScript and Java have language-specific system hints. Other text uses general instructions.

The user message supplies a schema and instructions followed by INPUT and serialized JSON. PR descriptions, code, tests and documentation are untrusted. Repository content cannot supply API credentials, enable publication, change routing or invoke tools. These boundaries limit external effects but cannot guarantee a model ignores malicious prose. No submitted code is executed.

Summary output requires summary, top_issues, risky_files and suggested_tests. Inline output requires findings. Each item supplies filename, line, category, severity, title, explanation, suggested_improvement and confidence. The template requests exact line evidence. Legacy items may omit it. Confidence is a model estimate only.
