# Part A operator guide

Work in Windows PowerShell at the project root. The runner reads frozen files only. The legacy evaluate.py command has different semantics and should not be substituted. Use a dedicated local CLI process. Preserve the non-production dashboard access boundary. Keep artifacts private.

## Offline verification

```powershell
$p = ".\.venv-review\Scripts\python.exe"
& $p --version
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$env:CODESAVER_NUMBERED_DIFF = "1"
$env:PUBLISH_REVIEWS = "false"
$common = @("--split","all","--seed","42","--prompt-version","quality-2.3")
$audit = & $p -m evaluation.benchmark.audit | ConvertFrom-Json
if ($LASTEXITCODE) { throw "Integrity check failed" }
$audit.quality, $audit.historical | Format-List version,checksum,total,positive,clean,near,excluded,distributions
& $p -m evaluation.benchmark --mode offline @common --run-id "check-$stamp"
& $p -m evaluation.benchmark --mode mock @common --dataset historical --profile improved --run-id "archive-$stamp"
& $p -m evaluation.benchmark --mode mock @common --profile paired --concurrency 2 --run-id "fixture-$stamp"
& $p -m evaluation.benchmark.historical
```

The last command needs the three owner previews and quiescent local SQLite database. It uses immutable read-only access. Omit it on a clean machine. The audit emits a versioned JSON manifest to stdout. The full quality benchmark includes previously exercised splits. Use --dataset smoke for Q01 to Q04, repeated --case Q01 --case Q02 for exact selection, or --limit 4 after seeded ordering. Keep a common split and seed across profiles. --version accepts 1.0.0 or historical-1 as appropriate.

## Inspect both plans without inference

Use the existing account-confirmed AI_ROUTES setting. If the account owner cannot confirm prototype access, stop before execution. Do not put a key on the command line. The following checks the locally configured credential flag and routing declaration. No network availability or credit check is possible here.

```powershell
$model = "nvidia/nemotron-3.5-lightning-30b-a3b"
$live = $common + @("--mode","live","--provider","nim","--model",$model,"--max-cost","0","--timeout","45","--concurrency","1")
$one = $live + @("--profile","improved","--run-id","improved-$stamp","--max-requests","42","--max-tokens","1376256")
$pair = $live + @("--profile","paired","--run-id","paired-$stamp","--max-requests","84","--max-tokens","2752512")
function Show-ReviewBenchmarkPlan([string[]]$Options) {
    $plan = & $p -m evaluation.benchmark @Options --dry-run | ConvertFrom-Json
    if ($LASTEXITCODE) { throw "Planning failed" }
    $plan | Format-List run_id,dataset,version,checksum,case_ids,case_count,prompt_version,generation,request_ceiling,token_ceiling,cost_ceiling_usd,transmission,credential_configured,planned_fingerprint
    $plan.configurations | Format-List id,provider,model,context,enable_thinking,representation,retrieval,validation,dedup,cache,pricing_basis,price
    if (!$plan.credential_configured.nim -or $null -eq $plan.cost_ceiling_usd -or $plan.cost_ceiling_usd -ne 0) { throw "Check credential and price declaration" }
    foreach ($route in $plan.configurations) {
        if ($route.pricing_basis -ne "nvidia_build_free" -or $route.enable_thinking -ne $false -or $route.cache -ne "off") { throw "Check frozen route" }
    }
}
Show-ReviewBenchmarkPlan $one
Show-ReviewBenchmarkPlan $pair
```

The benchmark enforces the exact https://integrate.api.nvidia.com/v1 endpoint, exact NIM model, zero USD input and output, tier nvidia_build_free and source "NVIDIA Build prototype - account holder confirmed" for free-tier execution. This is a declaration by the account holder. It gives no independent assurance about billing or quota. Planning here assumed a 32,768-token context. A larger configured context fails the above caps. Review any changed plan before authorizing it. Transmission consists of synthetic changes, selected context and prompts. No reliable runtime estimate exists.

## Owner only after separate approval

Run only the command covered by approval. The paired command repeats improved inference alongside the raw baseline for fair pairing. It needs separate approval for its entire ceiling. The two authorizations together would allow up to 126 requests.

Improved only

```powershell
& $p -m evaluation.benchmark @one --authorize-inference
```

Optional paired comparison only

```powershell
& $p -m evaluation.benchmark @pair --authorize-inference
```

## Recovery and inspection

Ctrl+C cancels scheduling. Workers can finish the current batch. After interruption retain the original stamp, arguments, code, environment and authorization. In a new shell set $stamp to the original suffix and recreate the argument arrays above. Check no process remains before archiving any stale active.lock. Preserve .started markers. A marker without a valid checkpoint can indicate a completed provider call. Stop and reconcile it with the provider. Never remove the marker to force replay. A compatible resume reads even failed checkpoints and will not retry them. Runs created by older code require the original code to resume. Fingerprints detect changes, they do not authenticate artifacts.

Only within continuing authorization, choose the matching command

```powershell
& $p -m evaluation.benchmark @one --authorize-inference --resume
# For the separately authorized paired run instead
# & $p -m evaluation.benchmark @pair --authorize-inference --resume
```

Inspect the offline pair first. For a completed live run change fixture to improved or paired in the path.

```powershell
$dir = "evaluation/artifacts/fixture-$stamp"
Get-ChildItem -LiteralPath $dir
$result = Get-Content -Raw -Encoding UTF8 "$dir/report.json" | ConvertFrom-Json
$result.metrics | ConvertTo-Json -Depth 16
$result.comparisons | ConvertTo-Json -Depth 12
$result.failures | ConvertTo-Json -Depth 12
Get-Content -Encoding UTF8 "$dir/report.md"
& $p -m streamlit run dashboard/dashboard_app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

Visit http://127.0.0.1:8501/?view=benchmark in local development mode. Production and API-backed workspaces keep the operations login. Select the run, switch both configurations, compare sample sizes, labels, completion, confusion matrix, timing units, intervals, failure codes and the Q01 partial case against JSON. Inspect narrow and wide layouts, empty states, exports and readability. Confirm unavailable costs remain unavailable. Stop with Ctrl+C. Do not expose the local artifact browser externally.

## Output reference

plan.json contains the complete fingerprinted plan. Per-case JSON checkpoints contain predictions stripped of free text and match indices. report.json combines these rows, metrics, comparisons and failures. cases.csv includes status, usage, timing and reasons for filtering locally. report.md summarizes the run and comparisons. The final JSON is published last. A plan alone indicates an incomplete run. Never mix sessions to estimate uninterrupted throughput. Only load trusted local artifacts.

For custom experiments use --profile custom with --numbered or --no-numbered, --[no-]retrieval, --[no-]validation and --[no-]dedup. Named profiles preset those switches. Numbering requires quality-2.3. Default concurrency is one, allowed range one to four separate worker processes. Each process isolates the existing scoped review overrides and temporary database. --max-requests and --max-tokens reject an excessive plan before execution. No budget is shared across different run IDs.
