@echo off
setlocal
cd /d "%~dp0"
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
set "PY=.runtime\tools\python.exe"
if exist ".runtime\ready" del ".runtime\ready"
if exist "%PY%" goto dependencies
echo Preparing private 64-bit Python runtime...
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $zip=Join-Path $env:TEMP ([guid]::NewGuid().ToString()+'.zip'); try { [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; (New-Object Net.WebClient).DownloadFile('https://api.nuget.org/v3-flatcontainer/python/3.12.10/python.3.12.10.nupkg',$zip); if((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne '0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8'){throw 'Python checksum mismatch'}; Expand-Archive -LiteralPath $zip -DestinationPath '.runtime' -Force } finally {Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue}"
if errorlevel 1 goto error
:dependencies
"%PY%" -m ensurepip --upgrade || goto error
"%PY%" -m pip install --disable-pip-version-check --only-binary=:all: --require-hashes -r windows.lock || goto error
"%PY%" -m compileall -q src || goto error
"%PY%" -c "import av,cv2,imageio_ffmpeg,moderngl;from PySide6 import QtWidgets;print(imageio_ffmpeg.get_ffmpeg_exe())" || goto error
echo installed>.runtime\ready
exit /b 0
:error
echo Setup failed. Check connection, disk space, the Microsoft Visual C++ x64 runtime and write access.
if not defined LOOPNIB_SETUP pause
exit /b 1
