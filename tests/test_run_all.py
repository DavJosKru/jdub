"""The program that runs the test files: each file is started without the variables of the run that starts the program."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import run_all, support

GIVEN = {"CI_OUT": "/run/ci-out", "CI_ROOT": "/run", "CI_HOME": "/run/home", "CI_TEST_JOBS": "2", "PIPELINE_FORGE": "github", "PIPELINE_IMAGES": "true", "PATH": "/bin", "HOME": "/h"}


class CleanEnvironmentTests(unittest.TestCase):
    """What run_all gives a test file to run in."""

    def test_the_variables_of_the_pipeline_run_are_left_out_and_the_rest_is_kept(self):
        """CI_* and PIPELINE_* go, PATH and HOME stay.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            run_all.clean_env - Leave out the variables of a pipeline run, so that a test does not see the run that starts it.
        """
        self.assertEqual(run_all.clean_env(GIVEN), {"PATH": "/bin", "HOME": "/h"})

    def test_a_test_file_is_started_without_them(self):
        """Run_one hands the cleaned environment to the process of the file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.Mock
            mock.patch.dict
            mock.patch
            self.assertEqual
            run_all.run_one - Run one test file in its own process.
            self.assertFalse
        """
        done = mock.Mock(stdout="Ran 3 tests in 0.1s\n\nOK\n", stderr="", returncode=0)
        with mock.patch.dict(os.environ, GIVEN), mock.patch("subprocess.run", return_value=done) as run:
            self.assertEqual(run_all.run_one("tests/test_yamlish.py")[:3], (3, 0, True))
        handed = run.call_args.kwargs["env"]
        self.assertFalse([name for name in handed if name.startswith(("CI_", "PIPELINE_"))], handed)
        self.assertEqual((handed["PATH"], handed["HOME"]), ("/bin", "/h"))

    def test_the_cli_tests_pass_in_the_environment_the_tests_job_hands_over(self):
        """The cli tests pass under the variables the tests job hands over, and write nothing there.

        They pass when run_all is started with CI_OUT, CI_ROOT and CI_HOME set, and leave the folder of the run empty.

        On a forge the tests job hands those three to run_all.py. test_ci_cli runs jdub ci in a folder of its own, wrote its reports into the folder of the run instead and
        failed on GitHub and nowhere else.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            Path - builds a filesystem path
            subprocess.run - runs an outside command and waits
            self.assertEqual
            self.assertIn
        """
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "ci-out"
            out.mkdir()
            env = {**os.environ, "CI_OUT": str(out), "CI_ROOT": str(support.REPO), "CI_HOME": str(Path(tmp) / "home"), "PIPELINE_FORGE": "github"}
            done = subprocess.run([sys.executable, "tests/run_all.py", "test_ci_cli"], cwd=support.REPO, env=env, capture_output=True, text=True, timeout=300)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertIn("ok   tests/test_ci_cli.py", done.stdout)
            self.assertEqual(list(out.iterdir()), [], "nothing was written into the folder of the run")


if __name__ == "__main__":
    unittest.main()
