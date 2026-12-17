# Local demonstration in 2–3 minutes

Prepare the environment and cache imports first. Use a clean development shell, no live keys or personal data. Open the dashboard in another terminal with the README command. All review outputs in this demonstration are mock fixtures.

**0:00–0:25** Start the API. In another PowerShell window check health.

~~~powershell
$p = '.\.venv-review\Scripts\python.exe'
Invoke-RestMethod http://127.0.0.1:8000/health
~~~

**0:25–1:05** Show Q01 in evaluation/quality_v1/inputs.json. Run the frozen queue example. Read the first cold Q01 item and compare its quote with line two.

~~~powershell
$id = 'demo-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
& $p -m evaluation.benchmark --mode queue --dataset smoke --cache paired --run-id $id
$r = Get-Content "evaluation/artifacts/$id/report.json" -Raw | ConvertFrom-Json
$r.rows | Where-Object case_id -eq Q01 | Select-Object configuration,job_id,attempt,worker_ms,rejections
($r.rows | Where-Object case_id -eq Q01 | Select-Object -First 1).predictions
~~~

**1:05–1:45** Choose Benchmarks, v1-baseline, then Breakdown. Explain why 12 changes were skipped and why two clean cases give an uncertain FPR. Select v1-queue and compare warm hits with cold calls in report.json. The queue uses a local SQL worker. No external review is posted.

**1:45–2:20** Run the authenticated access test. Point out the forbidden read-only POST, granted write, attribution and subsequent GET. This demonstrates mechanics on temporary data only.

~~~powershell
& $p -m pytest -q tests/test_access.py tests/test_workflow.py::test_worker_recovery
~~~

**2:20–2:45** Show [results](BENCHMARK_RESULTS.md), the missing live measurements and pending voluntary developer sessions. Stop the API and Streamlit with Ctrl+C. [Captured dashboard](images/benchmark.png).
