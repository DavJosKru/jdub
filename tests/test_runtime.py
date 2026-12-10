"""The container runtime wrapper: the exact words it sends to Docker or Podman, and what it makes of the answers."""
import io
import json
import tarfile
import unittest

from tests import support  # noqa: F401  (puts src on the path)
from jdub import JdubError
from jdub.proc import Result
from jdub.runtime import CliRuntime, ContainerSpec, filter_args, labels_args, parse_size


class Recorder:
    """Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result)."""

    def __init__(self, answers=None):
        """Start with the answers.

        Inputs:
            answers: a list of (text that the command must hold, the Result to give).
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.calls, self.answers = [], answers or []

    def __call__(self, argv, timeout=None, stdin=None, env=None):
        """Keep the command and answer it.

        Inputs:
            argv: the command.
            timeout: ignored.
            stdin: kept with the command.
            env: ignored.
        Returns:
            The first answer whose text the command holds, else success with no output.
        Calls:
            self.calls.append
            Result
        """
        self.calls.append(list(argv) + ([f"<stdin:{stdin}>"] if stdin is not None else []))
        text = " ".join(argv)
        for needle, result in self.answers:
            if needle in text:
                return result
        return Result(0, "", "")


class Sink(io.BytesIO):
    """A pipe that remembers what was written to it after it is closed."""

    data = b""

    def close(self):
        """Keep the bytes, then close.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.getvalue
        """
        self.data = self.getvalue()
        super().close()


class Job:
    """Stands in for a started program with pipes."""

    def __init__(self, code=0, err=b""):
        """Make the pipes.

        Inputs:
            code: the exit code.
            err: what it wrote to its error output.
        Returns:
            Nothing.
        Calls:
            Sink - A pipe that remembers what was written to it after it is closed.
        """
        self.stdin, self.returncode, self.err = Sink(), code, err

    def communicate(self, timeout=None):
        """Finish as a real program does: flush the input pipe, then close it.

        Both fail when the caller closed the pipe first, as the first real `jdub up` showed.

        Inputs:
            timeout: ignored.
        Returns:
            (output, error output).
        Calls:
            self.stdin.flush
            self.stdin.close
        """
        self.stdin.flush()
        self.stdin.close()
        return b"", self.err


class WordsTests(unittest.TestCase):
    """The command lines."""

    def test_create_with_everything(self):
        """Every part of a spec has its own words, in a fixed order, and the image is never pulled.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            ContainerSpec
            CliRuntime
            self.assertEqual
        """
        run = Recorder()
        spec = ContainerSpec(name="c1", image="img:1", network="net", command=("serve", "--x"), env={"A": "1"}, labels={"io.jdub.cluster": "k"}, hostname="c1",
                             privileged=True, tmpfs=("/run",), volumes=(("vol", "/data", False), ("ro", "/etc/x", True)), ports=(("127.0.0.1", 6443, 6443),),
                             memory_mb=256, cgroupns="host", ulimits=("nofile=1:1",))
        CliRuntime("docker", run=run).create(spec)
        self.assertEqual(run.calls[0], ["docker", "create", "--name", "c1", "--network", "net", "--pull=never", "--restart", "no", "--label", "io.jdub.cluster=k",
                                        "--hostname", "c1", "--privileged", "--memory", "256m", "--cgroupns", "host", "-e", "A=1", "--tmpfs", "/run", "--ulimit",
                                        "nofile=1:1", "-v", "vol:/data", "-v", "ro:/etc/x:ro", "-p", "127.0.0.1:6443:6443", "img:1", "serve", "--x"])

    def test_create_with_nothing_extra(self):
        """A plain spec adds no optional words.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            CliRuntime
            ContainerSpec
            self.assertEqual
        """
        run = Recorder()
        CliRuntime("docker", run=run).create(ContainerSpec(name="c", image="i", network="n"))
        self.assertEqual(run.calls[0], ["docker", "create", "--name", "c", "--network", "n", "--pull=never", "--restart", "no", "i"])

    def test_network_create(self):
        """An isolated network has --internal, and a subnet is passed on.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            CliRuntime
            self.assertEqual
        """
        run = Recorder()
        CliRuntime("docker", run=run).network_create("n", {"a": "b"}, internal=True, subnet="172.28.0.0/24")
        self.assertEqual(run.calls[0], ["docker", "network", "create", "--label", "a=b", "--internal", "--subnet", "172.28.0.0/24", "n"])

    def test_exec_marks_input(self):
        """-i is sent only when there is text for the input.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            CliRuntime
            self.assertEqual
        """
        run = Recorder()
        rt = CliRuntime("docker", run=run)
        rt.exec("c", ["echo", "hi"])
        rt.exec("c", ["cat"], stdin="x")
        self.assertEqual(run.calls[0], ["docker", "exec", "c", "echo", "hi"])
        self.assertEqual(run.calls[1][:4], ["docker", "exec", "-i", "c"])

    def test_labels_and_sizes(self):
        """Labels become pairs of words; sizes in the runtime's own notation become bytes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            labels_args
            parse_size
        """
        self.assertEqual(labels_args({"a": "1"}), ["--label", "a=1"])
        self.assertEqual(parse_size("512MiB"), 512 * 1024 ** 2)
        self.assertEqual(parse_size("1.5GiB"), int(1.5 * 1024 ** 3))
        self.assertEqual(parse_size("12kB"), 12000)
        self.assertEqual(parse_size("--"), 0)


class AnswerTests(unittest.TestCase):
    """What it makes of the answers."""

    def test_failures_say_which_command(self):
        """A failed command becomes a JdubError with the last line of the runtime's complaint.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            CliRuntime
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            Result
            self.assertRaises
            ContainerSpec
            self.assertIn
        """
        rt = CliRuntime("docker", run=Recorder([("create", Result(1, "", "line one\nUnable to find image 'x' locally"))]))
        with self.assertRaises(JdubError) as caught:
            rt.create(ContainerSpec(name="c", image="x", network="n"))
        self.assertIn("docker create failed: Unable to find image 'x' locally", str(caught.exception))

    def test_runtime_not_installed_or_not_running(self):
        """The two commonest problems have their own advice.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            CliRuntime
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            Result
            self.assertIn
        """
        with self.assertRaises(JdubError) as caught:
            CliRuntime("docker", run=Recorder([("info", Result(127, "", "not found"))])).info()
        self.assertIn("not installed", str(caught.exception))
        with self.assertRaises(JdubError) as caught:
            CliRuntime("docker", run=Recorder([("info", Result(1, "", "Cannot connect to the Docker daemon"))])).info()
        self.assertIn("start Docker Desktop", str(caught.exception))

    def test_info_docker(self):
        """Docker's JSON becomes the common dict.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            CliRuntime
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            Result
            json.dumps - writes JSON text
            self.assertEqual
        """
        data = {"ServerVersion": "27.3.1", "CgroupVersion": "2", "MemTotal": 8 * 1024 ** 3, "NCPU": 8, "OperatingSystem": "Docker Desktop", "Architecture": "x86_64",
                "SecurityOptions": ["name=seccomp,profile=builtin", "name=cgroupns"]}
        got = CliRuntime("docker", run=Recorder([("info", Result(0, json.dumps(data), ""))])).info()
        self.assertEqual((got["engine"], got["version"], got["cgroup"], got["cpus"], got["rootless"]), ("docker", "27.3.1", "2", 8, False))
        self.assertEqual(got["memory_bytes"], 8 * 1024 ** 3)

    def test_info_podman(self):
        """Podman's JSON has other names for the same things, and says when it is rootless.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            CliRuntime
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            Result
            json.dumps - writes JSON text
            self.assertEqual
        """
        data = {"host": {"cgroupVersion": "v2", "memTotal": 4 * 1024 ** 3, "cpus": 4, "os": "linux", "arch": "amd64", "security": {"rootless": True}}, "version": {"Version": "5.2.0"}}
        got = CliRuntime("podman", run=Recorder([("info", Result(0, json.dumps(data), ""))])).info()
        self.assertEqual((got["engine"], got["version"], got["cgroup"], got["rootless"]), ("podman", "5.2.0", "2", True))

    def test_remove_of_a_missing_container_is_fine(self):
        """Removing what is gone is not an error; any other failure is.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            CliRuntime
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            Result
            self.assertRaises
        """
        CliRuntime("docker", run=Recorder([("rm", Result(1, "", "Error: No such container: c"))])).remove("c")
        with self.assertRaises(JdubError):
            CliRuntime("docker", run=Recorder([("rm", Result(1, "", "permission denied"))])).remove("c")

    def test_inspect_and_containers(self):
        """inspect drops the leading slash of the name; containers lists by label and inspects each.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            Result
            json.dumps - writes JSON text
            CliRuntime
            self.assertEqual
            self.assertIn
            self.assertIsNone
        """
        record = [{"Name": "/c1", "Config": {"Labels": {"io.jdub.cluster": "k"}}}]
        run = Recorder([("inspect --type container", Result(0, json.dumps(record), "")), ("ps -a", Result(0, "c2\nc1\n", ""))])
        rt = CliRuntime("docker", run=run)
        self.assertEqual(rt.inspect("c1")["Name"], "c1")
        self.assertEqual([r["Name"] for r in rt.containers({"io.jdub.cluster": "k"})], ["c1", "c1"])
        self.assertIn("label=io.jdub.cluster=k", run.calls[1])
        self.assertIsNone(CliRuntime("docker", run=Recorder([("inspect", Result(1, "", "No such object"))])).inspect("x"))

    def test_a_label_with_no_value_matches_any_value(self):
        """A label with no value matches any value in a listing.

        An empty value makes the filter ask for the label only, so that a listing finds every cluster's objects; a value asks for exactly it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            filter_args
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            Result
            CliRuntime
            self.assertIn
            self.assertNotIn
        """
        self.assertEqual(filter_args({"a": "1", "b": ""}), ["--filter", "label=a=1", "--filter", "label=b"])
        run = Recorder([("volume ls", Result(0, "v1\nv2\n", ""))])
        rt = CliRuntime("docker", run=run)
        self.assertEqual(rt.containers({"io.jdub.cluster": ""}), [])
        self.assertEqual(rt.volumes({"io.jdub.cluster": "", "io.jdub.managed": "true"}), ["v1", "v2"])
        self.assertIn("label=io.jdub.cluster", run.calls[0])
        self.assertNotIn("label=io.jdub.cluster=", run.calls[0])
        self.assertIn("label=io.jdub.cluster", run.calls[1])
        self.assertIn("label=io.jdub.managed=true", run.calls[1])

    def test_image_digest(self):
        """The digest is the part after @ of the first repository digest.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            CliRuntime
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            Result
            self.assertEqual
        """
        rt = CliRuntime("docker", run=Recorder([("image inspect", Result(0, '["docker.io/rancher/k3s@sha256:abc"]', ""))]))
        self.assertEqual(rt.image_digest("x"), "sha256:abc")
        self.assertEqual(CliRuntime("docker", run=Recorder([("image inspect", Result(0, "[]", ""))])).image_digest("x"), "")

    def test_stats(self):
        """One JSON line each becomes the name, the bytes in use and the processor share.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            json.dumps - writes JSON text
            CliRuntime
            Recorder - Stands in for jdub.proc.run: keeps every command and answers from a list of (words in the command, Result).
            Result
            self.assertEqual
        """
        lines = json.dumps({"Name": "n1", "MemUsage": "512MiB / 7.6GiB", "CPUPerc": "3.50%"}) + "\nnot json\n"
        got = CliRuntime("docker", run=Recorder([("stats", Result(0, lines, ""))])).stats(["n1"])
        self.assertEqual(got, [{"name": "n1", "memory_bytes": 512 * 1024 ** 2, "cpu_percent": 3.5}])
        self.assertEqual(CliRuntime("docker", run=Recorder()).stats([]), [])


class CopyTests(unittest.TestCase):
    """Putting files into a container that has not started."""

    def test_copy_in_sends_a_tar_of_one_file(self):
        """The file goes in as a tar stream to the root of the container, with its mode kept.

        Its folders are in the name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Job - Stands in for a started program with pipes.
            CliRuntime
            self.assertEqual
            tarfile.open - opens a tar archive
            io.BytesIO
        """
        job = Job()
        words = []
        rt = CliRuntime("docker", popen=lambda argv, **kw: (words.append(argv), job)[1], clock=lambda: 1700000000)
        rt.copy_in("c1", "/var/lib/rancher/k3s/agent/images/x.tar.zst", b"payload", mode=0o600)
        self.assertEqual(words[0], ["docker", "cp", "-", "c1:/"])
        with tarfile.open(fileobj=io.BytesIO(job.stdin.data)) as archive:
            member = archive.getmembers()[0]
            self.assertEqual((member.name, member.mode, member.mtime), ("var/lib/rancher/k3s/agent/images/x.tar.zst", 0o600, 1700000000))
            self.assertEqual(archive.extractfile(member).read(), b"payload")

    def test_copy_in_from_a_file_streams_it(self):
        """A large file is read from disk and not held in memory.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tempfile.NamedTemporaryFile
            Job - Stands in for a started program with pipes.
            CliRuntime
            tarfile.open - opens a tar archive
            io.BytesIO
            self.assertEqual
        """
        import tempfile
        with tempfile.NamedTemporaryFile() as handle:
            handle.write(b"x" * 5000)
            handle.flush()
            job = Job()
            CliRuntime("docker", popen=lambda argv, **kw: job).copy_in("c", "/a/b", source=handle.name)
        with tarfile.open(fileobj=io.BytesIO(job.stdin.data)) as archive:
            self.assertEqual(len(archive.extractfile("a/b").read()), 5000)

    def test_copy_in_failure(self):
        """A runtime that refuses the copy gives an error that names the file and the container.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            CliRuntime
            Job - Stands in for a started program with pipes.
            self.assertRaises
            self.assertIn
        """
        rt = CliRuntime("docker", popen=lambda argv, **kw: Job(1, b"no such container"))
        with self.assertRaises(JdubError) as caught:
            rt.copy_in("c9", "/etc/x", b"d")
        self.assertIn("x into c9 failed: no such container", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
