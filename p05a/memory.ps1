# Independent replay. Exclude driver counters from the timed path.
param([string]$Python,[string]$Asset,[string]$Build)
$ErrorActionPreference='Stop'
if($Asset -notmatch '^[a-zA-Z0-9]+$' -or $Build -notmatch '^[a-zA-Z0-9]+$'){throw 'tag'}
$job=Start-Process -FilePath $Python -ArgumentList "-B p05a/bench.py memory $Asset $Build" -WindowStyle Hidden -PassThru
$values=@()
while(!$job.HasExited){
    $sample=(Get-Counter '\GPU Process Memory(*)\Dedicated Usage' -ErrorAction SilentlyContinue).CounterSamples |
        Where-Object { $_.Status -in 0,1 -and $_.InstanceName -like "pid_$($job.Id)_*" } | Measure-Object CookedValue -Sum
    if($sample.Count){$values+=$sample.Sum}
}
if($job.ExitCode -or !$values.Count){throw 'missing replay or GPU counters'}
$values
$values | Measure-Object -Maximum
