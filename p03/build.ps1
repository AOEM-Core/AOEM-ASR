param([Parameter(Mandatory=$true)][string]$Output)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $Output){throw "Use a new build directory"}
New-Item -Path $Output -ItemType Directory | Out-Null
Push-Location -LiteralPath $Output
try{
    foreach($stage in 'vert','frag'){
        $dir=if ($stage -eq "vert") {$PSScriptRoot} else {"$PSScriptRoot/../p02"}
        glslc.exe --target-env=vulkan1.3 -O "$dir/surface.$stage" -o "$stage.spv"
        if($LASTEXITCODE){throw 'shader compiler failed'}
        spirv-val.exe --target-env vulkan1.3 "$stage.spv"
        if($LASTEXITCODE){throw 'SPIR-V validation failed'}
    }
    cl.exe /O2 /std:c++17 /EHsc /LD /nologo /I "$env:VULKAN_SDK/Include" "$PSScriptRoot/../p02/draw.cpp" /link "/LIBPATH:$env:VULKAN_SDK/Lib" vulkan-1.lib /OUT:draw.dll
    if($LASTEXITCODE){throw 'C++ compiler failed'}
} finally {Pop-Location}
