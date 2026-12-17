# Deterministic retrieval

```mermaid
flowchart LR
  A[Changed file pages] --> B[Base ignore policy and hunk checks]
  B --> C[Read selected files at head SHA]
  C --> D[Derive imports and likely test and doc paths]
  D --> E[Bounded reads in same repository]
  E --> F[Split at declarations, headings or 32 lines]
  F --> G[Rank by changed lines and identifier overlap]
  G --> H[Deduplicate and keep top K]
  H --> I[Fit rendered input and output reserve]
```

The Phase 1 chunker preserves target line numbers across diff chunks of roughly 3000 characters. Very long individual lines stay intact. The existing MAX_REVIEW_FILES, MAX_REVIEW_CHUNKS, MAX_PATCH_CHARS and MAX_FILE_BYTES remain in force. The service adds near-line imports, class and function declarations, nearby code and conventions. It derives candidate paths from simple Python or Java imports and relative JS or TS imports, conventional test names, docs and README. Only paths within the same owner, repository and head revision are requested. Traversal paths and ignored or binary content are excluded. Missing optional files are tolerated.

AI_RELATED_FILES defaults to four additional reads per PR. AI_TOP_K defaults to four snippets per selected chunk. Zero disables extra retrieval. Lexical blocks are capped at 1200 characters. Changed-line overlap scores 100, shared terms score three each up to 60, imports add five and tests add two. Ties use path then line. Whitespace-normalized duplicates and redundant same-file import blocks are excluded. This heuristic can miss aliases, nested scopes, monorepo layouts and references outside the candidate cap. There are no embeddings or persisted indexes.

The budget manager allows one token per UTF-8 byte plus 128 for framing and reserves AI_OUTPUT_TOKENS. This is a conservative heuristic, not a provider tokenizer guarantee. Set each route's context to a verified model limit. If needed it removes the PR description, lower-ranked support, local context, then trailing summary chunks. The last changed chunk is preserved. If it cannot fit, context_limit prevents a call. Telemetry records removals, split files, skipped chunk counts and inline requests. Inline selection still respects the separate comment and chunk limits.
