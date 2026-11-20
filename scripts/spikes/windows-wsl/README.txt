JDUB host probe for Windows, second run
=======================================

What it is for
  JDUB wants to run on a Windows computer with no Python and no Docker Desktop installed, by importing a small Linux of its
  own into WSL 2 (the part of Windows that runs Linux) for the current user only. The first run of this probe showed that an
  ordinary user can import one, and that WSL stops it on its own within 45 seconds after the last window closes. This run asks
  what is left: how to keep it running without tricks, whether Windows reaches a port opened inside it, whether the drives
  are really unmounted, and whether files and arguments pass through wsl unharmed.

What it does
  1. Writes down your Windows and WSL versions, whether it was started as administrator, where the programs it needs are,
     and what wsl.exe says when asked for help. It reads your .wslconfig file if you have one and does not change it.
  2. Imports a throwaway Linux called jdub-probe (Alpine Linux, 3.7 MB, from probe-rootfs.tar.gz) into
     %LOCALAPPDATA%\jdub-probe. No administrator rights are needed.
  3. Looks around inside it.
  Test A: sends arguments with spaces and symbols through wsl and prints what arrived.
  Test B: sends a 3.7 MB file and then 200 MB each way through wsl, and compares hashes. It makes the 200 MB file inside
          the distribution and brings a copy into %LOCALAPPDATA%\jdub-probe, which is deleted at the end.
  Test C: switches off drive mounts and Windows programs in the distribution's wsl.conf, sets a start command that opens two
          ports, restarts it and looks again.
  Test C2: holds one session open, asks for the two ports from Windows with curl.exe (to this computer only, never to the
          internet), starts three programs from short sessions and sees which survive, then watches how long the distribution
          takes to stop after the held session ends.
  Test D: keeps the distribution running in up to two ways that hide nothing (Microsoft's own wslg.exe, if it is installed,
          and a minimized window) and asks you after each whether a window or a taskbar button appeared. Please look at the
          screen. The question times out after 20 seconds with the answer "cannot tell".
  4. Removes the distribution and its folder.

What it changes
  It creates one WSL distribution named jdub-probe and the folder %LOCALAPPDATA%\jdub-probe, and removes both at the end. It writes its
  report to jdub-probe-report.txt in your temporary folder while it runs, and copies it next to probe.cmd once, at the end. It
  never touches another distribution and never runs wsl --shutdown, so work in your own Ubuntu is not stopped. It needs no
  administrator rights and says so in the report. It starts no hidden window and no PowerShell, and it leaves nothing running.

If your security program says something
  The first run made a security program ask whether probe.cmd may change probe-report.txt in a protected folder (your Desktop).
  Writing the report in the temporary folder is meant to avoid that, so a question about the final copy is the only one to expect.
  Answer allow if it asks. If it blocks anything else, or says anything about wsl.exe, certutil.exe or curl.exe, please tell me
  which program said it and what it said: a way of working that a security program objects to is not one JDUB will use.

How to run it
  Double-click probe.cmd, or run it from Command Prompt or PowerShell. It takes about four minutes. Leave the window open until
  it says it has finished, then tell me, or send me probe-report.txt.

If it was interrupted
  Open Command Prompt or PowerShell and type:  wsl --unregister jdub-probe
  then delete the folder %LOCALAPPDATA%\jdub-probe. Nothing else was changed.

Where the Linux image comes from
  The Alpine Linux 3.24.4 mini root file system for x86_64, taken from the project's own repository on GitHub
  (alpinelinux/docker-alpine, branch v3.24). Its SHA-256 is cdaa38cb8de3537967ee5b6c9b6cd00cc962da2b018e6eea48696bb274923012.
  The file is not kept in the JDUB repository.
