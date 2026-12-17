# Technical interview prompts

**How does a review get processed?** FastAPI authenticates GitHub input. Local tasks or a leased SQL worker use ReviewService to fetch changes, construct prompts, validate findings and record telemetry. Only authorized publication writes comments.

**Why a provider interface?** Chat and native adapters normalize requests, responses and optional usage. LLMReviewer chooses an eligible route. Benchmark comparisons pin one route per configuration without fallback.

**How is context selected?** The service reads policy at the base revision and content at the head. Lexical import, test and documentation candidates are ranked against changed lines. This can miss indirect dependencies.

**How do prompts fit?** Versioned templates separate instructions and untrusted JSON. A conservative byte bound reserves output, drops descriptions and support first and rejects excessive inputs. Provider-reported usage is separate.

**What makes a finding supported?** Structured parsing checks fields, categories and confidence. File and RIGHT-line checks bind it to an addition. A supplied quote must agree. Location and quote validity cannot prove semantic correctness.

**Why SQL and Redis?** SQLite keeps development lightweight. PostgreSQL enables concurrent claims with row locks and SKIP LOCKED. Redis shares expiring responses and rate windows. SQL owns job durability.

**How do migrations preserve IDs?** Copy a frozen SQLite backup into an empty target, check values and relationships and advance PostgreSQL sequences. Recover from the untouched original before reopening writes.

**How do concurrency and idempotency interact?** A signed body hash coalesces identical deliveries. Claims use transactions. Expired leases permit bounded recovery and attempt numbers fence stale completion. A crash after an external effect can still repeat work.

**How is access controlled?** Signed webhook, repository allowlist, scoped expiring bearer digests and feedback permission. Production disables local shared-token access.

**Why separate precision, recall and FPR?** Precision asks how many emitted findings matched. Recall asks how many references were found. Case FPR counts flagged clean changes divided by successful clean changes. Failed responses reduce coverage.

**How do you prevent leakage?** Only frozen diff and supporting inputs reach prompts. Hashes, grouping and split checks protect partitions. Public examples and provisional labels constrain interpretation.

**How do you estimate cost?** Apply input and output rates to reported counts, exclude hits and flag missing usage. The planning ceiling is a conservative gate. It is not a measured bill.

**What is the next validation step?** Obtain independent annotations and explicit approval for a priced smoke run. Separately recruit consenting developers only after permission. The current local evidence cannot answer deployment or adoption questions.
