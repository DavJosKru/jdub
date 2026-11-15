@echo off
rem jdub for Windows: needs Python 3.10 or newer (the py launcher, or python on the PATH) and Docker Desktop or Podman.
setlocal
set "root=%~dp0"
if "%root:~-1%"=="\" set "root=%root:~0,-1%"
if not defined JDUB_ROOT set "JDUB_ROOT=%root%"
set "PYTHONPATH=%root%\src;%PYTHONPATH%"
where py >nul 2>nul
if not errorlevel 1 goto usepy
where python >nul 2>nul
if not errorlevel 1 goto usepython
echo jdub: Python 3.10 or newer is needed and was not found 1>&2
exit /b 1

:usepy
py -3 -m jdub %*
exit /b %errorlevel%

:usepython
python -m jdub %*
exit /b %errorlevel%
