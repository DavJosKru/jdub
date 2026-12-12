"""Run every test file one after the other and report which passed, failed or were skipped.

    python3 tests/run_all.py            all of them
    python3 tests/run_all.py lifecycle  the files whose name contains the word
    python3 tests/run_all.py -j 4       four files at a time (each file is its own process and uses its own folders)
    python3 -m unittest tests.test_cli  one file, with its own output
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FILES = [
    "tests/test_yamlish.py",
    "tests/test_schema.py",
    "tests/test_settings.py",
    "tests/test_config.py",
    "tests/test_iac.py",
    "tests/test_runtime.py",
    "tests/test_runtime_process.py",
    "tests/test_runtime_fake.py",
    "tests/test_nodes.py",
    "tests/test_cluster.py",
    "tests/test_ops.py",
    "tests/test_seed.py",
    "tests/test_lifecycle.py",
    "tests/test_lifecycle_names.py",
    "tests/test_status_measure.py",
    "tests/test_clusters.py",
    "tests/test_accept.py",
    "tests/test_cli.py",
    "tests/test_lint.py",
    "tests/test_standards.py",
    "tests/test_standards_scripts.py",
    "tests/test_standards_pages.py",
    "tests/test_sam_contract.py",
    "tests/test_probe.py",
    "tests/test_fleet.py",
    "tests/test_fleet_mistakes.py",
    "tests/test_fleet_changes.py",
    "tests/test_fleet_render.py",
    "tests/test_fleet_walls.py",
    "tests/test_fleet_parts.py",
    "tests/test_ci_table.py",
    "tests/test_ci_tools.py",
    "tests/test_host_programs.py",
    "tests/test_ci_pin.py",
    "tests/test_ci_e2e.py",
    "tests/test_ci_neuvector.py",
    "tests/test_ci_neuvector_legs.py",
    "tests/test_ci_image.py",
    "tests/test_ci_layers.py",
    "tests/test_ci_image_rules.py",
    "tests/test_ci_image_checks.py",
    "tests/test_toolbox.py",
    "tests/test_toolbox_release.py",
    "tests/test_ci_jobs.py",
    "tests/test_ci_run.py",
    "tests/test_ci_export.py",
    "tests/test_ci_cli.py",
    "tests/test_release.py",
    "tests/test_release_check.py",
    "tests/test_release_sign.py",
    "tests/test_release_setup.py",
    "tests/test_release_cli.py",
    "tests/test_release_publish.py",
    "tests/test_release_tools.py",
    "tests/test_release_workflow.py",
    "tests/test_release_program.py",
    "tests/test_run_all.py",
    "tests/test_repo_rules.py",
    "tests/test_docs.py",
]


def clean_env(env: dict) -> dict:
    """Leave out the variables of a pipeline run, so that a test does not see the run that starts it.

    Inputs:
        env: an environment, as os.environ gives it.
    Returns:
        A copy without the names that start with CI_ or PIPELINE_. The tests job of a pipeline hands CI_OUT, CI_ROOT and CI_HOME to the program it runs, and a test
        that runs jdub ci in a folder of its own would then write its reports into the folder of the run and not find them.
    Calls:
        None.
    """
    return {name: value for name, value in env.items() if not name.startswith(("CI_", "PIPELINE_"))}


def run_one(name: str) -> tuple:
    """Run one test file in its own process.

    Inputs:
        name: the file, from the repository folder.
    Returns:
        (tests run, tests skipped, whether it passed, the output).
    Calls:
        subprocess.run - runs an outside command and waits
        clean_env - Leave out the variables of a pipeline run, so that a test does not see the run that starts it.
        re.search - finds a pattern in text
    """
    module = name[:-3].replace("/", ".")
    done = subprocess.run([sys.executable, "-m", "unittest", module], cwd=REPO, capture_output=True, text=True, timeout=900, env=clean_env(os.environ))
    text = done.stdout + done.stderr
    ran = re.search(r"Ran (\d+) test", text)
    skipped = re.search(r"skipped=(\d+)", text)
    return (int(ran.group(1)) if ran else 0, int(skipped.group(1)) if skipped else 0, done.returncode == 0 and bool(ran), text)


def split_jobs(words: list) -> tuple:
    """Take the option that says how many files run at once out of the words.

    Inputs:
        words: the words after the script's name.
    Returns:
        (how many files at once, the other words). -j N or --jobs N; without it one at a time.
    Calls:
        None.
    """
    rest, jobs, skip = [], 1, False
    for number, word in enumerate(words):
        if skip:
            skip = False
        elif word in ("-j", "--jobs") and number + 1 < len(words) and words[number + 1].isdigit():
            jobs, skip = max(1, int(words[number + 1])), True
        else:
            rest.append(word)
    return jobs, rest


def main(words: list) -> int:
    """Run the files that fit the words, and print one line for each and a total.

    Inputs:
        words: parts of file names (none: all files), and -j N for how many run at once.
    Returns:
        0 when every file passed, else 1. The output of a file that failed is shown.
    Calls:
        split_jobs - Take the option that says how many files run at once out of the words.
        ThreadPoolExecutor - runs functions at the same time
    """
    jobs, words = split_jobs(words)
    chosen = [f for f in FILES if not words or any(w in f for w in words)]
    total, bad = 0, []
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for name, (ran, skipped, ok, text) in zip(chosen, pool.map(run_one, chosen)):
            total += ran
            print(f"{'ok  ' if ok else 'FAIL'} {name}: {ran} test(s)" + (f", {skipped} skipped" if skipped else ""), flush=True)
            if not ok:
                bad.append(name)
                print(text)
    print(f"{total} tests in {len(chosen)} files: " + ("all passed" if not bad else f"{len(bad)} file(s) failed: {', '.join(bad)}"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
