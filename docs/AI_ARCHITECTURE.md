# Phase 2 AI architecture

## Request lifecycle

```mermaid
sequenceDiagram
  participant W as Signed webhook task
  participant S as ReviewService
  participant L as LLMReviewer
  participant P as Selected provider
  participant D as SQLite
  W->>S: Get PR, base policy and head files
  S->>S: Rank context and map changed lines
  loop Summary then selected inline chunks
    S->>L: Versioned prompts, scope and event list
    L->>L: Route and fit input, check cache
    opt Cache miss or bypass
      L->>P: Bounded text request
      P-->>L: Response and optional usage
    end
    L->>L: Validate and record attempt
    L-->>S: Typed output or AIError
  end
  S->>S: Check evidence and consolidate
  S-->>W: Return results
  W->>W: Preview, or authorized GitHub writes
  W->>D: Run counts, telemetry and finding references
```

The original reviewer methods and evaluation entry points remain available. The webhook generates both outputs before any publication. A controlled AI failure skips publication and records a failed run. A 202 response still means accepted. Non-AI failures such as GitHub transport errors can end the in-process task before metrics are stored.

## Structured response validation

```mermaid
flowchart TD
  A[Normalized provider response] --> B{Complete and valid JSON?}
  B -->|No| E[Controlled failure]
  B -->|Yes| C{Summary or inline?}
  C -->|Summary| D[Validate issue fields and in-scope paths]
  D -->|Invalid| E
  C -->|Inline| F[Check category, severity, confidence and suggestion]
  F --> G[Check file, chunk and actual added line]
  G --> H[Compare supplied evidence and attach source text]
  H --> I[Filter thresholds and consolidate similar titles]
  F -->|Invalid item| J[Record rejection reason]
  G -->|Outside scope| J
  H -->|Mismatch| J
  I --> K[Rank and limit comments]
```

Validation in app/ai/validation.py preserves valid siblings of rejected entries. A wholly malformed item list fails the request. Unsupported items can yield an empty list with explicit reasons in the request record. ReviewService verifies exact RIGHT-side coordinates against the original patch. For legacy responses without quoted evidence it derives the source line. A supplied quote must match after stripping whitespace. It compares titles at the same path and line using normalized equality or same-category SequenceMatcher similarity. AI_SIMILARITY defaults to 0.85. Suggestions must contain at least two words and avoid a small set of empty phrases. These are filters for model estimates. They cannot establish semantic correctness, calibrated probabilities or accuracy. Summary issues receive file-level checks only.

## Feedback lifecycle

```mermaid
flowchart LR
  A[Accepted inline finding] --> B[Store IDs, model and prompt version]
  C[Developer GET or POST] --> D{Configured token matches?}
  D -->|No| E[503 disabled or 403 forbidden]
  D -->|Yes| F{Known review and finding pair?}
  B --> F
  F -->|No| G[404]
  F -->|Yes| H[Append feedback or read history]
  H --> I[(SQLite)]
```

Set FEEDBACK_TOKEN privately to enable the local API. Use the review_id and finding_id in a dry-run JSON comment. Send the token in X-Feedback-Token on both GET and POST to `/reviews/{review_id}/findings/{finding_id}/feedback`. POST returns 201 and an ID. GET returns ordered rows. Accepted categories are helpful, incorrect, irrelevant, duplicate, accepted and dismissed. An optional explanation is limited to 1000 characters. Invalid input returns 422. Feedback is never used for automatic training.

```json
{"category":"helpful","explanation":"The empty-input example reproduced the issue."}
```

Each row snapshots the current finding metadata with UTC time. Repeating an identical finding ID on the same head refreshes metadata for subsequent feedback. A shared local token provides no per-user identity or tenant isolation. Keep the service local. Avoid source and secrets in explanations. The existing metrics database holds the new tables. No external queue or database is required.

See [provider selection](LLM_PROVIDER_GUIDE.md), [prompts](PROMPT_MANAGEMENT.md), [retrieval](CONTEXT_RETRIEVAL.md), [accounting](AI_COST_TRACKING.md) and [evaluation diagnostics](EVALUATION_BASELINE_DIAGNOSTICS.md).

## Optional reasoning controls

Settings validates each Route before selection. Budget fitting can reduce prompt context and retains the selected route. The reviewer copies its strict optional boolean into Request. Only the NIM chat adapter translates an explicit value to the SDK template parameter. Repository text cannot supply options. Temperature, reserved output, timeout and fallback remain independent.

The request hash omits null fields to preserve the previous default key. Explicit true and false produce separate local and Redis entries. Events record the setting and finish reason. The reviewer prices reported usage before validating completion, then caches only accepted structured responses without usage. Reasoning token counts are optional details within completion tokens. No reasoning text field is collected. See [NIM compatibility](NVIDIA_NIM_COMPATIBILITY.md).

Benchmark profiles select raw or numbered-v1 at the production ReviewService boundary. The benchmark records this effective choice and isolates each process. Summary issues contribute to binary detection. Only anchored inline predictions can claim reference matches. See [evaluation architecture](ARCHITECTURE.md).
