"""The Nuclei job: it scans a running cluster, and says it did not run when there is nothing to scan."""
import os
import socket
import unittest
from pathlib import Path
from typing import List, Optional, Set, Tuple
from unittest import mock

from tests.test_ci_jobs import Bench
from jdub.ci import e2e, jobs, run


@unittest.skipIf(os.name == "nt", "the fake programs are scripts; the pipeline runs on Linux")
class NucleiTests(unittest.TestCase):
    """The job with a fake Nuclei and listeners that are only a list of ports."""

    def bench(self, **env: str) -> Bench:
        """Make a bench that is removed when the test ends.

        Inputs:
            env: the environment of the job.
        Returns:
            The bench.
        Calls:
            Bench - A repository in a temporary folder, a folder of programs that only write down how they were started, and a context to run the jobs in.
            self.addCleanup
        """
        made = Bench(None, **env)
        self.addCleanup(made.close)
        return made

    def listening(self, *where: Tuple[str, int]) -> List[float]:
        """Make the computer answer on these hosts and ports and on no others.

        Inputs:
            where: the (host, port) pairs that accept a connection.
        Returns:
            A list that gets, for every try, the seconds the job was willing to wait.
        Calls:
            mock.patch
            self.addCleanup
        """
        waits: List[float] = []
        open_ones: Set[Tuple[str, int]] = set(where)

        def listens(host: str, port: int, seconds: float) -> bool:
            """Stand in for a connection.

            Inputs:
                host: the host.
                port: the port.
                seconds: the time the job allows.
            Returns:
                Whether the pair is one of those that answer.
            Calls:
                waits.append
            """
            waits.append(seconds)
            return (host, port) in open_ones

        patch = mock.patch("jdub.ci.tools.listens", side_effect=listens)
        patch.start()
        self.addCleanup(patch.stop)
        return waits

    def ports(self, bench: Bench) -> Tuple[int, int]:
        """Read the first port of the API and the port of the registry from the settings.

        Inputs:
            bench: the bench.
        Returns:
            (the port of the API of the first node, the port of the registry).
        Calls:
            None.
        """
        return bench.lab.cfg.as_int("JDUB_API_PORT", 1, 65535), bench.lab.cfg.as_int("JDUB_REGISTRY_PORT", 1, 65535)

    def templates(self, bench: Bench, name: str = "templates") -> Path:
        """Make a folder that holds one template.

        Inputs:
            bench: the bench.
            name: the folder's name.
        Returns:
            The folder.
        Calls:
            None.
        """
        folder = bench.lab.path / name
        folder.mkdir()
        (folder / "one.yaml").write_text("id: one\n", encoding="utf-8")
        return folder

    def test_the_addresses_are_the_api_of_three_nodes_the_registry_and_the_ones_that_were_added(self):
        """The ports come from the settings of JDUB, so a cluster made with other ports is found where it is.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.ports - Read the first port of the API and the port of the registry from the settings.
            self.assertEqual
            e2e.endpoints - List the addresses that a JDUB cluster publishes on this computer, and the ones the person added.
        """
        bench = self.bench(NUCLEI_TARGETS="https://scan.test:8443 http://other.test")
        api, registry = self.ports(bench)
        self.assertEqual(e2e.endpoints(bench.ctx), [("the API of node 1", f"https://127.0.0.1:{api}"), ("the API of node 2", f"https://127.0.0.1:{api + 1}"),
                                                    ("the API of node 3", f"https://127.0.0.1:{api + 2}"), ("the image registry", f"http://127.0.0.1:{registry}"),
                                                    ("https://scan.test:8443", "https://scan.test:8443"), ("http://other.test", "http://other.test")])

    def test_something_answers_when_it_listens_and_not_when_it_does_not_or_the_address_is_bad(self):
        """A real listener answers and the same port closed does not; a bad address never does.

        A bad address has no host, or a port out of range.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            socket.socket - opens a network socket
            self.assertTrue
            e2e.answers - Say whether something listens at the host and port of an address.
            self.assertFalse
        """
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            port = listener.getsockname()[1]
            self.assertTrue(e2e.answers(f"http://127.0.0.1:{port}", 2.0))
        self.assertFalse(e2e.answers(f"http://127.0.0.1:{port}", 2.0))
        for bad in ("nothing", "http://", "http://127.0.0.1:99999", ""):
            self.assertFalse(e2e.answers(bad, 1.0), bad)

    def test_the_port_of_a_scheme_is_used_when_the_address_has_none(self):
        """https is 443 and http is 80, and the seconds the job allows are passed on.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch
            e2e.answers - Say whether something listens at the host and port of an address.
            self.assertEqual
        """
        with mock.patch("jdub.ci.tools.listens", return_value=True) as listens:
            e2e.answers("https://x.test", 2.5)
            e2e.answers("http://y.test", 1.0)
        self.assertEqual([call.args for call in listens.call_args_list], [("x.test", 443, 2.5), ("y.test", 80, 1.0)])

    def test_when_nothing_answers_it_did_not_run_and_nothing_is_started(self):
        """Exit code 127 is "did not run": there is no cluster, so Nuclei is not started and no report is made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.listening - Make the computer answer on these hosts and ports and on no others.
            self.assertEqual
            e2e.nuclei - Scan what a running JDUB cluster publishes with the templates of Nuclei.
            self.assertTrue
            self.assertFalse
        """
        bench = self.bench()
        self.listening()
        bench.fake("nuclei")
        self.assertEqual(e2e.nuclei(bench.ctx), 127)
        self.assertTrue(any("no JDUB cluster answers on this computer" in line and "Nuclei did not run" in line for line in bench.lines))
        self.assertEqual(bench.asked("nuclei"), [])
        self.assertFalse((bench.ctx.out / "nuclei.jsonl").exists())

    def test_it_scans_the_addresses_that_answer_with_what_the_settings_say(self):
        """Only the addresses that answer are scanned, with the severity, arguments and wait of the settings.

        The addresses are the nodes, the registry and the ones that were added.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.ports - Read the first port of the API and the port of the registry from the settings.
            self.templates - Make a folder that holds one template.
            self.listening - Make the computer answer on these hosts and ports and on no others.
            self.assertEqual
            e2e.nuclei - Scan what a running JDUB cluster publishes with the templates of Nuclei.
            self.assertTrue
        """
        bench = self.bench()
        api, registry = self.ports(bench)
        folder = self.templates(bench)
        bench.ctx.conf.update({"NUCLEI_TEMPLATES_DIR": str(folder), "NUCLEI_SEVERITY": "high,critical", "NUCLEI_ARGS": "-rl 10 -etags dos",
                               "NUCLEI_CONNECT_SECONDS": "0.5", "NUCLEI_TARGETS": "http://t.test:9"})
        waits = self.listening(("127.0.0.1", api + 1), ("127.0.0.1", registry), ("t.test", 9))
        bench.fake("nuclei")
        self.assertEqual(e2e.nuclei(bench.ctx), 0)
        out = bench.ctx.out
        self.assertEqual(bench.asked("nuclei"), [["-l", str(out / "nuclei-targets.txt"), "-t", str(folder), "-s", "high,critical", "-jsonl", "-o", str(out / "nuclei.jsonl"),
                                                  "-silent", "-nc", "-duc", "-ni", "-rl", "10", "-etags", "dos"]])
        self.assertEqual((out / "nuclei-targets.txt").read_text(encoding="utf-8").split(), [f"https://127.0.0.1:{api + 1}", f"http://127.0.0.1:{registry}", "http://t.test:9"])
        self.assertEqual(set(waits), {0.5})
        self.assertTrue(any("the image registry answers at" in line for line in bench.lines))

    def test_a_setting_for_the_wait_that_is_not_a_number_is_three_seconds(self):
        """A mistake in NUCLEI_CONNECT_SECONDS does not stop the job: it waits three seconds for each address.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.listening - Make the computer answer on these hosts and ports and on no others.
            e2e.nuclei - Scan what a running JDUB cluster publishes with the templates of Nuclei.
            self.assertEqual
        """
        bench = self.bench(NUCLEI_CONNECT_SECONDS="soon")
        waits = self.listening()
        e2e.nuclei(bench.ctx)
        self.assertEqual(set(waits), {3.0})

    def test_a_finding_is_in_the_report_and_a_run_that_finds_nothing_leaves_an_empty_file(self):
        """A finding is in the report, and a run that finds nothing leaves an empty file, not none.

        Nuclei writes the file only when it found something, and the gate reads an empty file as "nothing".

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.ports - Read the first port of the API and the port of the registry from the settings.
            self.templates - Make a folder that holds one template.
            self.listening - Make the computer answer on these hosts and ports and on no others.
            self.assertEqual
            e2e.nuclei - Scan what a running JDUB cluster publishes with the templates of Nuclei.
        """
        bench = self.bench()
        api, _ = self.ports(bench)
        bench.ctx.conf["NUCLEI_TEMPLATES_DIR"] = str(self.templates(bench))
        self.listening(("127.0.0.1", api))
        bench.fake("nuclei", after=[("-o", '{"template-id": "kube-anonymous"}\n')])
        self.assertEqual(e2e.nuclei(bench.ctx), 0)
        self.assertEqual((bench.ctx.out / "nuclei.jsonl").read_text(encoding="utf-8"), '{"template-id": "kube-anonymous"}\n')
        bench.fake("nuclei")
        self.assertEqual(e2e.nuclei(bench.ctx), 0)
        self.assertEqual((bench.ctx.out / "nuclei.jsonl").read_text(encoding="utf-8"), "")

    def test_when_nuclei_fails_the_job_fails_and_no_report_is_left_from_an_earlier_run(self):
        """Exit code 1, and the old report is gone, so a failure is never read as the last run's findings.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.ports - Read the first port of the API and the port of the registry from the settings.
            self.templates - Make a folder that holds one template.
            self.listening - Make the computer answer on these hosts and ports and on no others.
            self.assertEqual
            e2e.nuclei - Scan what a running JDUB cluster publishes with the templates of Nuclei.
            self.assertFalse
        """
        bench = self.bench()
        api, _ = self.ports(bench)
        bench.ctx.conf["NUCLEI_TEMPLATES_DIR"] = str(self.templates(bench))
        self.listening(("127.0.0.1", api))
        (bench.ctx.out / "nuclei.jsonl").write_text("old\n", encoding="utf-8")
        bench.fake("nuclei", code=3)
        self.assertEqual(e2e.nuclei(bench.ctx), 1)
        self.assertFalse((bench.ctx.out / "nuclei.jsonl").exists())

    def test_without_nuclei_on_the_path_and_no_leave_to_fetch_it_the_job_did_not_run(self):
        """The line says how to get it, and the exit code is 127.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.ports - Read the first port of the API and the port of the registry from the settings.
            self.listening - Make the computer answer on these hosts and ports and on no others.
            self.assertEqual
            e2e.nuclei - Scan what a running JDUB cluster publishes with the templates of Nuclei.
            self.assertTrue
        """
        bench = self.bench()
        api, _ = self.ports(bench)
        self.listening(("127.0.0.1", api))
        self.assertEqual(e2e.nuclei(bench.ctx), 127)
        self.assertTrue(any("'nuclei' is not installed" in line for line in bench.lines))

    def test_a_folder_of_templates_that_was_named_and_holds_none_is_not_replaced_by_another(self):
        """A named folder with no templates in it means the job did not run, and nothing else is put in place.

        NUCLEI_TEMPLATES_DIR is the person's choice.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.ports - Read the first port of the API and the port of the registry from the settings.
            mock.Mock
            self.listening - Make the computer answer on these hosts and ports and on no others.
            self.assertEqual
            e2e.nuclei - Scan what a running JDUB cluster publishes with the templates of Nuclei.
            self.assertTrue
            self.assertFalse
        """
        bench = self.bench()
        api, _ = self.ports(bench)
        empty = bench.lab.path / "empty"
        empty.mkdir()
        bench.ctx.conf.update({"NUCLEI_TEMPLATES_DIR": str(empty), "CI_AUTO_TOOLS": "true"})
        bench.ctx.install = mock.Mock(return_value=0)
        self.listening(("127.0.0.1", api))
        bench.fake("nuclei")
        self.assertEqual(e2e.nuclei(bench.ctx), 127)
        self.assertTrue(any("NUCLEI_TEMPLATES_DIR" in line and "holds no templates" in line for line in bench.lines))
        self.assertFalse(bench.ctx.install.called)
        self.assertEqual(bench.asked("nuclei"), [])

    def test_the_templates_of_the_lock_file_are_put_in_place_when_the_pipeline_may(self):
        """With no folder named, the tool nuclei-templates is installed into CI_HOME and Nuclei scans with it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.ports - Read the first port of the API and the port of the registry from the settings.
            Path - builds a filesystem path
            self.listening - Make the computer answer on these hosts and ports and on no others.
            self.assertEqual
            e2e.nuclei - Scan what a running JDUB cluster publishes with the templates of Nuclei.
        """
        bench = self.bench()
        api, _ = self.ports(bench)
        data = Path(bench.ctx.env["CI_HOME"]) / "data" / "nuclei-templates"
        bench.ctx.conf["CI_AUTO_TOOLS"] = "true"

        def install(cfg: object, names: List[str], env: object, emit: object) -> int:
            """Stand in for the installer: put one template where the real one would.

            Inputs:
                cfg: the settings.
                names: the tools asked for.
                env: the environment.
                emit: shows a line.
            Returns:
                0.
            Calls:
                data.mkdir
                write_text
            """
            asked.append(names)
            data.mkdir(parents=True)
            (data / "one.yaml").write_text("id: one\n", encoding="utf-8")
            return 0

        asked: List[List[str]] = []
        bench.ctx.install = install
        self.listening(("127.0.0.1", api))
        bench.fake("nuclei")
        self.assertEqual(e2e.nuclei(bench.ctx), 0)
        self.assertEqual(asked, [["nuclei-templates"]])
        self.assertEqual(bench.asked("nuclei")[0][bench.asked("nuclei")[0].index("-t") + 1], str(data))

    def test_templates_that_could_not_be_put_in_place_mean_the_job_did_not_run(self):
        """An installer that leaves nothing, and a pipeline that may not install, both mean 127.

        The line says how to get the templates.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.ports - Read the first port of the API and the port of the registry from the settings.
            self.listening - Make the computer answer on these hosts and ports and on no others.
            mock.Mock
            self.assertEqual
            e2e.nuclei - Scan what a running JDUB cluster publishes with the templates of Nuclei.
            self.assertTrue
            self.assertFalse
        """
        bench = self.bench()
        api, _ = self.ports(bench)
        self.listening(("127.0.0.1", api))
        bench.fake("nuclei")
        bench.ctx.conf["CI_AUTO_TOOLS"] = "true"
        bench.ctx.install = mock.Mock(return_value=127)
        self.assertEqual(e2e.nuclei(bench.ctx), 127)
        self.assertTrue(bench.ctx.install.called)
        bench.ctx.conf["CI_AUTO_TOOLS"] = "false"
        bench.ctx.install = mock.Mock(return_value=0)
        bench.lines.clear()
        self.assertEqual(e2e.nuclei(bench.ctx), 127)
        self.assertFalse(bench.ctx.install.called)
        self.assertTrue(any("Nuclei has no templates, so it did not run" in line for line in bench.lines))
        self.assertEqual(bench.asked("nuclei"), [])

    def test_it_is_a_job_of_the_pipeline_with_its_two_tools(self):
        """The runner has the function, and the tools it installs by default are the program and its templates.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIs
            self.assertEqual
        """
        self.assertIs(run.FUNCTIONS["nuclei"], e2e.nuclei)
        self.assertEqual(jobs.TOOLS["nuclei"], ["nuclei", "nuclei-templates"])


if __name__ == "__main__":
    unittest.main()
