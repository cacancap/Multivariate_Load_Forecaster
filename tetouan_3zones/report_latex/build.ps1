param(
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot

try {
    if ($Clean) {
        $exts = @("*.aux", "*.log", "*.out", "*.toc", "*.lof", "*.lot", "*.fls", "*.fdb_latexmk", "*.synctex.gz")
        foreach ($pattern in $exts) {
            Get-ChildItem -Path $PSScriptRoot -Filter $pattern -File -ErrorAction SilentlyContinue | Remove-Item -Force
        }
        Write-Host "Cleaned LaTeX auxiliary files."
    }

    foreach ($pass in 1, 2) {
        Write-Host "=== XeLaTeX pass $pass/2 ==="
        & xelatex -interaction=nonstopmode -halt-on-error main.tex
        if ($LASTEXITCODE -ne 0) {
            throw "XeLaTeX failed on pass $pass with exit code $LASTEXITCODE"
        }
    }

    $pdf = Get-Item (Join-Path $PSScriptRoot "main.pdf")
    Write-Host ("Build succeeded: {0} ({1:N0} bytes)" -f $pdf.FullName, $pdf.Length)

    $pdfinfo = Get-Command pdfinfo -ErrorAction SilentlyContinue
    if ($pdfinfo) {
        & pdfinfo $pdf.FullName | Select-String "Pages:"
    }
}
finally {
    Pop-Location
}
