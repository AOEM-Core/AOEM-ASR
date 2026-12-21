# Independent replay. Exclude driver counters from the timed path.
param([string]$Python,[string]$Asset)
$ErrorActionPreference='Stop'
if($Asset -notmatch '^[a-zA-Z0-9]+$'){throw 'tag'}
$job=Start-Process -FilePath $Python -ArgumentList "-B `"$env:ASR_STUDIO_ROOT/Scratch/YA-001/v009/ASR/P03/Compiler/$Asset/run.py`" `"$env:ASR_STUDIO_ROOT/Scratch/YA-001/v009/ASR/P03/Compiler/$Asset`" --memory" -WindowStyle Hidden -PassThru
$values=@()
while(!$job.HasExited){
    $sample=(Get-Counter '\GPU Process Memory(*)\Dedicated Usage' -ErrorAction SilentlyContinue).CounterSamples |
        Where-Object { $_.Status -in 0,1 -and $_.InstanceName -like "pid_$($job.Id)_*" } | Measure-Object CookedValue -Sum
    if($sample.Count){$values+=$sample.Sum}
}
if($job.ExitCode -or !$values.Count){throw 'missing replay or GPU counters'}
$values
$values | Measure-Object -Maximum
