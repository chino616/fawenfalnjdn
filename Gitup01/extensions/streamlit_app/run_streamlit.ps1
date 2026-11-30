param(
    [string]$Python = "python",
    [ValidateRange(1, 65535)][int]$Port = 8610
)

$ErrorActionPreference = "Stop"
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS = "false"
& $Python -m streamlit run (Join-Path $PSScriptRoot "Home.py") --server.address 127.0.0.1 --server.port $Port
exit $LASTEXITCODE
