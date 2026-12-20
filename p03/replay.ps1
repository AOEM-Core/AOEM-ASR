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
$prev="$Studio/Scratch/YA-001/v009/ASR/P02"
$root="$Studio/Scratch/YA-001/v009/ASR/P03"
$review="$Studio/Review/YA-001/Private/v009/ASR"
$py="$Blender/5.3/python/bin/python.exe"
$bl="$Blender/blender.exe"
$vk="$root/${Name}Graphics"
$oral="$root/Oral06"
$fit="$root/Fit02"
foreach($file in @("$prev/Anchor01/anchors.json","$prev/Rig02/rig.json","$prev/Surface01/asset.json","$oral/export.json","$fit/fit.json",$py)){
    if (!(Test-Path -LiteralPath $file)) {throw "Missing $file"}
}
foreach($target in @($vk,"$root/${Name}Bench","$root/${Name}Sweep","$root/${Name}Trial","$root/${Name}Test","$review/$Name","$review/Light03/${Name}Trial","$review/Unseen03/${Name}Test")){
    if(Test-Path -LiteralPath $target){throw "Choose a new name. Already exists $target"}
}
& "$PSScriptRoot/build.ps1" -Output $vk
$common=@($Studio,$AOEM,$oral,$fit,$vk)
$env:OPENBLAS_NUM_THREADS="4"
& $py -B "$PSScriptRoot/bench.py" @common "$root/${Name}Bench"
if($LASTEXITCODE){throw 'Benchmark failed'}
& $py -B "$PSScriptRoot/continuity.py" @common "$root/${Name}Sweep"
if($LASTEXITCODE){throw 'Continuity test failed'}
if($Quality){
    foreach($ref in 'Light03','Unseen03'){
        $test=if($ref -eq 'Light03'){"${Name}Trial"}else{"${Name}Test"}
        & $py -B "$PSScriptRoot/validate.py" @common "$root/$test" "$root/$ref"
        if($LASTEXITCODE){throw "Validation failed for $ref"}
        & $bl -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$PSScriptRoot/display.py" -- --studio "$Studio" --run $ref --bench $test
        if($LASTEXITCODE){throw "Display conversion failed for $ref"}
    }
    & $py -B "$PSScriptRoot/review.py" "$root" "$review" "$Name" "${Name}Trial" "${Name}Test"
    if($LASTEXITCODE){throw 'Comparison failed'}
}
