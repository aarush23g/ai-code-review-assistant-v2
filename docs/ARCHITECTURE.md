# Architecture

For the current design, start with the [ten implementation maps](#current-implementation-maps). Earlier diagrams below document the project history.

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

## Phase 4 evaluation path

```mermaid
flowchart LR
  D[Frozen corpus and schema checks] --> P[Seeded plan and authorization]
  P --> R[Frozen repository and retrieval]
  R --> C[Production chunker and versioned prompt]
  C --> L[Isolated provider and request meter]
  L --> V[Structured validation]
  V --> E[Profile evidence and duplicate filters]
  E --> M[Case and inline scoring]
  D -->|References only| M
  M --> J[Sanitized atomic checkpoint]
  J --> A[Aggregate and paired analysis]
  A --> B[JSON CSV Markdown and local dashboard]
```

The CLI owns a fresh run directory. Process isolation keeps scoped overrides away from the API. Workers receive frozen case data and use temporary stores. See [methodology](EVALUATION_METHODOLOGY.md).

## Part B production flow

~~~mermaid
flowchart TD
    GH[GitHub] --> Proxy[HTTPS POST only]
    Proxy --> API[FastAPI size and signature checks]
    API --> Auth[Event installation repository and SHA checks]
    Auth --> SQL[(PostgreSQL jobs and events)]
    SQL --> Worker[Leased worker and grant recheck]
    Worker --> Fetch[Installation token and SHA-bound context]
    Fetch --> AI[Existing generation and evidence checks]
    AI --> Guard{Complete and authorized?}
    Guard -->|yes| Reserve[Check head and reserve publication in SQL]
    Reserve --> Post[Recheck head before GitHub writes]
    Guard -->|no| Metrics[Review telemetry]
    Post --> Metrics
    Metrics --> SQL
    API --> Redis[(Private Redis limits and optional cache)]
    Worker --> Redis
    Dashboard[Private Streamlit] --> Scoped[Scoped API]
    Scoped --> SQL
~~~

The queue persists before acknowledgment. A signed body digest identifies redelivery. Repository, PR and reviewed SHA identify publication. A reservation precedes external writes, while final metrics are written afterward. Remote writes and local transactions cannot commit atomically. Preserve reservations on failure and compare the external state before manual reconciliation. Local development retains its background task path. See [Part B](PART_B_REPORT.md).

## Current implementation maps

These diagrams follow the registered routes in app/main.py, review_service.py, the storage migrations and the Compose service definitions. The original diagrams above describe earlier milestones. The [evolution guide](PROJECT_EVOLUTION.md) explains the differences.

### 1. System boundaries

~~~mermaid
flowchart LR
 GitHub --> API[FastAPI]
 API --> Queue[(SQL jobs)]
 Queue --> Worker
 API --> Local[BackgroundTasks]
 Worker --> Service[ReviewService]
 Local --> Service
 Service --> Provider[Configured model]
 Service --> History[(Review history)]
 UI[Streamlit] --> API
 API --> History
~~~

### 2. Signed webhook

~~~mermaid
flowchart TD
 POST --> Enabled{Ingress enabled}
 Enabled -->|No| Unavailable[503]
 Enabled -->|Yes| Size[Bound raw body]
 Size --> HMAC{Valid signature}
 HMAC -->|No| Reject[401]
 HMAC -->|Yes| Event[Validate PR and action]
 Event --> Ignore[Ignore draft or closed]
 Event --> Scope[Installation and repository checks]
 Scope --> Head[Require SHA for production App]
 Head --> Dispatch[Commit job or schedule local task]
 Dispatch --> Ack[Accepted]
~~~

### 3. Review context

~~~mermaid
flowchart LR
 AppJWT --> Token[Installation token]
 Token --> PR[Fetch PR head]
 PR --> Files[Paginate changed files]
 Files --> Filter[Apply trusted rules and limits]
 Filter --> Patch[Parse unified hunks]
 Patch --> Chunks[Bound chunks]
 PR --> Blob[Fetch file at SHA]
 Blob --> Rank[Rank related context]
 Rank --> Budget
 Chunks --> Budget[Prompt budget]
~~~

### 4. Structured generation

~~~mermaid
flowchart LR
 Context --> Prompt[Versioned prompt]
 Prompt --> Route[Select eligible model]
 Route --> Cache{Cache hit}
 Cache -->|No| Call[Provider adapter]
 Call --> Parse[Decode and check schema]
 Cache -->|Yes| Review[Review processing]
 Parse --> Review
 Parse --> Error[Record failure category]
 Error --> Summary[Summary failed]
 Error --> Partial[Inline incomplete]
~~~

### 5. Inline evidence

~~~mermaid
flowchart TD
 Candidate --> Line[Check file and RIGHT coordinate]
 Line --> Match{Evidence on changed line}
 Match -->|No| Reject[Count rejection]
 Match -->|Yes| Policy[Severity and confidence]
 Policy --> Dedupe[Deduplicate and cap]
 Dedupe --> Complete{Complete and publishable}
 Complete -->|No| Preview[Suppress writes]
 Complete -->|Yes| Fence[Reserve review and recheck head]
 Fence --> Comment[Commit-bound inline comment]
~~~

### 6. Worker lease

~~~mermaid
flowchart TD
 Queued --> Claim[Atomic claim and attempt number]
 Claim --> Check[Recheck authorization]
 Check --> Fetch
 Fetch --> Generate
 Fetch -->|Transient and eligible| Delay[Backoff]
 Delay --> Queued
 Generate --> Publish[Conditional publication]
 Publish --> Persist
 Persist --> Finish[Owner and lease checked]
 Claim --> Expired{Expired during risky stage}
 Expired -->|Yes| Uncertain[Manual reconciliation]
 Expired -->|No| Retry[Reclaim or exhaust attempts]
~~~

### 7. Persisted records

~~~mermaid
flowchart LR
 Jobs[jobs] --> Events[job_events]
 Worker --> Heartbeat[worker_health]
 Review[review_runs] --> AI[ai_runs]
 AI --> Findings[finding_metadata]
 Findings --> Feedback[finding_feedback]
 AI -->|Review identity| Guard[publications]
~~~

Arrows show application relationships. They do not imply enforced foreign keys. Reservations can exist without completed metrics.

### 8. Dashboard access

~~~mermaid
flowchart TD
 UI --> Mode{Production or API or grants or database URL}
 Mode -->|Yes| Token[Scoped bearer and repository]
 Token --> Grant{Active grant and repository allowed}
 Grant -->|No| Deny[Clear review display]
 Grant -->|Yes| Page[API totals and bounded history]
 Mode -->|No| Choice[Local workspace]
 Choice --> SQLite[Read-only local history]
 Choice --> Reports[Local evaluation reports]
~~~

### 9. Evaluation

~~~mermaid
flowchart LR
 Inputs[Frozen inputs] --> Plan[Fingerprint and limits]
 Plan --> Gate[Mode and authorization checks]
 Gate --> Marker[Started marker]
 Marker --> Prediction
 Prediction --> Save[Checkpoint and digest]
 Save --> Score[Score eligible predictions]
 Labels[Reference labels] --> Score
 Score --> Export[JSON CSV Markdown]
 Save --> Inspect[Offline compatible pair inspection]
 Marker -->|Missing result| Unknown[Uncertain usage]
~~~

### 10. Deployment

~~~mermaid
flowchart LR
 Edge[Optional host HTTPS proxy] --> API[Loopback API]
 Admin[Private operator] --> Dashboard[Loopback Streamlit]
 Dashboard --> API
 API --> SQL[(Private PostgreSQL)]
 Worker --> SQL
 SQL --> Volume[Named volume]
 API --> Redis[(Private Redis)]
 Worker --> Redis
 Worker --> Outbound[Approved integrations]
~~~

The proxy is optional and outside the five-service stack. Review [deployment safeguards](DEPLOYMENT.md) before enabling ingress. A fresh heartbeat measures fleet availability and cannot prove the health of each process.
