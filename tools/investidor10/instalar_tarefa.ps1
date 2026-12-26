param(
  [string]$Hora = "21:00"
)

$ErrorActionPreference = "Stop"
$NomeTarefa = "Painel - Investidor10"
$RepoRaiz = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$CmdPath = Join-Path $PSScriptRoot "rodar_investidor10.cmd"

if (-not (Test-Path $CmdPath)) {
  throw "Arquivo não encontrado: $CmdPath"
}

$existente = Get-ScheduledTask -TaskName $NomeTarefa -ErrorAction SilentlyContinue
if ($existente) {
  Unregister-ScheduledTask -TaskName $NomeTarefa -Confirm:$false
}

$Trigger = New-ScheduledTaskTrigger -Daily -At $Hora
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
$Principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive
$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument ('/c "' + $CmdPath + '"') -WorkingDirectory $RepoRaiz

Register-ScheduledTask -TaskName $NomeTarefa -Trigger $Trigger -Settings $Settings -Principal $Principal -Action $Action | Out-Null

Write-Host "Tarefa '$NomeTarefa' instalada para rodar todos os dias às $Hora."
Write-Host "Para testar agora: schtasks /Run /TN `"$NomeTarefa`""
Write-Host "Para desinstalar: Unregister-ScheduledTask -TaskName `"$NomeTarefa`" -Confirm:`$false"
