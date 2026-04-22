param(
    [string]$TempDir = "D:\temp"
)

$ErrorActionPreference = "Stop"

New-Item -ItemType Directory -Force -Path $TempDir | Out-Null

$env:TEMP = $TempDir
$env:TMP = $TempDir

python -m pip install -e third_party/markitdown/packages/markitdown --no-deps
python -m pip install --no-cache-dir `
    markdownify pdfplumber mammoth openpyxl xlrd pydub speechrecognition youtube-transcript-api

Write-Host "MarkItDown dependencies installed."
