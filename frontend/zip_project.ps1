# zip_project.ps1
# Makes a temporary stripped copy of your project and zips it cleanly

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $ProjectRoot

$TempFolder = Join-Path $ProjectRoot "__export_temp"
$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$ZipName = "project_export_$Timestamp.zip"
$ZipPath = Join-Path $ProjectRoot $ZipName

Write-Host "Creating clean export folder..."
if (Test-Path $TempFolder) {
    Remove-Item $TempFolder -Recurse -Force
}

# Copy everything EXCEPT excluded folders
Write-Host "Copying files..."
Get-ChildItem $ProjectRoot -Force |
    Where-Object {
        $_.Name -notin @("node_modules", ".git", "dist", "__export_temp")
    } |
    ForEach-Object {
        Copy-Item $_.FullName -Destination $TempFolder -Recurse -Force
    }

Write-Host "Creating zip..."
Compress-Archive -Path $TempFolder\* -DestinationPath $ZipPath -Force

# Cleanup
Remove-Item $TempFolder -Recurse -Force

Write-Host ""
Write-Host "✅ Export complete!"
Write-Host "Created: $ZipPath"
