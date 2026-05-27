@echo off
chcp 65001 > nul
setlocal

echo.
echo ============================================================
echo   WhisperBox ^| Build de producao
echo ============================================================
echo.

echo [1/5] Preparando FFmpeg...
python setup_build.py
if errorlevel 1 goto erro

echo.
echo [2/5] Gerando icone...
python gerar_icone.py
if errorlevel 1 goto erro

echo.
echo [3/5] Limpando cache de icones do Windows...
del /f /q "%localappdata%\IconCache.db" 2>nul
del /f /q "%localappdata%\Microsoft\Windows\Explorer\iconcache*" 2>nul
echo       OK

echo.
echo [4/5] Gerando .exe com PyInstaller...
echo.
python -m PyInstaller whisperbox.spec --noconfirm
if errorlevel 1 goto erro

echo.
echo [5/5] Concluido!
for %%I in (dist\WhisperBox.exe) do echo Tamanho: %%~zI bytes
echo Local:   dist\WhisperBox.exe
echo.
echo NOTA: O FFmpeg foi embutido no .exe.
echo       O usuario final nao precisa instala-lo separadamente.
goto fim

:erro
echo.
echo ERRO durante o build. Verifique as mensagens acima.
echo.

:fim
pause
