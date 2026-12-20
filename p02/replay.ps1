param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z0-9]+$')][string]$Name,
    [string]$Studio=$env:ASR_STUDIO_ROOT,
    [string]$AOEM=$env:AOEM_ROOT,
    [string]$Blender="$env:LOCALAPPDATA/Programs/Blender Foundation/Blender 5.3",
    [switch]$Quality
)
$ErrorActionPreference="Stop"
if (!$Studio) { $Studio=Join-Path $PSScriptRoot '../../Studio-3D' }
if (!$AOEM) {
    $hint=Join-Path $PSScriptRoot '../local/aoem-root.txt'
    $AOEM=if (Test-Path -LiteralPath $hint) { (Get-Content -LiteralPath $hint -Raw -Encoding utf8).Trim() } else { Join-Path $PSScriptRoot '../../AOEM' }
}
$AOEM=(Resolve-Path -LiteralPath $AOEM).Path
$Studio=(Resolve-Path -LiteralPath $Studio).Path
$root="$Studio/Scratch/YA-001/v009/ASR/P02"
$run="$root/Run02"
$py="$Blender/5.3/python/bin/python.exe"
$out="$root/$Name"
$vk="$out/graphics"
if(Test-Path -LiteralPath $out){throw "Choose a fresh output name"}
foreach($item in @("$root/Anchor01/anchors.json","$root/Rig02/rig.json","$root/Surface01/asset.json","$run/complete.json",$py)){
    if (!(Test-Path -LiteralPath $item)) {throw "Missing $item"}
}
& "$PSScriptRoot/build.ps1" -Output $vk
$common=@('--studio',$Studio,'--aoem',$AOEM,'--run',$run,'--asset',"$root/Surface01",'--rig',"$root/Rig02",'--anchors',"$root/Anchor01",'--locked',"$root/Hold02",'--vk',$vk)
$env:OPENBLAS_NUM_THREADS="4"
foreach ($step in @('bench','reverse','evaluate')){
    if($step -eq 'evaluate' -and !$Quality){continue}
    & $py -B "$PSScriptRoot/$step.py" @common --out "$out/$step"
    if($LASTEXITCODE){throw "$step failed"}
}
