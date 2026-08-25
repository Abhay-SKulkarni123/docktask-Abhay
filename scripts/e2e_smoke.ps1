# End-to-end backend smoke test against the live API.
# Usage: .\scripts\e2e_smoke.ps1   (server must be running on :8000)

$ErrorActionPreference = "Stop"
$base = "http://127.0.0.1:8000"

function Step($name) { Write-Host "`n=== $name ===" -ForegroundColor Cyan }

# 0. Health
Step "0. Health"
curl.exe -s "$base/health"
Write-Host ""

# 1. Create run
Step "1. Create run"
$run = (curl.exe -s -X POST "$base/runs") | ConvertFrom-Json
$runId = $run.id
Write-Host "run_id=$runId status=$($run.status) stage=$($run.current_stage)"

# 2. Upload document
Step "2. Upload document"
$docPath = Join-Path $env:TEMP "e2e_contract.txt"
$docContent = @"
Vendor Agreement Summary
The contract value is 50000 USD.
The delivery date is 2026-12-31.
Payment terms are net 30 days.
The contract must contain a termination clause.
"@
[System.IO.File]::WriteAllText($docPath, $docContent, [System.Text.UTF8Encoding]::new($false))

$doc = (curl.exe -s -X POST "$base/runs/$runId/documents" -F "file=@$docPath;type=text/plain") | ConvertFrom-Json
Write-Host "document_id=$($doc.id) filename=$($doc.filename)"

# 3. Process run
Step "3. Process run"
$processed = (curl.exe -s -X POST "$base/runs/$runId/process") | ConvertFrom-Json
Write-Host "status=$($processed.status) stage=$($processed.current_stage) review=$($processed.review_status)"
if ($processed.status -ne "paused") { throw "Expected paused/review, got $($processed.status)" }

# 4. Deliverable
Step "4. Grounded deliverable"
$deliv = (curl.exe -s "$base/runs/$runId/deliverable") | ConvertFrom-Json
Write-Host "deliverable_id=$($deliv.id) title=$($deliv.title)"
Write-Host "evidence_links=$(@($deliv.evidence_links).Count)"
Write-Host ($deliv.content.Substring(0, [Math]::Min(300, $deliv.content.Length)))

# 4b. Composite run detail (B10)
Step "4b. Run detail composite"
$detail = (curl.exe -s "$base/runs/$runId/detail") | ConvertFrom-Json
Write-Host "documents=$(@($detail.documents).Count) findings=$($detail.findings_count) open=$($detail.open_findings_count) conflicts=$($detail.conflicts_count)"
if ($null -eq $detail.deliverable) { throw "Expected deliverable in run detail" }

# 5. Conflicts
Step "5. Conflicts"
$conflicts = (curl.exe -s "$base/runs/$runId/conflicts") | ConvertFrom-Json
Write-Host "conflicts=$(@($conflicts).Count)"

# 6. Semantic search
Step "6. Semantic search"
$body = '{"query":"payment terms","limit":3}'
$hits = (curl.exe -s -X POST "$base/runs/$runId/search" -H "Content-Type: application/json" -d $body) | ConvertFrom-Json
Write-Host "hits=$(@($hits).Count)"
foreach ($h in $hits) { Write-Host "  $($h.filename) similarity=$($h.similarity)" }

# 7. Rule + evaluate + findings (evidence traceability)
Step "7. Rule evaluation + findings"
$ruleBody = '{"name":"termination_clause","requirement":"The contract must contain a termination clause","severity":"high"}'
$rule = (curl.exe -s -X POST "$base/runs/$runId/rules" -H "Content-Type: application/json" -d $ruleBody) | ConvertFrom-Json
Write-Host "rule_id=$($rule.id)"

$findings = (curl.exe -s -X POST "$base/runs/$runId/findings/generate") | ConvertFrom-Json
Write-Host "findings=$(@($findings).Count)"
foreach ($f in $findings) {
    Write-Host "  [$($f.type)] $($f.title) severity=$($f.severity) evidence_refs=$(@($f.evidence_json).Count)"
    foreach ($e in $f.evidence_json) {
        Write-Host "    evidence=$($e.evidence_id.Substring(0,8))... offsets=$($e.start_offset)-$($e.end_offset) excerpt=$($e.excerpt.Substring(0,[Math]::Min(60,$e.excerpt.Length)))"
    }
}

# 8. Approve gate
Step "8. Human gate: approve"
$approved = (curl.exe -s -X POST "$base/runs/$runId/approve") | ConvertFrom-Json
Write-Host "status=$($approved.status) stage=$($approved.current_stage) review=$($approved.review_status)"

Write-Host "`n=== E2E SMOKE TEST PASSED ===" -ForegroundColor Green