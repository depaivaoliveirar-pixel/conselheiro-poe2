@echo off
start "" pyw "%~dp0app.pyw"
start "" pyw "%~dp0captura.pyw"
if exist "%USERPROFILE%\Documents\whisper-tools\whisper-venv\Scripts\pythonw.exe" start "" "%USERPROFILE%\Documents\whisper-tools\whisper-venv\Scripts\pythonw.exe" "%~dp0voz.pyw"
start "" steam://rungameid/2694490
