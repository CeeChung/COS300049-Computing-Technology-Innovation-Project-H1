# curl evidence for the video: real HTTP requests sent straight to the API, skipping the React form
# usage, server already running, from the backend folder:
#   powershell -ExecutionPolicy Bypass -File security/curl_demo.ps1
#   powershell -ExecutionPolicy Bypass -File security/curl_demo.ps1 -Part upload
#   powershell -ExecutionPolicy Bypass -File security/curl_demo.ps1 -Part dos
# run it once on the before-defences branch and once on main, same commands
# only ever point this at your own app on your own machine

param(
    [ValidateSet("all", "upload", "dos")] [string]$Part = "all",
    [string]$Url = "http://127.0.0.1:8000",  # not localhost, windows tries IPv6 first and adds 200 ms to every request
    [int]$Flood = 30
)

$ErrorActionPreference = "Stop"
$api = "$Url/api/v1"
$onWindows = $env:OS -eq "Windows_NT"
# in Windows PowerShell plain "curl" is a different command, so call the real curl.exe
$curl = if ($onWindows) { "curl.exe" } else { "curl" }
$nul = if ($onWindows) { "NUL" } else { "/dev/null" }
$work = Join-Path ([IO.Path]::GetTempPath()) "a3_curl_demo"
New-Item -ItemType Directory -Force $work | Out-Null

function Title($text) { Write-Host "`n=== $text ===" -ForegroundColor Cyan }
function Cmd($text) { Write-Host "> $text" -ForegroundColor DarkGray }

# small test files, written without a byte order mark so the text check sees plain UTF-8
function Write-TestFile($name, $content) {
    $path = Join-Path $work $name
    if ($content -is [byte[]]) { [IO.File]::WriteAllBytes($path, $content) }
    else { [IO.File]::WriteAllText($path, $content) }
    return $path
}

function Send-Upload($label, $path, $sentName) {
    Title $label
    Cmd "curl -i -F `"file=@$(Split-Path $path -Leaf);filename=$sentName`" $api/detect/file"
    & $curl -s -i -F "file=@$path;filename=$sentName" "$api/detect/file"
    Write-Host ""
}

if ($Part -in "all", "upload") {
    $essay = "This short essay is used to test the upload endpoint. It is plain text and harmless."
    $txt = Write-TestFile "note.txt" $essay
    $big = Write-TestFile "big.txt" ("a" * 3MB)
    # not a real program, just bytes that start with the windows executable signature
    $exe = Write-TestFile "fake.bin" ([byte[]](@(0x4D, 0x5A, 0x90, 0x00) + (@(0) * 200)))

    # the three attacks the spec asks for
    Send-Upload "1. oversized file (3 MB, limit is 2 MB)" $big "big.txt"
    Send-Upload "2. crafted filename that climbs out of the folder" $txt "../escaped_upload.txt"
    Send-Upload "3. executable bytes pretending to be a PDF" $exe "essay.pdf"

    # obvious variations of each
    Send-Upload "variation: windows style traversal" $txt "..\escaped_upload_win.txt"
    Send-Upload "variation: url-encoded traversal" $txt "..%2fescaped_upload.txt"
    Send-Upload "variation: double extension" $exe "report.pdf.exe"
    Send-Upload "control: a normal text file is still accepted" $txt "note.txt"

    $escaped = Get-ChildItem -Path "." -Filter "escaped_upload*.txt" -ErrorAction SilentlyContinue
    Title "did anything land outside the upload folder?"
    if ($escaped) {
        Write-Host "YES: $($escaped.Name -join ', ') was written next to the app" -ForegroundColor Red
        $escaped | Remove-Item  # marker files only, removed straight away
    } else {
        Write-Host "no, nothing escaped" -ForegroundColor Green
    }

    # a 422 still means the file reached the disk if the server saved it first, so look
    Title "did the server store any of the files we sent?"
    if (Test-Path "uploads") {
        $saved = Get-ChildItem -Path "uploads" -Force -File
        Write-Host "YES, saved under the names we chose: $($saved.Name -join ', ')" -ForegroundColor Red
    } else {
        Write-Host "no, uploads are checked in memory and never written to disk" -ForegroundColor Green
    }
}

if ($Part -in "all", "dos") {
    $heavy = Join-Path "security/dos/files" "scanned_5_pages.pdf"
    if (-not (Test-Path $heavy)) { throw "run: python security/dos/make_attack_files.py" }
    $heavy = (Resolve-Path $heavy).Path

    Title "1. one expensive request (5-page scan, OCR) while health is checked every half second"
    Cmd "curl -F file=@scanned_5_pages.pdf $api/detect/file   (in the background)"
    $job = Start-Job -ScriptBlock {
        param($c, $f, $u, $n)
        & $c -s -o $n -w "heavy upload finished: HTTP %{http_code} after %{time_total} s" -F "file=@$f" $u
    } -ArgumentList $curl, $heavy, "$api/detect/file", $nul
    Start-Sleep -Milliseconds 800  # give the upload a head start
    for ($i = 1; $i -le 8; $i++) {
        $line = & $curl -s -o $nul -w "HTTP %{http_code} in %{time_total} s" "$api/health"
        Write-Host "health check $i : $line"
        Start-Sleep -Milliseconds 500
    }
    Write-Host (Receive-Job $job -Wait -AutoRemoveJob) -ForegroundColor Yellow

    Title "2. oversized inputs that cost far more than they look"
    foreach ($name in "pdf_60_pages.pdf", "scanned_30_pages.pdf", "image_16MP.png") {
        $f = (Resolve-Path (Join-Path "security/dos/files" $name)).Path
        $line = & $curl -s -o $nul -w "HTTP %{http_code} in %{time_total} s" -F "file=@$f" "$api/detect/file"
        Write-Host "$name : $line"
    }

    Title "3. flood: $Flood checks sent at the same moment"
    $body = Write-TestFile "body.json" '{"text": "This is a normal paragraph used to check the detector while many requests arrive at once. It has enough words to be scored properly by the model."}'
    $curlArgs = @("-s", "-Z", "--parallel-max", "$Flood", "-H", "Content-Type: application/json",
                  "-d", "@$body", "-w", "%{http_code} retry-after=%header{retry-after}`n")
    for ($i = 1; $i -le $Flood; $i++) { $curlArgs += @("-o", $nul, "$api/detect") }
    Cmd "curl -Z --parallel-max $Flood -d @body.json $api/detect  (x $Flood)"
    $start = Get-Date
    $codes = & $curl @curlArgs
    $secs = ((Get-Date) - $start).TotalSeconds
    $codes | Group-Object | Sort-Object Name | ForEach-Object { Write-Host ("{0,3} x {1}" -f $_.Count, $_.Name) }
    Write-Host ("all answered in {0:N1} s" -f $secs)
    $alive = & $curl -s -o $nul -w "%{http_code}" "$api/health"
    Write-Host "health straight after the flood: HTTP $alive"
}
