@echo off
rem JDUB host probe for Windows, second run. It needs no administrator rights: double-click it, or run it from a terminal.
rem The first run answered what it could. This run asks what was left open: how a program with no window can keep the distribution
rem running, whether Windows reaches a port opened inside it, whether the drives are really unmounted, and whether files and
rem arguments pass through wsl unharmed. It imports a throwaway Linux called jdub-probe from probe-rootfs.tar.gz, tries each thing
rem and removes it again. It never touches another WSL distribution and never runs wsl --shutdown. It only reads your .wslconfig.
rem It writes what it found to a file in your temporary folder and copies it next to this file at the end. About four minutes.
rem It starts nothing hidden: no PowerShell, no window that cannot be seen, nothing that stays behind.
setlocal
set "here=%~dp0"
set "name=jdub-probe"
set "report=%TEMP%\jdub-probe-report.txt"
set "WSL_UTF8=1"
if not defined LOCALAPPDATA goto nolocal
if not defined TEMP goto nolocal
set "dir=%LOCALAPPDATA%\jdub-probe"
for %%f in (probe-rootfs.tar.gz probe-look.sh probe-boot.sh probe-wsl.conf) do if not exist "%here%%%f" goto missing
echo.
echo JDUB host probe, second run: about four minutes, no administrator rights needed.
echo It imports a throwaway Linux called %name%, tries a few things and removes it again.
echo Please stay at the computer and leave this window open until it says it has finished.
echo In test D it asks you two short questions about what you see on the screen.
echo If your security program asks about anything it does, please tell me what it said.
echo.
echo JDUB host probe, second run > "%report%" 2>nul
if not exist "%report%" goto noreport
echo started %date% %time% >> "%report%"
echo probe folder: %here% >> "%report%"
call :section windows
ver >> "%report%" 2>&1
echo processor architecture: %PROCESSOR_ARCHITECTURE% >> "%report%"
net session >nul 2>&1 && echo running as administrator: yes >> "%report%" || echo running as administrator: no >> "%report%"
call :section wsl
call :run wsl --version
call :run wsl --list --verbose
call :run wsl --help
call :section where the programs are
call :run where wsl.exe
call :run where wslg.exe
call :run where curl.exe
call :run where certutil.exe
call :section the .wslconfig file, read and not changed
if exist "%USERPROFILE%\.wslconfig" type "%USERPROFILE%\.wslconfig" >> "%report%"
if not exist "%USERPROFILE%\.wslconfig" echo there is no .wslconfig file >> "%report%"
call :section does a distribution called %name% exist already
call :run wsl -d %name% -e echo a-distribution-called-%name%-is-there
if "%lastcode%"=="0" goto exists
call :section import
if exist "%dir%" rmdir /s /q "%dir%" >nul 2>nul
mkdir "%dir%" >nul 2>nul
echo import started %time% >> "%report%"
call :run wsl --import %name% "%dir%" "%here%probe-rootfs.tar.gz" --version 2
echo import finished %time% >> "%report%"
if not "%lastcode%"=="0" goto cleanup
set "imported=1"
call :section look before: the distribution as WSL makes it
echo looking around inside
wsl -d %name% -e sh -s < "%here%probe-look.sh" >> "%report%" 2>&1
echo [exit code %errorlevel%] >> "%report%"
call :section A arguments through wsl -e
echo test A: do arguments with spaces and symbols arrive unchanged?
wsl -d %name% -e printf "[%%s]\n" "a b" "c&d" "e|f" "g>h" "i^j" "k%%l" "(m)" "n'o" "p;q" "$HOME" "~" "*" >> "%report%" 2>&1
echo [exit code %errorlevel%] >> "%report%"
call :section B files through wsl standard input and output
echo test B: moving files through wsl, 3.7 MB first and then 200 MB each way (about a minute)
echo the file on Windows, as certutil sees it: >> "%report%"
certutil -hashfile "%here%probe-rootfs.tar.gz" SHA256 >> "%report%" 2>&1
echo 3.7 MB in, started %time% >> "%report%"
wsl -d %name% -e sh -c "cat > /tmp/rt.bin" < "%here%probe-rootfs.tar.gz" >> "%report%" 2>&1
echo 3.7 MB in, finished %time% >> "%report%"
echo the same file inside, as sha256sum sees it: >> "%report%"
wsl -d %name% -e sha256sum /tmp/rt.bin >> "%report%" 2>&1
wsl -d %name% -e cat /tmp/rt.bin > "%dir%\rt.bin" 2>> "%report%"
echo the file that came back to Windows, as certutil sees it: >> "%report%"
certutil -hashfile "%dir%\rt.bin" SHA256 >> "%report%" 2>&1
echo 200 MB made inside, as sha256sum sees it: >> "%report%"
wsl -d %name% -e sh -c "head -c 209715200 /dev/urandom > /tmp/big.bin && sha256sum /tmp/big.bin" >> "%report%" 2>&1
echo 200 MB out, started %time% >> "%report%"
wsl -d %name% -e cat /tmp/big.bin > "%dir%\big.bin" 2>> "%report%"
echo 200 MB out, finished %time% >> "%report%"
for %%f in ("%dir%\big.bin") do echo the file on Windows is %%~zf bytes, it should be 209715200 >> "%report%"
echo the 200 MB file on Windows, as certutil sees it: >> "%report%"
certutil -hashfile "%dir%\big.bin" SHA256 >> "%report%" 2>&1
echo 200 MB in, started %time% >> "%report%"
wsl -d %name% -e sha256sum < "%dir%\big.bin" >> "%report%" 2>&1
echo 200 MB in, finished %time% >> "%report%"
call :section C the hardened wsl.conf with a start command, seen again from inside
echo test C: no drives, no Windows programs, a start command that opens two ports (about ten seconds)
wsl -d %name% -u root -e sh -c "cat > /usr/local/bin/probe-boot.sh && chmod 755 /usr/local/bin/probe-boot.sh" < "%here%probe-boot.sh" >> "%report%" 2>&1
wsl -d %name% -u root -e sh -c "cat > /etc/wsl.conf" < "%here%probe-wsl.conf" >> "%report%" 2>&1
call :run wsl --terminate %name%
echo cold start asked %time% >> "%report%"
wsl -d %name% -e true >> "%report%" 2>&1
echo cold start answered %time% >> "%report%"
wsl -d %name% -e sh -s < "%here%probe-look.sh" >> "%report%" 2>&1
echo [exit code %errorlevel%] after the restart >> "%report%"
call :section C2 ports and short sessions while one session is held open
echo test C2: a held session, two ports asked for from Windows, and short sessions that leave programs behind (about a minute)
call :run wsl --terminate %name%
start "" /b wsl -d %name% -e sleep 45 >nul 2>&1
echo holder started %time%, it runs sleep 45 >> "%report%"
ping -n 5 127.0.0.1 >nul
call :run curl.exe -s -m 5 http://127.0.0.1:18081/
call :run curl.exe -s -m 5 http://127.0.0.1:18082/
call :run curl.exe -s -m 5 http://localhost:18081/
wsl -d %name% -e sh -c "nohup sleep 3101 >/dev/null 2>&1 &" >> "%report%" 2>&1
wsl -d %name% -e sh -c "setsid sleep 3102 >/dev/null 2>&1 &" >> "%report%" 2>&1
wsl -d %name% -e sh -c "setsid nohup sleep 3103 >/dev/null 2>&1 &" >> "%report%" 2>&1
ping -n 3 127.0.0.1 >nul
echo three programs were started by short sessions that have ended: nohup, setsid, and setsid with nohup >> "%report%"
call :run wsl -d %name% -e ps
call :run curl.exe -s -m 5 http://127.0.0.1:18081/
echo now watching for the distribution to stop after the holder ends >> "%report%"
set "polls=0"
:pollc
ping -n 4 127.0.0.1 >nul
wsl --list --verbose | findstr /r /c:"%name%  *Running" >nul
set "lastcode=%errorlevel%"
if not "%lastcode%"=="0" goto stoppedc
set /a polls+=1
if %polls% lss 40 goto pollc
echo the distribution was still running after 40 checks, 3 seconds apart, at %time% >> "%report%"
goto afterc
:stoppedc
echo the distribution was seen stopped at %time%, after %polls% checks of 3 seconds >> "%report%"
:afterc
call :section D ways to keep the distribution running that hide nothing
echo test D: two ways to keep the distribution running. After each one a question appears: look at your screen and taskbar.
set "wslgpath="
if exist "%ProgramFiles%\WSL\wslg.exe" set "wslgpath=%ProgramFiles%\WSL\wslg.exe"
call :run where wslg.exe
if "%lastcode%"=="0" set "wslgpath=wslg.exe"
if not defined wslgpath echo wslg.exe was not found, so test D0 was skipped >> "%report%"
if not defined wslgpath goto afterwslg
echo test D0: wslg.exe
call :run wsl --terminate %name%
echo D0 holder started %time% >> "%report%"
start "" "%wslgpath%" -d %name% -- sleep 30
ping -n 7 127.0.0.1 >nul
call :run wsl --list --verbose
call :run wsl -d %name% -e ps
choice /c YNX /t 20 /d X /m "D0: is a new window or taskbar button on the screen right now? Y, N, or X if you cannot tell"
set "lastcode=%errorlevel%"
echo D0 answer, 1 is a window, 2 is no window, 3 is cannot tell: %lastcode% >> "%report%"
:afterwslg
echo test D1: a minimized window, which you should see in the taskbar
call :run wsl --terminate %name%
echo D1 holder started %time% >> "%report%"
start "" /min wsl.exe -d %name% -e sleep 30
ping -n 7 127.0.0.1 >nul
call :run wsl --list --verbose
call :run wsl -d %name% -e ps
choice /c YNX /t 20 /d X /m "D1: is a new window or taskbar button on the screen right now? Y, N, or X if you cannot tell"
set "lastcode=%errorlevel%"
echo D1 answer, 1 is a window, 2 is no window, 3 is cannot tell: %lastcode% >> "%report%"
:cleanup
call :section cleanup
if defined imported echo removing the throwaway distribution
if defined imported call :run wsl --terminate %name%
if defined imported call :run wsl --unregister %name%
if exist "%dir%" rmdir /s /q "%dir%" >nul 2>nul
if exist "%dir%" echo NOT REMOVED: the folder %dir% is still there, delete it by hand >> "%report%"
if defined imported call :run wsl -d %name% -e echo still-registered
if defined imported if "%lastcode%"=="0" echo NOT REMOVED: %name% is still registered, remove it with: wsl --unregister %name% >> "%report%"
echo finished %date% %time% >> "%report%"
copy /y "%report%" "%here%probe-report.txt" >nul 2>nul
set "lastcode=%errorlevel%"
echo.
if "%lastcode%"=="0" echo Finished. What it found is in this file:
if "%lastcode%"=="0" echo     %here%probe-report.txt
if not "%lastcode%"=="0" echo Finished, but the report could not be copied next to probe.cmd. It is in this file, please send it to me:
if not "%lastcode%"=="0" echo     %report%
echo Nothing else was changed. Tell me it is done, or send me that file.
set "code=0"
goto finish

:section
echo.>> "%report%"
echo == %* >> "%report%"
goto :eof

:run
echo.>> "%report%"
echo $ %* >> "%report%"
%* >> "%report%" 2>&1
set "lastcode=%errorlevel%"
echo [exit code %lastcode%] >> "%report%"
goto :eof

:nolocal
echo probe: the LOCALAPPDATA or TEMP setting is missing, so nothing was done 1>&2
set "code=1"
goto finish

:missing
echo probe: a file next to probe.cmd is missing, so nothing was done 1>&2
echo        it needs probe-rootfs.tar.gz, probe-look.sh, probe-boot.sh and probe-wsl.conf 1>&2
set "code=1"
goto finish

:noreport
echo probe: the report file could not be written in your temporary folder (%TEMP%), so nothing was done 1>&2
set "code=1"
goto finish

:exists
echo probe: wsl found a distribution named %name% (answer code %lastcode%), perhaps from an earlier run, so nothing was done 1>&2
echo        If you do not need it, remove it with: wsl --unregister %name% 1>&2
echo a distribution named %name% already exists (answer code %lastcode%), nothing was done >> "%report%"
set "code=1"

:finish
if "%~1"=="" echo.
if "%~1"=="" echo Press any key to close this window.
if "%~1"=="" pause >nul
exit /b %code%
