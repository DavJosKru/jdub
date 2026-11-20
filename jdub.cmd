@echo off
rem jdub for Windows: needs Python 3.10 or newer (the py launcher, or python on the PATH) and Docker Desktop or Podman.
rem A double-click gives it no command, and Windows closes the window as soon as the file ends. So with no command this file
rem lists the commands and waits for a key, and it also waits after the message when Python is missing.
rem With a command it never waits: SAM runs it that way and reads the exit code.
rem Python is looked for by running it, not by looking for a file: Windows has a python shortcut that opens the Microsoft Store
rem when Python is not installed, and a search for the file would take that shortcut for Python.
setlocal
set "root=%~dp0"
if "%root:~-1%"=="\" set "root=%root:~0,-1%"
if not defined JDUB_ROOT set "JDUB_ROOT=%root%"
set "PYTHONPATH=%root%\src;%PYTHONPATH%"
set "wait="
if "%~1"=="" set "wait=1"
py -3 -c "import sys" >nul 2>nul && goto usepy
python -c "import sys" >nul 2>nul && goto usepython
echo jdub: Python 3.10 or newer is needed and was not found 1>&2
echo        Install it from python.org with "py launcher" ticked, open a new terminal and try again. docs\INSTALLATION.md has the steps. 1>&2
echo        A python that opens the Microsoft Store is only a shortcut and is not Python. 1>&2
set "code=1"
goto finish

:usepy
set "python=py -3"
goto run

:usepython
set "python=python"

:run
if "%wait%"=="1" goto help
%python% -m jdub %*
set "code=%errorlevel%"
goto finish

:help
echo jdub needs a command. Open Command Prompt or PowerShell in this folder and type one, for example:
echo.
echo     jdub.cmd status
echo.
%python% -m jdub --help
set "code=%errorlevel%"
if "%code%"=="0" set "code=2"

:finish
if defined wait echo.
if defined wait echo Press any key to close this window.
if defined wait pause >nul
exit /b %code%
