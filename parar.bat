@echo off
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name like 'pyw%%' or Name like 'pythonw%%'\" | Where-Object { $_.CommandLine -like '*captura.pyw*' -or $_.CommandLine -like '*voz.pyw*' } | ForEach-Object { Stop-Process -Id $_.ProcessId }"
