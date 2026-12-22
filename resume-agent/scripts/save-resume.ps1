param([Parameter(Mandatory)][string]$Resume)
$ErrorActionPreference='Stop'
$file=Get-Item -LiteralPath $Resume
$folder=Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Customized Resumes'
[void][IO.Directory]::CreateDirectory($folder)
$hash=(Get-FileHash -LiteralPath $file.FullName).Hash
$dest=Join-Path $folder $file.Name
$i=2
while(Test-Path -LiteralPath $dest){
 if((Get-FileHash -LiteralPath $dest).Hash -eq $hash){return $dest}
 $dest=Join-Path $folder ("{0} ({1}){2}" -f $file.BaseName,$i,$file.Extension)
 $i++
}
[IO.File]::Copy($file.FullName,$dest,$false)
if((Get-FileHash -LiteralPath $dest).Hash -ne $hash){throw 'Resume copy verification failed'}
$dest
