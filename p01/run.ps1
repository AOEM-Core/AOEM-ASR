[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9]+$')][string]$Run,
    [string]$Studio=$env:ASR_STUDIO_ROOT,
    [string]$AOEM=$env:AOEM_ROOT,
    [string]$BlenderHome="$env:LOCALAPPDATA/Programs/Blender Foundation/Blender 5.3"
)
$ErrorActionPreference="Stop"
if (!$Studio) { $Studio=Join-Path $PSScriptRoot '../../Studio-3D' }
if (!$AOEM) {
    $hint=Join-Path $PSScriptRoot '../local/aoem-root.txt'
    $AOEM=if (Test-Path -LiteralPath $hint) { (Get-Content -LiteralPath $hint -Raw -Encoding utf8).Trim() } else { Join-Path $PSScriptRoot '../../AOEM' }
}
$AOEM=(Resolve-Path -LiteralPath $AOEM).Path
$Studio=(Resolve-Path -LiteralPath $Studio).Path
$blender="$BlenderHome/blender.exe"
$python="$BlenderHome/5.3/python/bin/python.exe"
$out="$Studio/Scratch/YA-001/v009/ASR/P01/$Run"
$review="$Studio/Review/YA-001/Private/v009/ASR/$Run"
if ((Test-Path -LiteralPath $out) -or (Test-Path -LiteralPath $review)) { throw 'Use a fresh run ID' }
function Invoke-AsrCheckedProcess {
    param([string]$Exe, [string[]]$Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Failed $Exe ($LASTEXITCODE)" }
}
$batch=@('-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P')
$paths=@('--studio',$Studio,'--run',$Run)
Invoke-AsrCheckedProcess $blender ($batch+@("$PSScriptRoot/cycles.py",'--')+$paths+@('--mode','reference','--samples','256'))
Invoke-AsrCheckedProcess $python (@('-B',"$PSScriptRoot/check.py")+$paths+@('--out',"$out/check.json"))
Invoke-AsrCheckedProcess $python (@('-B',"$PSScriptRoot/light_control.py")+$paths+@('--aoem',$AOEM,'--out',"$out/control.json"))
foreach($id in 'Perf01','Perf02','Perf03'){
    Invoke-AsrCheckedProcess $python (@('-B',"$PSScriptRoot/bench.py")+$paths+@('--aoem',$AOEM,'--out',"$out/$id"))
}
Invoke-AsrCheckedProcess $blender ($batch+@("$PSScriptRoot/display.py",'--')+$paths+@('--bench','Perf01'))
Invoke-AsrCheckedProcess $python @('-B',"$PSScriptRoot/review.py",$Studio,$Run)
Invoke-AsrCheckedProcess $python @('-B',"$PSScriptRoot/summarize.py",$out,"$out/summary.json")
Write-Output "$review/index.html"
