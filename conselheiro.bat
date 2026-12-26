@echo off
rem Liga tudo: captura (bipe), voz e a janela do app. O que ja estiver ligado nao duplica.
call "%~dp0ligar.bat"
start "" pyw "%~dp0app.pyw"
