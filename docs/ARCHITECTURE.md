# Architecture

## Original system

```mermaid
flowchart LR
  GH[GitHub App] --> API[app.main and webhook route]
  API --> BG[FastAPI BackgroundTasks]
  BG --> S[ReviewService]
  S --> G[GitHubAPIClient and JWT auth]
  G --> GH
  S --> D[Filter, chunk and choose strategy]
  D --> P[Prompt builders]
  P --> L[LLMReviewer]
  L --> V[Pydantic schemas and post-processing]
  V --> S
  S --> DB[(SQLite review_runs)]
  DB --> UI[Streamlit]
  E[evaluation.evaluate] --> P
  E --> L
  E --> R[Run JSON]
  R --> M[evaluation.metrics]
  M --> UI
```

The ASGI lifespan logs startup and shutdown. Cached settings read environment and optional .env. GET / and /health are independent of integrations. POST /webhooks/github verifies raw bytes with HMAC SHA-256, validates the event and Pydantic payload and acknowledges eligible actions. The same process runs the task after responding. An acknowledgement does not guarantee review completion.

```mermaid
sequenceDiagram
  participant H as GitHub
  participant A as FastAPI
  participant S as ReviewService
  participant L as Chat completions
  H->>A: Signed pull_request
  alt Bad signature or invalid event/payload
    A-->>H: 401 or 400
  else Ignored action
    A-->>H: 202 ignored
  else Eligible installation
    A-->>H: 202 accepted
    A->>S: Background task
    S->>H: Installation token, PR, file pages and YAML
    alt Empty scope
      S->>S: Record skipped run
    else Reviewable
      S->>L: Summary request
      L-->>S: JSON and usage
      S->>H: Intended summary upsert
      Note over S,H: Original client lacks comment lookup and creation
      S->>L: Intended inline calls per chunk
      S->>H: Intended inline comments
      S->>S: Store counts and elapsed time
    end
  end
```

The service injects its client, model and metrics store. Review modules handle selection, prompt construction, line mapping and filtering. GitHub comments format Markdown. The dashboard and offline evaluator are separate entry points. Metrics calculation reads saved runs independently of SQLite. The simulator produces synthetic results. The unmounted API metrics module is separate from dashboard queries.

## Phase 2 runtime

See [AI architecture](AI_ARCHITECTURE.md) for the current model registry, context retrieval, validation, SQLite feedback and usage accounting. Both model stages finish before publication. The Phase 1 section below records the prior behavior. Semantic retrieval, durable workers and benchmark redesign remain outside this implementation.

## Phase 1 runtime

~~~mermaid
flowchart TD
  A[Signed PR delivery] --> B{Action, installation and allowlist}
  B -->|Rejected or ignored| C[No task]
  B -->|Accepted| D[Fetch PR and paginated changed files]
  D --> E[Read base policy, validate diff, read selected head files]
  E --> F[Chunk with RIGHT coordinates and local context]
  F -->|Empty| G[Skipped run]
  F -->|Selected| H[Summary and inline model calls]
  H --> I[Schema, line, confidence, severity and duplicate checks]
  I --> J{Publishing enabled and repository listed}
  J -->|No| K[Preview and optional JSON]
  J -->|Yes| L[Summary upsert and new inline comments]
  G --> M[(SQLite)]
  K --> M
  L --> M
~~~

The diagram groups processing by responsibility. The summary is rendered or upserted before inline calls. Invalid signatures return 401. Invalid events, payloads or missing installation IDs return 400. Unsupported actions receive 202 ignored. Repository policy denies with 403.

The GitHub client exchanges app JWTs for installation access. The service reads policy from the base SHA and changed source from the head SHA. Hunk counts and reported changes guard against incomplete patches. Line mapping survives chunk splits. Text heuristics in context.py collect imports, declarations, nearby lines and style hints for the first eight changed anchors per chunk. Other text retains generic diff review. No source is executed.

The existing chat adapter validates JSON. ReviewFinding extends the inline contract with deterministic identifiers, a single-line range, category, exact added text, suggested change and model. Summary markers identify app-authored issue comments. Inline markers use repository, PR, head SHA, path, line and normalized title. The service compares prior markers before posting. Concurrent deliveries can still race. Preview files are optional and metrics count only actual posts.


## Phase 3 runtime

~~~mermaid
flowchart LR
    Hook[Signed webhook] --> API[FastAPI]
    API --> Jobs[(SQL jobs)]
    Jobs --> Worker[Leased worker]
    Worker --> Pipeline[Existing review pipeline]
    API -->|local background task| Pipeline
    Pipeline --> Cache[Redis or local TTL cache]
    Pipeline --> Store[(Review runs and feedback)]
    UI[Streamlit] -->|User bearer token| API
    API --> Store
~~~

The production worker shares process_background_review with the local task. Each attempt has a timeout and a longer lease. A conditional finish checks the attempt number. The worker drains an active attempt on termination. Review run history records individual pipeline executions. A queue failure before the pipeline records metrics is visible in job history only. See [operations](DEPLOYMENT.md) for retention, readiness, permissions and migration.


## Frozen evaluation

~~~mermaid
flowchart LR
    Inputs[Versioned synthetic diffs] --> Adapter[In-memory repository]
    Adapter --> Runner[Dedicated CLI]
    Runner -->|optional| Q[(Temporary SQL queue)]
    Q --> W[Worker]
    W --> S[ReviewService]
    Runner --> S
    S --> P[Prompt and budget]
    P --> M[Mock or approved provider]
    M --> V[Inline experiment filters]
    Inputs --> R[Ruff Python baseline]
    R --> Scoring
    V --> Scoring
    Labels[Separate annotations] --> Scoring
    Scoring --> Reports[JSON CSV Markdown]
    Reports --> UI[Local Streamlit explorer]
~~~

Only scoring receives labels. No provider credentials are needed for offline, baseline, mock or queue demonstrations. [Methodology](EVALUATION_METHODOLOGY.md) documents the ablation boundaries and recovery protocol.
