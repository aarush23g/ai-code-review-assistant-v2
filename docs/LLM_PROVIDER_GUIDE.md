# Provider configuration

The existing OpenAI-compatible path uses OPENAI_API_KEY, OPENAI_MODEL and optional OPENAI_BASE_URL. With no AI_ROUTES it is the sole route. All providers are optional for startup. A missing configuration produces no_available_route when inference is requested. Availability checks are local configuration checks. They do not establish server health or model access.

| Route provider | Configuration | Transport |
|---|---|---|
| openai | Existing settings above | OpenAI SDK chat completions |
| nim | NIM_API_KEY, optional NIM_BASE_URL | OpenAI-compatible chat completions |
| anthropic | ANTHROPIC_API_KEY | HTTPX Messages request |
| ollama | OLLAMA_URL set to the full trusted local chat endpoint | HTTPX non-streaming JSON request |

Each adapter implements available and complete from app/ai/providers.py. The registry accepts injected implementations for offline tests. The native adapters require no additional SDK. Missing usage remains unknown. Verify that a selected endpoint supports the configured model, JSON output, generation limits and temperature. All adapters have fixture evidence only.

## Model selection

```mermaid
flowchart TD
  A[Configured routes or legacy OpenAI] --> B{Manual model selected?}
  B -->|Yes| C[Only matching model names]
  B -->|No| D[Match language and minimum request bytes]
  C --> E[Require configured provider and latency eligibility]
  D --> E
  E --> F[Fit context and check estimated price ceiling]
  F -->|No eligible route| G[Controlled failure]
  F -->|Eligible| H[Least removals then configuration order]
  H --> I{Attempt failed?}
  I -->|Automatic with fallback enabled| J[One more eligible route]
  I -->|Otherwise| K[Return validated output or error]
```

Each AI_ROUTES entry explicitly authorizes its provider to receive content. Even without fallback any eligible configured route may win initial selection. Never list an endpoint without repository authorization. Fallback defaults off, uses at most one additional eligible route and is disabled for manual model selection. A model name should uniquely identify a route when using AI_MANUAL_MODEL. Use OPENAI_MODEL for legacy manual selection. Model names in repository YAML do not select routes.

Example configuration skeleton for an approved local provider follows. Replace placeholders privately. The numeric limits are illustrative operator limits.

```dotenv
OLLAMA_URL=<approved-local-chat-url>
AI_ROUTES=[{"provider":"ollama","model":"<model-id>","context":16384,"min_bytes":0,"expected_ms":3000}]
AI_MANUAL_MODEL=<model-id>
AI_FALLBACK=false
AI_TIMEOUT_SECONDS=45
AI_OUTPUT_TOKENS=1500
```

Optional languages is a list of language names. A rule matches any language in the selected chunks. AI_LATENCY_MS filters by operator-supplied expected_ms and excludes unknown latency. The separate timeout bounds each call. Both differ from actual measured wall time. Manual selection bypasses language and size rules but still enforces limits. Review request telemetry includes the route reason, fallback, model and provider. The evaluator's --model is applied to a copy of settings. Its --base-url applies to the OpenAI adapter only.

For offline verification run `python -m pytest -q tests/test_ai.py tests/test_ai_integration.py` in the project environment. Never use a real webhook as a free test. Dry run suppresses comment writes but can still incur inference charges.

## NIM chat templates

Only set `enable_thinking` on a `nim` route whose model and endpoint support that template option. Use a JSON boolean. Omit it or use null to keep provider defaults. The option applies to both summary and inline requests. An HTTP 400 surfaces as `provider_bad_request` without echoing the server body. The adapter never retries by dropping an explicit setting. See [configuration and the owner's manual evidence](NVIDIA_NIM_COMPATIBILITY.md).
