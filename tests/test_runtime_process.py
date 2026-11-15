"""The runtime wrapper against a real process: files really go through a pipe to a program that reads them.

The other runtime tests replace the process with a stand-in object. That cannot see a mistake in the plumbing itself, such as closing a pipe
that Python closes later, which is what stopped the first real `jdub up`. These tests start a real program, a very small one that is put in
place of docker and that answers the way docker does to `cp - NAME:/`.
"""
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import support  # noqa: F401  (puts src on the path)
from jdub import JdubError
from jdub.runtime import CliRuntime

STAND_IN = r'''
import os
import sys
import tarfile
import time

root = os.environ["STAND_IN_ROOT"]
mode = os.environ.get("STAND_IN_MODE", "")
args = sys.argv[1:]
if args[:2] != ["cp", "-"] or len(args) != 3:
    sys.stderr.write("stand-in docker: it only does 'cp - NAME:/'\n")
    sys.exit(2)
name = args[2].split(":", 1)[0]
if mode == "hang":
    time.sleep(60)
if mode == "refuse" or not os.path.isdir(os.path.join(root, name)):
    sys.stderr.write("Error response from daemon: No such container: " + name + "\n")
    sys.exit(1)
with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as archive:
    for member in archive:
        target = os.path.join(root, name, member.name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as out:
            out.write(archive.extractfile(member).read())
        os.chmod(target, member.mode)
        os.utime(target, (member.mtime, member.mtime))
'''


class RealProcessCopyTests(unittest.TestCase):
    """CliRuntime.copy_in with a real program on the other end of the pipe."""

    def setUp(self):
        """Make a program named docker, and a folder that stands for the insides of the containers.

        There is one container, c1.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.skipTest
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            self.addCleanup
            Path - builds a filesystem path
            mock.patch.dict
            CliRuntime
        """
        if os.name == "nt":
            self.skipTest("the stand-in program is a shell script, which Windows does not run")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.boxes = base / "boxes"
        (self.boxes / "c1").mkdir(parents=True)
        (base / "stand_in.py").write_text(STAND_IN, encoding="utf-8")
        wrapper = base / "docker"
        wrapper.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{base / "stand_in.py"}" "$@"\n', encoding="utf-8")
        wrapper.chmod(0o755)
        self.base = base
        patch = mock.patch.dict(os.environ, {"STAND_IN_ROOT": str(self.boxes), "STAND_IN_MODE": ""})
        patch.start()
        self.addCleanup(patch.stop)
        self.rt = CliRuntime(str(wrapper), clock=lambda: 1700000000, copy_timeout=30)

    def test_a_small_file_arrives_with_its_mode_and_its_folders(self):
        """The file is in the container, in new folders, with the contents, mode and date it was sent with.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rt.copy_in
            self.assertEqual
        """
        self.rt.copy_in("c1", "/var/lib/x/garage.toml", b"rpc_secret = 1\n", mode=0o600)
        there = self.boxes / "c1" / "var" / "lib" / "x" / "garage.toml"
        self.assertEqual(there.read_bytes(), b"rpc_secret = 1\n")
        self.assertEqual((there.stat().st_mode & 0o777, int(there.stat().st_mtime)), (0o600, 1700000000))

    def test_a_big_file_streams_from_disk_and_arrives_whole(self):
        """Twelve megabytes from a file go through the pipe and arrive unchanged.

        That is far more than the pipe holds, so the writer has to wait for the reader again and again.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            hashlib.sha256 - hashes bytes with SHA-256
            self.rt.copy_in
            self.assertEqual
        """
        big = self.base / "airgap.tar.zst"
        big.write_bytes(b"".join(hashlib.sha256(str(i).encode()).digest() * 32 for i in range(12 * 1024)))
        self.rt.copy_in("c1", "/var/lib/rancher/k3s/agent/images/airgap.tar.zst", source=str(big))
        there = self.boxes / "c1" / "var" / "lib" / "rancher" / "k3s" / "agent" / "images" / "airgap.tar.zst"
        self.assertEqual(hashlib.sha256(there.read_bytes()).hexdigest(), hashlib.sha256(big.read_bytes()).hexdigest())
        self.assertEqual(there.stat().st_size, 12 * 1024 * 1024)

    def test_a_missing_container_is_reported_in_the_runtimes_words(self):
        """A runtime that stops at once leaves the writer a broken pipe, and the answer is still its own.

        The runtime never reads the file here, so the error to read is the one it printed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            self.rt.copy_in
            self.assertIn
        """
        big = self.base / "big"
        big.write_bytes(b"x" * (8 * 1024 * 1024))
        with self.assertRaises(JdubError) as caught:
            self.rt.copy_in("c9", "/etc/big", source=str(big))
        self.assertIn("copying big into c9 failed: Error response from daemon: No such container: c9", str(caught.exception))

    def test_a_runtime_that_refuses_a_small_file_is_reported_too(self):
        """A runtime that refuses a small file is reported too.

        The whole tar fits in the pipe before the runtime answers, and the answer still comes through.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.dict
            self.assertRaises
            self.rt.copy_in
            self.assertIn
        """
        with mock.patch.dict(os.environ, {"STAND_IN_MODE": "refuse"}), self.assertRaises(JdubError) as caught:
            self.rt.copy_in("c1", "/etc/small", b"x")
        self.assertIn("copying small into c1 failed: Error response from daemon", str(caught.exception))

    def test_a_copy_that_hangs_is_stopped(self):
        """A runtime that never finishes is killed when the time is up.

        The error says what was being copied.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            CliRuntime
            mock.patch.dict
            self.assertRaises
            self.assertIn
        """
        quick = CliRuntime(self.rt.binary, copy_timeout=1)
        with mock.patch.dict(os.environ, {"STAND_IN_MODE": "hang"}), self.assertRaises(JdubError) as caught:
            quick.copy_in("c1", "/etc/slow", b"x")
        self.assertIn("copying slow into c1 did not finish in 1 seconds and was stopped", str(caught.exception))

    def test_a_runtime_that_is_not_there_is_an_error_with_a_reason(self):
        """A program that cannot be started gives JDUB's own error, not a traceback.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            CliRuntime
            self.assertIn
        """
        with self.assertRaises(JdubError) as caught:
            CliRuntime(str(self.base / "no-such-docker")).copy_in("c1", "/etc/x", b"x")
        self.assertIn("no-such-docker could not be started to copy x into c1", str(caught.exception))

    def test_a_file_that_cannot_be_read_stops_before_anything_starts(self):
        """A missing source file is reported by name, and the runtime is never started.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            self.rt.copy_in
            self.assertIn
            self.assertFalse
        """
        with self.assertRaises(JdubError) as caught:
            self.rt.copy_in("c1", "/etc/x", source=str(self.base / "missing.tar"))
        self.assertIn("missing.tar cannot be read, so it cannot be copied into c1", str(caught.exception))
        self.assertFalse((self.boxes / "c1" / "etc" / "x").exists())


if __name__ == "__main__":
    unittest.main()
