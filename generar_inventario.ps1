[CmdletBinding()]
param([string]$Root = (Get-Location).Path)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path -LiteralPath $Root).Path
$Output = Join-Path $Root "inventario_documentacion"
New-Item -ItemType Directory -Force -Path $Output | Out-Null
$Excluded = @(".git",".venv","venv","__pycache__",".pytest_cache",".ruff_cache","node_modules","dist","build",".mypy_cache","inventario_documentacion")
$all = @(Get-ChildItem -LiteralPath $Root -Recurse -Force | Where-Object {
  $rel=$_.FullName.Substring($Root.Length).TrimStart('\','/')
  $parts=$rel -split '[\\/]'
  -not ($parts | Where-Object { $Excluded -contains $_ })
})
$files=@($all | Where-Object { -not $_.PSIsContainer })
$folders=@($all | Where-Object { $_.PSIsContainer })
$files | ForEach-Object {
  [pscustomobject]@{RutaRelativa=$_.FullName.Substring($Root.Length).TrimStart('\','/'); Extension=$_.Extension; Bytes=$_.Length; Modificado=$_.LastWriteTime.ToString("s")}
} | Sort-Object RutaRelativa | Export-Csv -NoTypeInformation -Encoding UTF8 -Path (Join-Path $Output "inventario_archivos.csv")
$lines=[System.Collections.Generic.List[string]]::new()
$lines.Add("RAIZ: $Root"); $lines.Add("CARPETAS: $($folders.Count)"); $lines.Add("ARCHIVOS: $($files.Count)"); $lines.Add("")
function Add-Tree([string]$Path,[string]$Prefix) {
  $children=@(Get-ChildItem -LiteralPath $Path -Force | Where-Object { $_.Name -notin $Excluded } | Sort-Object @{Expression={$_.PSIsContainer};Descending=$true},Name)
  for($i=0;$i -lt $children.Count;$i++){
    $item=$children[$i]; $last=($i -eq $children.Count-1)
    $branch=if($last){"└── "}else{"├── "}
    $lines.Add("$Prefix$branch$($item.Name)")
    if($item.PSIsContainer){$next=if($last){"    "}else{"│   "}; Add-Tree $item.FullName ($Prefix+$next)}
  }
}
Add-Tree $Root ""
$lines | Set-Content -Encoding UTF8 (Join-Path $Output "arbol_proyecto.txt")
@("INVENTARIO SABERIA","Fecha: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')","Raíz: $Root","Carpetas: $($folders.Count)","Archivos: $($files.Count)","Archivos Python: $(($files | Where-Object Extension -eq '.py').Count)") | Set-Content -Encoding UTF8 (Join-Path $Output "resumen_inventario.txt")
Write-Host "Inventario estructural generado:" -ForegroundColor Green
Get-Content (Join-Path $Output "resumen_inventario.txt")
$pyScript=Join-Path $PSScriptRoot "catalogar_python.py"
if(Test-Path $pyScript){python $pyScript --root $Root --output (Join-Path $Output "catalogo_python.json")}
Write-Host "Salida: $Output"
