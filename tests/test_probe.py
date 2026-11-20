"""The Windows probe in scripts/spikes/windows-wsl: it is read-only on the computer it runs on, removes what it makes, and says what it does."""
import hashlib
import re
import unittest

from tests import support

REPO = support.REPO
FOLDER = REPO / "scripts" / "spikes" / "windows-wsl"
FILES = ("probe.cmd", "probe-look.sh", "probe-boot.sh", "probe-wsl.conf", "README.txt")
COPY_LINE = 'copy /y "%report%" "%here%probe-report.txt" >nul 2>nul'
ARGUMENTS_LINE = 'wsl -d %name% -e printf "[%%s]\\n" "a b" "c&d" "e|f" "g>h" "i^j" "k%%l" "(m)" "n\'o" "p;q" "$HOME" "~" "*" >> "%report%" 2>&1'


def batch_lines():
    """Read probe.cmd as ASCII text, after checking that every line of it ends with CR LF.

    Inputs:
        None.
    Returns:
        The lines of the file, without their line ends.
    Calls:
        None.
    """
    data = (FOLDER / "probe.cmd").read_bytes()
    assert data.count(b"\r\n") == data.count(b"\n"), "a line of probe.cmd does not end with CR LF"
    assert data.count(b"\r") == data.count(b"\r\n"), "probe.cmd has a carriage return that is not part of a line end"
    return data.decode("ascii").splitlines()


def code_lines():
    """The lines of probe.cmd that are commands: no comments, no blank lines.

    Inputs:
        None.
    Returns:
        The lines, as written.
    Calls:
        batch_lines - Read probe.cmd as ASCII text, after checking that every line of it ends with CR LF.
    """
    return [l for l in batch_lines() if l.strip() and not l.startswith("rem ")]


class ProbeTests(unittest.TestCase):
    """What the probe may and may not do on a person's computer."""

    def test_every_file_of_the_probe_is_there_and_has_the_line_ends_its_reader_needs(self):
        """Every probe file is there, plain ASCII, with the line ends its reader needs.

        A script with CR LF in it fails inside Linux with an error about a character that is not there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            self.assertNotIn
            self.assertFalse
            batch_lines - Read probe.cmd as ASCII text, after checking that every line of it ends with CR LF.
        """
        for name in FILES:
            self.assertTrue((FOLDER / name).is_file(), name + " is missing")
            data = (FOLDER / name).read_bytes()
            data.decode("ascii")
            if name != "probe.cmd":
                self.assertNotIn(b"\r", data, name + " must have LF line ends only")
        for gone in ("probe-inside.sh", "probe-after.sh"):
            self.assertFalse((FOLDER / gone).exists(), gone + " belonged to the first run and nothing uses it now")
        self.assertTrue(batch_lines())

    def test_the_probe_names_one_distribution_of_its_own_and_never_stops_the_whole_wsl(self):
        """Every wsl command that picks a distribution picks the probe's own, and `--shutdown` is never used.

        `wsl --shutdown` would stop the person's own Ubuntu in the middle of their work.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            self.assertEqual
            self.assertNotIn
            re.findall - lists every pattern match
            re.escape
            self.assertTrue
        """
        lines = code_lines()
        self.assertEqual([l for l in lines if l.startswith('set "name=')], ['set "name=jdub-probe"'])
        text = "\n".join(lines)
        for word in ("--shutdown", "--set-default", "--export", "--install", "--update", "--set-version", "--manage", "--mount", "--unmount",
                     "-d Ubuntu", "--unregister Ubuntu"):
            self.assertNotIn(word, text)
        for kind in ("--unregister", "--terminate", "--import"):
            targets = re.findall(re.escape(kind) + r"\s+(\S+)", text)
            self.assertTrue(targets and all(t == "%name%" for t in targets), kind + " must name only %name%")
        picked = re.findall(r"(?:^|\s)-d\s+(\S+)", text, flags=re.M) + re.findall(r"'-d','([^']+)'", text)
        self.assertTrue(len(picked) > 20 and all(p == "%name%" for p in picked), set(picked))

    def test_the_probe_asks_for_nothing_that_needs_administrator_rights_and_runs_only_the_programs_it_names(self):
        """No tool that changes the machine is called, and no script host or PowerShell is started.

        The probe exists to find out whether an ordinary user can do the job, so it must not itself raise its rights. Starting a program
        through PowerShell or a console proxy is also what security software watches for, and JDUB will not do it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            self.assertNotRegex
            re.escape
            self.assertLessEqual
            re.findall - lists every pattern match
            self.assertEqual
        """
        text = "\n".join(code_lines())
        for word in ("runas", "dism", "msiexec", "netsh", "bcdedit", "schtasks", "sc.exe", "reg add", "reg delete", "reg import", "setx", "icacls",
                     "takeown", "wmic", "mshta", "wscript", "cscript", "bitsadmin", "Invoke-WebRequest", "Add-AppxPackage", "Set-ExecutionPolicy", "pwsh",
                     "powershell", "conhost", "rundll32", "regsvr32", "forfiles", "pcalua", "installutil", "msbuild", "attrib", "cacls"):
            self.assertNotRegex(text, r"(?i)\b" + re.escape(word) + r"\b")
        self.assertLessEqual(set(re.findall(r"\breg\s+(\w+)", text)), {"query"})
        self.assertEqual(set(re.findall(r"\bnet\s+(\w+)", text)), {"session"})
        self.assertEqual(set(re.findall(r"(?m)^certutil\s+(\S+)", text)), {"-hashfile"})

    def test_the_probe_hides_nothing_and_leaves_nothing_behind_on_the_windows_side(self):
        """No hidden window, no persistence, and no program started out of sight.

        Security programs look for hidden windows, startup entries, scheduled tasks and services, and so does the person who has to approve
        a program. The probe has none of them, and the minimized window of test D1 is there to be seen in the taskbar.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            self.assertNotRegex
            re.escape
            self.assertEqual
        """
        text = "\n".join(code_lines())
        for word in ("-WindowStyle", "Hidden", "--headless", "-EncodedCommand", "CurrentVersion\\Run", "Startup", "RunOnce", "Start-Process", "vbs", "/ru "):
            self.assertNotRegex(text, r"(?i)" + re.escape(word))
        self.assertEqual([l for l in code_lines() if l.startswith("start ")], [
            'start "" /b wsl -d %name% -e sleep 45 >nul 2>&1',
            'start "" "%wslgpath%" -d %name% -- sleep 30',
            'start "" /min wsl.exe -d %name% -e sleep 30',
        ])

    def test_the_probe_reaches_no_address_but_this_computer(self):
        """curl.exe is only asked for pages on this computer, and no other web address is named.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            re.findall - lists every pattern match
            self.assertTrue
            re.match - matches a pattern at the start of text
            self.assertEqual
        """
        text = "\n".join(code_lines())
        addresses = re.findall(r"\bhttps?://\S+", text)
        self.assertTrue(addresses and all(re.match(r"http://(127\.0\.0\.1|localhost):1808[12]/$", a) for a in addresses), addresses)
        self.assertEqual(set(re.findall(r"curl\.exe\s+-s\s+-m\s+5\s+(\S+)", text)), set(addresses))

    def test_the_probe_removes_its_distribution_and_its_folder_whatever_happened_after_the_import(self):
        """Both a failed import and a finished run reach the cleanup, which unregisters, then deletes.

        The distribution is unregistered only when this run imported it, so a failed import can never remove one that was already there. The folder is
        deleted only after LOCALAPPDATA is known to be set, so the path can never shrink to a folder at the root of a drive.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            self.assertEqual
            self.assertLess
            self.assertIn
        """
        lines = code_lines()
        self.assertEqual([l for l in lines if l.startswith('set "dir=')], ['set "dir=%LOCALAPPDATA%\\jdub-probe"'])
        self.assertLess(lines.index("if not defined LOCALAPPDATA goto nolocal"), lines.index('set "dir=%LOCALAPPDATA%\\jdub-probe"'))
        removals = [l for l in lines if "rmdir" in l]
        self.assertEqual(removals, ['if exist "%dir%" rmdir /s /q "%dir%" >nul 2>nul'] * 2)
        cleanup = lines.index(":cleanup")
        failed = lines.index('if not "%lastcode%"=="0" goto cleanup')
        self.assertLess(failed, lines.index('set "imported=1"'))
        self.assertLess(lines.index('set "imported=1"'), cleanup)
        unregister = lines.index("if defined imported call :run wsl --unregister %name%")
        self.assertLess(cleanup, unregister)
        self.assertLess(unregister, max(n for n, l in enumerate(lines) if "rmdir" in l))
        self.assertEqual([l for l in lines if "call :run wsl --unregister" in l], ["if defined imported call :run wsl --unregister %name%"])
        self.assertIn('if exist "%dir%" echo NOT REMOVED: the folder %dir% is still there, delete it by hand >> "%report%"', lines)

    def test_the_probe_does_not_run_over_a_distribution_that_is_already_there(self):
        """It asks by running the distribution, and stops before the import when that works.

        The distribution of an earlier, interrupted run might hold something, and it might even be somebody's own. What wsl answered goes into
        the report, so a wrong stop can be understood.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            self.assertEqual
            self.assertLess
            self.assertFalse
        """
        lines = code_lines()
        ask = lines.index("call :run wsl -d %name% -e echo a-distribution-called-%name%-is-there")
        self.assertEqual(lines[ask + 1], 'if "%lastcode%"=="0" goto exists')
        self.assertLess(ask, [n for n, l in enumerate(lines) if "--import" in l][0])
        exists = lines[lines.index(":exists"):lines.index(":finish")]
        self.assertFalse([l for l in exists if "--unregister" in l and not l.startswith("echo")])

    def test_the_probe_compares_exit_codes_as_text_because_wsl_answers_minus_one(self):
        """No line uses `if errorlevel`; the code is saved on the next line and compared with the text 0.

        `if not errorlevel 1` is true for -1, which is what wsl answers when there is no such distribution, so the
        first real run of the probe on 2026-11-15 stopped at once, saying that a distribution that did not exist was there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            self.assertNotRegex
            self.assertTrue
            re.match - matches a pattern at the start of text
        """
        for line in code_lines():
            self.assertNotRegex(line, r"(?i)\bif\s+(not\s+)?errorlevel\b")
            if "%errorlevel%" in line:
                self.assertTrue(line == 'set "lastcode=%errorlevel%"' or re.match(r"echo \[exit code %errorlevel%\]( [a-z0-9 ]+)? >> \"%report%\"$", line), line)

    def test_every_jump_of_the_probe_lands_on_a_label_and_every_label_is_used(self):
        """A jump to a label that is not there, or a label that nothing uses, is a mistake in the flow.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            re.findall - lists every pattern match
            self.assertEqual
        """
        lines = code_lines()
        labels = [l[1:] for l in lines if l.startswith(":")]
        used = set()
        for line in lines:
            used.update(re.findall(r"\bgoto\s+(\w+)", line))
            used.update(re.findall(r"\bcall\s+:(\w+)", line))
        self.assertEqual(len(labels), len(set(labels)), "a label appears twice")
        self.assertEqual(sorted(used), sorted(labels))

    def test_the_probe_ends_with_exit_b_and_waits_for_a_key_only_when_it_was_started_by_a_double_click(self):
        """The one `pause` is guarded by there being no argument, and the file ends the way jdub.cmd does.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            self.assertEqual
            re.search - finds a pattern in text
            re.match - matches a pattern at the start of text
        """
        lines = code_lines()
        self.assertEqual([l for l in lines if re.search(r"\bpause\b", l)], ['if "%~1"=="" pause >nul'])
        self.assertEqual([l for l in lines if re.match(r"\s*exit\b", l)], ["exit /b %code%"])
        self.assertEqual(lines[-1], "exit /b %code%")
        self.assertEqual([l for l in lines if l.endswith("(") or l.strip() == ")"], [], "a bracketed block hides %errorlevel% from the line after it")

    def test_every_question_to_the_person_has_an_answer_it_gives_up_waiting_for(self):
        """Each `choice` has a time limit and a default, and nothing else waits for a key or for typing.

        A probe that stops at a question nobody is there to answer never reaches its cleanup and leaves the throwaway distribution behind.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            self.assertEqual
            self.assertIn
            self.assertNotIn
            self.assertNotRegex
        """
        text = "\n".join(code_lines())
        asks = [l for l in code_lines() if l.startswith("choice ")]
        self.assertEqual(len(asks), 2)
        for line in asks:
            self.assertIn("/c YNX /t 20 /d X /m ", line)
        for word in ("set /p", "timeout ", "more "):
            self.assertNotIn(word, text)
        self.assertNotRegex(text, r"(?m)^pause\b")

    def test_the_programs_it_leaves_running_end_by_themselves_or_with_the_distribution(self):
        """Every held session is a `sleep` of at most 45 seconds, started one of three visible ways.

        Nothing the probe starts on the Windows side can outlive the distribution it holds, and nothing runs forever. The three
        marker sleeps of test C2 are started inside the throwaway distribution, so they end when it is stopped or removed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            re.findall - lists every pattern match
            self.assertEqual
            self.assertTrue
            re.search - finds a pattern in text
            self.assertNotIn
        """
        lines = code_lines()
        starts = [l for l in lines if l.startswith("start ")]
        held = [int(n) for l in starts for n in re.findall(r"sleep['\",\s]+(\d+)", l)]
        self.assertEqual(len(held), 3)
        self.assertTrue(max(held) <= 45, held)
        inside = [l for l in lines if re.search(r"\bsleep 31\d\d\b", l)]
        self.assertEqual(len(inside), 3)
        for line in inside:
            self.assertTrue(line.startswith('wsl -d %name% -e sh -c "'), line)
        self.assertEqual(sorted(re.findall(r"\bsleep (31\d\d)\b", "\n".join(inside))), ["3101", "3102", "3103"])
        self.assertNotIn("infinity", "\n".join(lines))

    def test_the_probe_writes_nothing_but_its_report_and_the_distribution_it_made(self):
        """The batch file writes only its report, its own folder and files inside its throwaway distribution.

        The report is made in the temporary folder, where a security program does not guard it, and copied next to probe.cmd once at the end.
        Nothing else in the user's own folders is written, copied, moved or deleted. The one line that sends symbols through wsl is checked
        as a whole, because the symbols sit inside quotes and are not redirections.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            self.assertIn
            self.assertEqual
            re.findall - lists every pattern match
            self.assertLess
            self.assertFalse
            re.search - finds a pattern in text
        """
        lines = code_lines()
        self.assertIn(ARGUMENTS_LINE, lines)
        self.assertEqual(lines.count(COPY_LINE), 1)
        text = "\n".join(l for l in lines if l not in (ARGUMENTS_LINE, COPY_LINE))
        allowed = {"%report%", "nul", "/dev/null", "/usr/local/bin/probe-boot.sh", "/etc/wsl.conf", "/tmp/rt.bin", "/tmp/big.bin", "%dir%\\rt.bin", "%dir%\\big.bin"}
        targets = {t.strip('"') for t in re.findall(r">>?\s*(\S+)", text)} - {"&1", "&2"}
        self.assertEqual(targets - allowed, set())
        self.assertIn("%report%", targets)
        self.assertEqual([l for l in lines if l.startswith("set \"report=")], ['set "report=%TEMP%\\jdub-probe-report.txt"'])
        first_write = min(n for n, l in enumerate(lines) if '> "%report%"' in l)
        self.assertLess(lines.index("if not defined TEMP goto nolocal"), first_write)
        self.assertLess(lines.index('set "report=%TEMP%\\jdub-probe-report.txt"'), first_write)
        self.assertEqual(set(re.findall(r"\bmkdir\s+(\S+)", text)), {'"%dir%"'})
        for word in ("del ", "erase ", "copy ", "move ", "xcopy ", "robocopy ", "ren "):
            self.assertFalse(re.search(r"(?im)^\s*" + word, text), word + " has no place in the probe")
        self.assertEqual(set(re.findall(r'\btype\s+("[^"]+")', text)), {'"%USERPROFILE%\\.wslconfig"'})

    def test_the_two_sizes_of_the_big_file_agree(self):
        """The file made inside has the size the batch file tells the reader to expect: 200 MiB in bytes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            code_lines - The lines of probe.cmd that are commands: no comments, no blank lines.
            re.findall - lists every pattern match
            self.assertEqual
        """
        text = "\n".join(code_lines())
        made = re.findall(r"head -c (\d+) /dev/urandom", text)
        said = re.findall(r"it should be (\d+)", text)
        self.assertEqual(made, [str(200 * 1024 * 1024)])
        self.assertEqual(said, made)

    def test_the_linux_scripts_only_look_except_the_files_the_boot_test_installs(self):
        """probe-look.sh only looks; probe-boot.sh writes one file in /tmp and listens on two named ports.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            re.findall - lists every pattern match
            self.assertNotRegex
            re.escape
            self.assertIn
        """
        look = (FOLDER / "probe-look.sh").read_text(encoding="ascii")
        self.assertEqual(set(re.findall(r">\s*(/[\w./-]+|&\d)", look)) - {"&1", "&2"}, {"/dev/null"})
        for word in ("rm ", "mv ", "cp ", "chmod", "chown", "mount -", "umount", "kill", "curl", "apk ", "ip link", "ip route", "ip addr add"):
            self.assertNotRegex(look, r"(?m)^\s*" + re.escape(word))
        self.assertEqual(re.findall(r"(?m)^\s*wget\s+(.*)$", look), ["-q -O - -T 3 http://127.0.0.1:18081/ 2>&1 | head -n 3"])
        boot = (FOLDER / "probe-boot.sh").read_text(encoding="ascii")
        self.assertEqual(sorted(set(re.findall(r">\s*(/[\w./-]+)", boot))), ["/dev/null", "/tmp/probe-boot-ran"])
        self.assertEqual(re.findall(r"(?m)^serve (.*) &$", boot), ["-p 18081", "-s 127.0.0.1 -p 18082"])
        self.assertIn("nc -l ", boot)

    def test_the_wsl_conf_the_probe_installs_sets_what_the_design_depends_on(self):
        """It sets a start command and switches drive mounts, interop and the Windows path off.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        lines = [l.strip() for l in (FOLDER / "probe-wsl.conf").read_text(encoding="ascii").splitlines() if l.strip()]
        self.assertEqual(lines, ["[boot]", "command = /usr/local/bin/probe-boot.sh", "[automount]", "enabled = false", "[interop]", "enabled = false", "appendWindowsPath = false"])

    def test_the_readme_says_what_the_probe_changes_how_to_undo_it_and_where_the_image_came_from(self):
        """The page names what it makes, the undo command, the rights it needs and the image's hash.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
        """
        text = " ".join((FOLDER / "README.txt").read_text(encoding="ascii").split())
        for part in ("wsl --unregister jdub-probe", "%LOCALAPPDATA%\\jdub-probe", "no administrator rights", "never runs wsl --shutdown", "probe-report.txt",
                     "jdub-probe-report.txt in your temporary folder", ".wslconfig", "does not change it", "security program", "starts no hidden window and no PowerShell",
                     "never to the internet",
                     "alpinelinux/docker-alpine", "cdaa38cb8de3537967ee5b6c9b6cd00cc962da2b018e6eea48696bb274923012"):
            self.assertIn(part, text)

    def test_the_image_is_the_one_the_readme_names_and_stays_out_of_git(self):
        """The image matches the page's SHA-256, and git ignores it and every saved report.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            self.skipTest
            re.search - finds a pattern in text
            self.assertEqual
            hashlib.sha256 - hashes bytes with SHA-256
        """
        lines = {l.strip() for l in (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()}
        for entry in ("scripts/spikes/windows-wsl/probe-rootfs.tar.gz", "scripts/spikes/windows-wsl/probe-report.txt", "scripts/spikes/windows-wsl/probe-report-*.txt"):
            self.assertIn(entry, lines)
        image = FOLDER / "probe-rootfs.tar.gz"
        if not image.exists():
            self.skipTest("probe-rootfs.tar.gz is not kept in the repository; its hash is in README.txt")
        wanted = re.search(r"SHA-256 is ([0-9a-f]{64})", (FOLDER / "README.txt").read_text(encoding="ascii")).group(1)
        self.assertEqual(hashlib.sha256(image.read_bytes()).hexdigest(), wanted)


if __name__ == "__main__":
    unittest.main()
