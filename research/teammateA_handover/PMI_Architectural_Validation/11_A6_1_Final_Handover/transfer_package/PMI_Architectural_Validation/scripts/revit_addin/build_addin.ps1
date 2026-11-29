# Compile PmiBuild.cs into PmiBuild.dll (targets the .NET 10 runtime used by
# Revit 2027) with the Roslyn compiler shipped by Rhino 8, then install the
# .addin manifest so the command appears under Add-Ins > External Tools.
param([switch]$InstallLoader)
$ErrorActionPreference = 'Stop'
$here    = Split-Path -Parent $MyInvocation.MyCommand.Path
$roslyn  = 'C:\Program Files\Rhino 8\System'
$revit   = 'C:\Program Files\Autodesk\Revit 2027'
$netcore = Get-ChildItem 'C:\Program Files\dotnet\shared\Microsoft.NETCore.App' -Directory |
           Where-Object { $_.Name -like '10.*' } | Sort-Object Name | Select-Object -Last 1
$outDir  = Join-Path $here 'bin'
New-Item -ItemType Directory -Force $outDir | Out-Null

[AppDomain]::CurrentDomain.add_AssemblyResolve({
    param($s, $e)
    $n = (New-Object System.Reflection.AssemblyName($e.Name)).Name
    $p = Join-Path $roslyn ($n + '.dll')
    if (Test-Path $p) { return [System.Reflection.Assembly]::LoadFrom($p) }
    return $null
})
Add-Type -Path (Join-Path $roslyn 'Microsoft.CodeAnalysis.dll')
Add-Type -Path (Join-Path $roslyn 'Microsoft.CodeAnalysis.CSharp.dll')

function Compile($name, $file) {
    $src  = [System.IO.File]::ReadAllText((Join-Path $here $file))
    $trees = New-Object 'System.Collections.Generic.List[Microsoft.CodeAnalysis.SyntaxTree]'
    $trees.Add([Microsoft.CodeAnalysis.CSharp.CSharpSyntaxTree]::ParseText($src))
    $comp = [Microsoft.CodeAnalysis.CSharp.CSharpCompilation]::Create($name, $trees, $refs, $opts)
    $dll = Join-Path $outDir ($name + '.dll')
    $fs = [System.IO.File]::Create($dll)
    try { $res = $comp.Emit($fs) } finally { $fs.Dispose() }
    $res.Diagnostics | Where-Object { $_.Severity -eq 'Error' } | ForEach-Object { $_.ToString() }
    if (-not $res.Success) { Remove-Item $dll; throw "Compilation failed: $file" }
    "Built $dll"
}
$refs = New-Object 'System.Collections.Generic.List[Microsoft.CodeAnalysis.MetadataReference]'
foreach ($f in Get-ChildItem $netcore.FullName -Filter '*.dll') {
    try { [void][System.Reflection.AssemblyName]::GetAssemblyName($f.FullName)
          $refs.Add([Microsoft.CodeAnalysis.MetadataReference]::CreateFromFile($f.FullName)) } catch {}
}
foreach ($n in 'RevitAPI.dll', 'RevitAPIUI.dll') {
    $refs.Add([Microsoft.CodeAnalysis.MetadataReference]::CreateFromFile((Join-Path $revit $n)))
}
$opts = New-Object Microsoft.CodeAnalysis.CSharp.CSharpCompilationOptions(
    [Microsoft.CodeAnalysis.OutputKind]::DynamicallyLinkedLibrary)
$opts = $opts.WithOptimizationLevel([Microsoft.CodeAnalysis.OptimizationLevel]::Release)
# Core is read from bytes by the loader on each run (no restart needed after a rebuild).
Compile 'PmiBuildCore' 'PmiBuild.cs'
$outDll = Join-Path $outDir 'PmiBuildLoader.dll'
if ($InstallLoader -or -not (Test-Path $outDll)) { Compile 'PmiBuildLoader' 'Loader.cs' }

$addinDir = Join-Path $env:APPDATA 'Autodesk\Revit\Addins\2027'
New-Item -ItemType Directory -Force $addinDir | Out-Null
@"
<?xml version="1.0" encoding="utf-8"?>
<RevitAddIns>
  <AddIn Type="Command">
    <Name>PMI Build Frame V1-V4</Name>
    <Text>PMI Build Frame V1-V4</Text>
    <Description>Build PMI_Frame V1..V4, save .rvt and export IFC4/IFC2X3</Description>
    <Assembly>$outDll</Assembly>
    <AddInId>6E3C2B1A-4F5D-4C2E-9A71-0B8D5E2F1A11</AddInId>
    <FullClassName>PmiBuildLoader.Run</FullClassName>
    <VendorId>PMIS</VendorId>
    <VendorDescription>PMI research studio</VendorDescription>
  </AddIn>
</RevitAddIns>
"@ | Set-Content -Encoding UTF8 (Join-Path $addinDir 'PmiBuild.addin')
"Installed manifest in $addinDir"
