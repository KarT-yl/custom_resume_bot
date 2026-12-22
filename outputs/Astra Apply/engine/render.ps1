param([Parameter(Mandatory)][string]$Folder)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$word = New-Object -ComObject Word.Application
try {
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    foreach ($name in @('resume','letter')) {
        $inputPath = Join-Path $Folder "$name.docx"
        if (!(Test-Path -LiteralPath $inputPath)) { continue }
        $doc = $word.Documents.Open($inputPath, $false, $true, $false)
        try {
            $doc.Repaginate()
            $doc.ExportAsFixedFormat((Join-Path $Folder "$name.pdf"),17)
        } finally {
            $doc.Close(0)
            [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc)
        }
    }
} finally {
    $word.Quit()
    [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($word)
}
