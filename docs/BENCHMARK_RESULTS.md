# Local benchmark evidence

Windows, Python 3.11.18, quality 1.0.0, seed 42, source digest prefix 3798ea85aa5f. All reference labels are provisional. No authorized live calls, measured model quality, provider latency, billed usage or developer feedback. [Methodology](EVALUATION_METHODOLOGY.md) and [observed failures](FAILURE_ANALYSIS.md).

| Run | Scope | Observations |
|---|---|---|
| [Integrity](../evaluation/reports/v1-offline/report.json) | 20 | All passed. No predictions. |
| [A, Ruff 0.6.9](../evaluation/reports/v1-baseline/report.json) | 8 Python cases of 20 | F401, F601, F841. Finding TP 3, FP 0, FN 4. Precision 3/3, recall 3/7, F1 0.60. Case TP 3, TN 2, FP 0, FN 3. FPR 0/2 with Wilson 95% interval 0–65.8%. Coverage 40%. Twelve non-Python skips. Mean 420.07 ms and P95 730.00 ms including subprocess startup. |
| [Full mock](../evaluation/reports/v1-mock/report.json) | 20 changes | 42 adapter calls, no failures. Mean 20.22 ms, P95 26.97 ms, mean mock adapter 0.32 ms. Pipeline assertions only. |
| [Mock ablation](../evaluation/reports/v1-ablation/report.json) | 4 × 20 changes | Each configuration completed 42 mock calls. Mean ms B 15.86, C 17.11, D 18.27, E 18.60. The heuristic ignores support. B and C emitted three Q01 items, D rejected line 999, E also removed the duplicate. No model-quality inference. |
| [SQLite queue](../evaluation/reports/v1-queue/report.json) | 4 cold and 4 warm | Mean wait 16.20 / 27.38 ms, worker 18.57 / 16.32 ms, end to end 69.63 / 72.79 ms. Eight cold mock calls, eight warm hits and zero warm calls. No demonstrated speedup. |

Every report directory also contains cases.csv and report.md. Use the [dashboard capture](images/benchmark.png) and [category breakdown](images/breakdown.png) to inspect the actual baseline. Costs and reported tokens are unavailable for these runs. Never rank the mock against Ruff. The May archive and three June simulations are excluded.

## Reproduction

From a clean PowerShell terminal at the root. Use a new prefix for independent measurements. The archived summaries in evaluation/reports remain separate from new checkpoints.

~~~powershell
$p = '.\.venv-review\Scripts\python.exe'
$id = Get-Date -Format 'yyyyMMdd-HHmmss'
foreach ($m in 'offline','baseline','mock','ablation') {
    & $p -m evaluation.benchmark --mode $m --split all --run-id "$id-$m"
}
& $p -m evaluation.benchmark --mode queue --dataset smoke --cache paired --run-id "$id-queue"
& $p -m evaluation.benchmark --mode mock --split all --run-id "$id-mock" --resume
~~~

## Live gate

No provider credentials or local endpoint were detected. The proposed smoke test uses OpenAI gpt-4.1-mini, development Q01–Q04, one summary and one inline call each. The eight-request ceiling uses 32,768 tokens per request including a 1,500 output allowance. Total conservative ceiling 262,144 tokens, including at most 12,000 output tokens. Actual consumption unknown. Current authorized spend is USD 0. No verified pricing was configured. Only synthetic changed code, selected supporting text, neutral PR metadata and prompts would leave the machine. Labels, private repositories and feedback remain excluded.

~~~powershell
$smoke = @('--mode','live','--dataset','smoke','--provider','openai','--model','gpt-4.1-mini','--run-id','approved-smoke')
& $p -m evaluation.benchmark @smoke --dry-run
~~~

Supply a local OPENAI_API_KEY and a matching AI_ROUTES entry with verified USD rates, currency, source and effective date using [provider configuration](LLM_PROVIDER_GUIDE.md). Never paste secrets into chat. Review the new dry run with the operator. Obtain explicit approval for endpoint, exact model, data, eight calls, estimated token and cost ceiling, and a maximum USD budget. Use the following only after approval with APPROVED_USD set to that numeric limit.

~~~powershell
& $p -m evaluation.benchmark @smoke --max-cost $env:APPROVED_USD --dry-run
& $p -m evaluation.benchmark @smoke --max-cost $env:APPROVED_USD --authorize-inference
~~~

Verify provider/model and two request events per change, status, usage, timings, valid response parsing, evidence for any findings, error codes and all exports. Record missing usage or missing findings explicitly. Pricing is an estimate based on supplied rates. Enforce a separate account spending limit. No provider guarantees follow from the estimate.

For local validation require separate approval and an installed model on loopback. For comparisons configure every approved route first. Example plans below only inspect settings and use example model IDs. Repeat dry runs for the actual approved identifiers and budgets before any use.

~~~powershell
& $p -m evaluation.benchmark --mode local --provider ollama --model llama3.2:3b --dataset smoke --run-id local-plan --dry-run
& $p -m evaluation.benchmark --mode compare --provider openai --model gpt-4.1-mini --compare ollama:llama3.2:3b --dataset smoke --run-id pair-plan --dry-run
& $p -m evaluation.benchmark --mode ablation --provider openai --model gpt-4.1-mini --dataset smoke --run-id study-plan --dry-run
~~~

A paired comparison plans 16 requests and the four-way architecture study plans 32 for the four smoke cases. Separate approval is required for each experiment. Check for model aliases or changed versions before comparing. No experiment grants permission to publish reviews.

### Matched subset check

Run python -m evaluation.paired evaluation/reports/v1-baseline/report.json evaluation/reports/v1-ablation/report.json E. The local comparison checks mechanics on eight common Python changes, records twelve skips and explicitly labels the review side as mock. No ranking follows. For an authorized comparison replace the candidate with a genuine report on the same version, source and ordered selection.
