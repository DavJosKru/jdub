# JDUB's pipeline

Decision 8 of the design record says that SAM and JDUB run one pipeline definition, so that a change to the gate reaches both. This page says what JDUB runs of it, how to run it on your own computer, what each job checks, what is off and why, how a forge is set up, and what none of it proves yet.

## Run it here

The same command runs on your computer and on a forge, so a run that failed there is repeated and fixed here.

```
./ci/run.sh pipeline        # every job in the order of the stages, then the gate
./ci/run.sh pipeline --image  # the same, and the scan of the images the release carries (needs Docker and a network)
./ci/run.sh job ruff        # one job, the way a forge runs it
./ci/run.sh list --all      # the jobs, and the ones JDUB does not run, with the reason
./ci/run.sh status          # how the last run went
```

`./ci/run.sh` is `./jdub ci`: one program, `src/jdub/ci`. It needs Python 3.10, Bash and Git. The jobs that need a program fetch it themselves the first time (see Tools below), so a first run on a new computer is slow and the next ones are not.

## What is in the repository

| Path | What it is |
| --- | --- |
| `pipelines/shared/pipeline.env` | SAM's pipeline definition, copied as it is: the stages, the forty-one jobs, each with its mode |
| `pipelines/shared/PINNED` | The SHA-256 of that file |
| `vars/tools.env`, `vars/tools.lock`, `vars/tools-python.lock` | JDUB's own list of the tools that scan, check and sign: what is wanted, and the pinned tag, address and hash of each ([TOOLS.md](TOOLS.md)) |
| `pipelines/definition.yaml` | JDUB's list of the shared jobs: each one `use: true` with its stage, or `use: false` with the reason; and, under `own`, the job that only JDUB runs |
| `vars/ci.env` | The settings of JDUB's own pipeline (listed below) |
| `ci/run.sh` | The entry: it hands every word to `./jdub ci` |
| `ci/rules/jdub.yaml` | Three small rules for Opengrep |
| `.gitleaks.toml` | Gitleaks' settings: its own rules, and nothing left out |
| `.github/workflows/pipeline.yml`, `.gitea/workflows/pipeline.yaml`, `.gitlab-ci.yml` | The files the forges read for this pipeline. They are **generated**: never edit them by hand |
| `.github/workflows/release.yml` | The release workflow of GitHub. It is **written by hand**, is not made by `export` and is not one of the forty-one jobs; it runs this pipeline with `--image`, and [RELEASE.md](RELEASE.md) says what it does |
| `src/jdub/ci/` | The engine: `table.py` reads the two definitions, `tools.py` downloads the tools (the installer itself is `src/jdub/toolbox.py`), `pin.py` writes the lock files, `jobs.py` and `e2e.py` are the fourteen jobs, `neuvector.py` is the job of its own that scans images, `run.py` runs them and judges them, `export.py` writes the forge files, `cli.py` is the command |

SAM's own engine (its `ci` folder) is not copied: it is built for SAM's image and SAM's rules. JDUB has a small engine of its own that reads the same definition: the stages, the order, the modes and the artifacts of the shared file are honoured; the shared file's `command` column, which names SAM's scripts, is not used.

## The jobs that run

Fourteen of the forty-one jobs, and one job of JDUB's own that runs only when a run asks for images ([The scan of the images](#the-scan-of-the-images)). A job in the mode `gate` stops the run when it fails; a job in the mode `report` only warns.

| Job | Stage | Mode | Tool | What it checks |
| --- | --- | --- | --- | --- |
| `definition` | `.pre` | gate | | The shared files match their pin, every shared job is accounted for in `pipelines/definition.yaml`, and the three forge files are what the definition makes |
| `code-rules` | compliance-check | gate | | The size and comment rules of the code (`scripts/codecheck.py`), then every check of `jdub lint` |
| `yamllint` | compliance-check | report | yamllint | The YAML files |
| `checkov` | compliance-check | report | Checkov | The OpenTofu modules and the workflow files, for insecure settings (`ci-out/checkov.sarif`) |
| `sbom-source` | compliance-check | report | Syft | The bill of materials of the source: the packages it declares, in CycloneDX and SPDX |
| `tests` | unit-test | gate | | Every test file of `tests/run_all.py`, two at a time |
| `shell-syntax` | unit-test | gate | | `bash -n` on every shell script |
| `shellcheck` | unit-test | gate | ShellCheck | The shell scripts, at the level `SHELLCHECK_SEVERITY` says |
| `ruff` | unit-test | gate | Ruff | Mistakes that stop code from running, and Ruff's security rules (`S`), which stand where Bandit stood (`ci-out/ruff.json`) |
| `gitleaks` | sca | gate | Gitleaks | Secrets in the whole history, or in the files when the folder has no history (`ci-out/gitleaks.json`) |
| `opengrep` | sca | report | Opengrep | The three rules of `ci/rules/jdub.yaml`: a download piped into a shell, a switched-off certificate check, a file made writable by everyone |
| `grype-source` | sca | report | Grype | Known vulnerabilities in the packages that `sbom-source` listed |
| `nuclei` | e2e | report | Nuclei | What a running JDUB cluster publishes (the API of its nodes and its image registry), scanned with the templates that the lock file pins (`ci-out/nuclei.jsonl`). It ends as `did not run` when nothing answers, which is always the case on a forge, because no cluster is made there |
| `gate` | gate | gate | | How each of the others ended (see The gate) |

The tools are the ones you chose on 3 Dec 2026, one for each job. You dropped Semgrep, TruffleHog, Bandit, ZAP, OSV-Scanner, kube-linter and SAM's NeuVector scan job, and kept Grype, Syft, ClamAV, OpenSCAP, hadolint, ShellCheck, yamllint, kubeconform, Cosign, Checkov and Conftest, with Opengrep, Gitleaks, Ruff's security rules and Nuclei added. On 9 and 10 Dec 2026 you asked for the container that is built to be scanned by NeuVector as well, so NeuVector's scanner is back in SAM's pipeline (its job `neuvector-scan`, run through `jdub ci scan`, the one place where two tools read the same image) and stays in JDUB's own job `neuvector`. The apps page and the standards page say the same, and `jdub lint standards` fails when an app on them names a job that the pinned pipeline does not have.

## The scan of the images

`neuvector` is the one job that is JDUB's own: SAM's pipeline does not have it, so it is not in `pipelines/shared/pipeline.env`. `pipelines/definition.yaml` lists it under `own` with its stage (`scan-image`), its mode (`report`), `when: image` and the reason. It runs only when a run asks for images (`./ci/run.sh pipeline --image`, `./ci/run.sh job neuvector --image`, or `PIPELINE_IMAGES=true`), because it needs Docker and a network. A plain `./ci/run.sh pipeline` on your own computer leaves it out. The three forge files list it, so it is in every run of the pipeline on a forge and can be seen there. **A push to `main` asks for it**, and so does a run started by hand with the box `image` ticked (the box is ticked from the start; on GitLab, a pipeline started with the variable `PIPELINE_IMAGES` set to `true`). A pull request or a merge request skips it. On GitHub and Gitea the condition of the job and the `PIPELINE_IMAGES` of the workflow are the same expression, so the gate expects the scan exactly when the job runs; on GitLab a rule of the pipeline sets `PIPELINE_IMAGES` to `true` on `main`. The repository variable `CI_SCAN_IMAGES` set to `false` (on GitLab, the CI/CD variable of that name) takes the scan off pushes to `main`, for a runner with no Docker or no network, or while the scan is being fixed. A push that runs it takes up to 120 minutes. No job that always runs waits for it, because a forge skips a job whose predecessor was skipped; the gate does wait for it. The release workflow has a job `neuvector` of its own, beside `judge`, and the jobs that build the seed and the tools wait for both, so a scan of the images comes before every release.

It scans what JDUB's seed ships and nothing else: the images that `bundles/lock.json` pins (k3s, the registry, the object store and CoreDNS), each pulled by its digest when the lock pins one, and the system images that k3s brings in its air-gap archive (`k3s-airgap-images-ARCH.tar.zst`, which the job downloads once, checks against the SHA-256 the lock pins, unpacks with `zstd` and loads into Docker). The steps:

1. It makes the scanner available: `NEUVECTOR_SCANNER_IMAGE` (`docker.io/neuvector/scanner:latest`, Apache-2.0), pulled, or loaded from the file `NEUVECTOR_SCANNER_ARCHIVE` names on a computer with no internet. The image holds the CVE database, so a fresh pull is a fresh database; the job records the image id and the date of the image it used.
2. It starts the registry of the seed (the registry image the lock pins) on a Docker network of its own, pushes each image to it and runs the scanner against it in its on-demand mode (`SCANNER_ON_DEMAND`, `SCANNER_REGISTRY`, `SCANNER_REPOSITORY`, `SCANNER_TAG`), which is how the scanner reads an image. The scanner is never given the Docker socket.
3. It reads the `scan_result.json` that the scanner leaves for each image. A scan that left nothing, left something that is not a report, or wrote an `error_message` (the scanner exits 0 then) is a failed scan, so a scan that did not finish never passes for a clean one.
4. It writes `ci-out/neuvector.json` (each image, how it was had, the counts by severity, how many findings have a fix, and the scanner and its database) and keeps the scanner's own report of each image in `ci-out/neuvector/`. It then removes what it started (the registry, the network, the names it gave the images), also when it failed.

It returns 0 when every image was scanned, 1 when an image could not be had or its scan did not finish, and 127 (`did not run`) when Docker is not on the computer or does not answer, or the scanner's image cannot be had.

`jdub ci scan IMAGE...` scans images that Docker already has, with the same steps and the same code: the scanner (step 1), the registry of the scan, started from the registry image the lock pins (step 2), the report of each image (steps 3 and 4). It takes the names as Docker knows them (`docker images`), so it is what SAM's pipeline calls for the image it has just built. `ci-out/neuvector.json` says that the images were named on the command line, and `CI_OUT` says where the reports go (a pipeline of another project sets it to its own folder; SAM's does). The return is the same: 0 when every image was scanned, 1 when an image is not in Docker or its scan did not finish, and 127 when Docker is not there or does not answer, or the scanner cannot be had; with no image it says how to ask. What is found is listed and kept, not judged: the gate of the pipeline that built the image says which findings stop a release.

It is in the mode `report` in a rehearsal. A tagged run of the release workflow sets `PIPELINE_MODE_NEUVECTOR=gate`, so no tag is released unless every image of the seed was scanned. **It does not judge what was found:** a critical finding is listed and kept, and stops nothing. What blocks a release, and what is accepted and why, is decision 13 and milestone M8, like the rest of the gate.

SAM has a job for the same scanner under another name: `neuvector-scan` in SAM's pipeline scans the image SAM builds and calls `jdub ci scan`, which is this code pointed at an image that Docker has instead of the images of the seed. It is in `pipelines/shared/pipeline.env` because it is SAM's job, and `pipelines/definition.yaml` lists it as `use: false` here, because JDUB builds no image. SAM took its first NeuVector job out on 4 Dec 2026: the scanner gives up after twenty minutes, a limit built into it that no setting changes, and SAM's image is about 8 GB, so exporting it through Docker alone took fourteen of them (the run of 1 Dec 2026 ended with `context deadline exceeded`). The scan through the registry of the scan does not export the image that way, which is why the job is back, but nobody has run it on SAM's image yet (see What this does not prove). A scan that does reach the limit fails with that message and names the twenty minutes, and it is never read as a clean image. SAM's pipeline finds this JDUB at the commit `CI_JDUB_COMMIT` of its `vars/ci.env` names, so the job does not run there (status 127) until that commit has the command.

## What is off, and why

The other twenty-seven jobs are `use: false` in `pipelines/definition.yaml`, each with its reason, and `./ci/run.sh list --all` prints them. They fall in four groups:

- **Images.** JDUB builds no image, so the jobs that build one, scan one, harden one or publish one are off. The images in its seed are other projects', and the job of its own that scans those is `neuvector` (above). What is found in them is not judged yet: the release gate of milestone M8 is meant to do that, and to check them for hardening and the STIG as well (the gate of today judges how the jobs ended, see below). The release workflow (`.github/workflows/release.yml`, described in [RELEASE.md](RELEASE.md)) makes the program, the seed and the installer.
- **SAM's own.** SAM's retry rules, decision records, commit messages, list of forbidden words, tool lock for its image, terminal tests and the check of its pinned downloads are SAM's. JDUB's counterparts are the checks of `jdub lint`, which `code-rules` runs, and the acceptance run (`jdub accept`).
- **Nothing to check yet.** `kubeconform` and `conftest` wait for the charts (milestones M2 to M5).
- **Later.** `evidence` needs the findings policy of decision 13 (milestone M8). `fix` and `issues` are off in the shared pipeline too.

A job SAM adds to the shared file is not silently skipped: `jdub lint pin` fails until `pipelines/definition.yaml` says `use: true` or gives a reason.

## Modes, exit codes and results

A job's mode comes from the shared file (for the job of JDUB's own, from `pipelines/definition.yaml`). One run can change it with an environment variable, `PIPELINE_MODE_JOB` or `SCANNER_JOB` (the name in capitals, dashes as underscores), set to `gate`, `report` or `off`: `PIPELINE_MODE_RUFF=report ./ci/run.sh pipeline`. A job that is off does not run and is not judged.

| What the job did | Its result | Exit code in mode gate | Exit code in mode report |
| --- | --- | --- | --- |
| Passed | `passed` | 0 | 0 |
| Found problems | `failed` (gate) or `warning` (report) | 1 | 2 |
| Could not run: a tool is missing, or Grype has no database | `did not run` | 1 | 0 |

The forge files let a report job end with 2 without failing its step (`|| test "$?" = 2` in the workflows, `allow_failure: exit_codes: 2` in GitLab), so a warning never stops the run and the gate decides.

A run writes, below `CI_OUT` (`ci-out`):

| File | What it holds |
| --- | --- |
| `pipeline/NAME.json` | How the job ended: `job`, `stage`, `mode`, `status`, `exit`, `raw` (what the job returned), `seconds`, `started` and `log` |
| `logs/NAME.log` | What the job said |
| `gate.json`, `gate.md` | The verdict of the gate |
| `ruff.json`, `gitleaks.json`, `opengrep.json`, `checkov.sarif`, `sbom-source.cdx.json`, `sbom-source.spdx.json`, `grype-source.json`, `nuclei.jsonl` | The reports of the tools |
| `neuvector.json`, `neuvector/` | In a run that asks for images only (`--image`, a push to `main`, a run by hand with the box ticked): what the scan of the images found, and the scanner's own report of each image |

`./ci/run.sh pipeline` starts by removing the results, logs, verdict and declared reports of the jobs it is about to run, so the gate can never judge an earlier run. When a gate job fails, the other jobs of its stage still run, the later stages do not start (the run says so), and the gate always runs.

## The gate

The gate passes when every job that gates passed. It lists as a **warning** each report job that did not pass or did not run, and each report that a passed job should have left and did not (a file marked `?` in the shared file may be missing). It fails when a gate job failed, did not run, or left no result.

It judges **how the jobs ended, not what the scanners found.** A Grype run that finds a critical vulnerability and exits 0 passes the gate today. The policy for findings, with the justifications and the evidence folder, is decision 13 and milestone M8; `gate.md` says so on its last line, so nobody reads a pass as more than it is.

## Tools

The jobs run the programs that JDUB's own lock files name: `vars/tools.lock` has a tag, a URL and a SHA-256 for each program, and `vars/tools-python.lock` has the Python tools. They are JDUB's and a release carries them, so a customer gets the same programs by the same hashes ([TOOLS.md](TOOLS.md)); `./ci/run.sh pin` takes newer versions and rewrites the lock files. The first time a job needs one it is fetched into `CI_HOME` (by default `jdub-ci` in your cache folder, so `~/.cache/jdub-ci`), the download is checked against the hash and refused if it differs, and the next run finds it there. Set `CI_AUTO_TOOLS=false` to stop the jobs fetching anything: a job then says which tool to install and ends as `did not run`. `./ci/run.sh tools` fetches them all at once, or only the ones you name.

Two things you should know:

- The programs are built for **Linux on x86-64** (the machines of the forges, and WSL 2 on Windows). On another computer `./ci/run.sh tools` says so and ends with 127; run the jobs on a forge or in WSL 2, or put the tools on your path yourself and the jobs use them.
- The Python tools (yamllint, Ruff, Checkov) are pinned by **version**, not by hash, and what they depend on is whatever pip finds on the day. The programs are held tighter than the Python tools. A hash for each is the fix, and it is not done: the tools file of a release records the hash of each wheel on the day it was gathered and holds a customer to it, and a runner is not covered.

Checkov is large, so it gets an environment of its own and is made only when a job asks for it (`ON_DEMAND` in `src/jdub/toolbox.py`).

The scanner of NeuVector is not in these lock files: it is a container image, which the `neuvector` job pulls, so the job needs Docker and not the tools folder. It is named by tag (`latest`) and not by digest on purpose: the CVE database is inside the image, and a pinned digest would be an old database. The job writes the id and the date of the image it ran into `ci-out/neuvector.json`, so a result can be tied to the scanner and database that made it.

The network is used here and nowhere else in the pipeline, apart from the `neuvector` job, which has Docker pull the images and fetches the k3s archive with `seed.download`. `jdub lint airgap` allows `src/jdub/ci/tools.py` to import network modules for this, as it allows `src/jdub/seed.py` for `seed build`; `src/jdub/ci/neuvector.py` imports none. A release leaves `src/jdub/ci` out of the program it ships (`RELEASE_EXCLUDE` in `vars/release.env`), so that the product never downloads a tool, and a test checks that the carried program passes its own lint without it.

## On a forge

`./ci/run.sh export` writes the three files from the definition, and `./ci/run.sh export --check` says whether they are up to date. A test fails when a committed file differs from what the definition makes, so a change to the definition is committed together with its export.

Each pipeline job is one forge job: it checks the code out, runs `bash ci/run.sh job NAME` and keeps `ci-out` as the artifact `job-NAME`, whatever happened. A job waits for every job of the stages before its own. The gate job runs even when one of them failed (`if: ${{ !cancelled() }}`), downloads every `job-*` artifact into one `ci-out` and judges them. The workflows ask for read access to the repository and nothing else, use no secret, and name every action by its full commit with the release in a comment (`actions/checkout`, `actions/upload-artifact` and `actions/download-artifact`). Gitleaks alone gets the full history.

| Forge | Set-up |
| --- | --- |
| GitHub Actions | Nothing: the jobs run on `ubuntu-latest`. To use a runner of your own, set the repository variable `CI_RUNNER` to a JSON list of labels, for example `["self-hosted","linux","x64"]` (the square brackets may be left out for one label). The repository variable `CI_SCAN_IMAGES` set to `false` leaves the scan of the images out of pushes |
| Gitea Actions | The same file with its own note. The runner must carry the label `ubuntu-latest`, or `CI_RUNNER` names yours. Gitea has to be able to fetch the three actions from the place its `DEFAULT_ACTIONS_URL` setting names |
| GitLab CI | A runner tagged `jdub` (`CI_GITLAB_TAGS` in `vars/ci.env`), with Bash, Git and Python 3 with `venv` on it. A shell-executor runner on a machine of yours works |

## Settings

`vars/ci.env`, one line each, and an environment variable of the same name changes a line for one run. `CI_HOME`, where the tools are kept, is not a line of the file: set it in the environment to keep them somewhere other than your cache folder.

| Setting | What it does |
| --- | --- |
| `CI_OUT` | The folder of the reports, results and logs (`ci-out`; never committed) |
| `CI_AUTO_TOOLS` | `true`: a job fetches the tool it needs. `false`: it says what to install |
| `CI_GITLAB_TAGS` | The tag of the GitLab runners |
| `CI_TEST_JOBS`, `CI_TEST_FILTER` | How many test files run at once, and only the files whose name holds one of these words |
| `SHELLCHECK_SEVERITY` | The level at which ShellCheck fails a job: `error`, `warning`, `info` or `style` |
| `RUFF_SELECT`, `RUFF_IGNORE`, `RUFF_PER_FILE_IGNORES`, `RUFF_EXCLUDE` | Ruff's rules, the ones left out (each is a pattern JDUB uses on purpose), the files that have other rules, and the paths it skips |
| `CHECKOV_FRAMEWORKS`, `CHECKOV_SKIP` | The kinds of files Checkov reads, and the paths it skips |
| `OPENGREP_OWN_RULES`, `OPENGREP_RULES`, `OPENGREP_EXCLUDE` | The folders of rules of ours, more rules, and the paths it skips |
| `SBOM_SOURCE_EXCLUDE` | The paths Syft leaves out |
| `NEUVECTOR_SCANNER_IMAGE`, `NEUVECTOR_SCANNER_ARCHIVE`, `NEUVECTOR_SYSTEM_IMAGES` | The scanner's image (`docker.io/neuvector/scanner:latest`), a saved copy of it that a computer with no internet loads (empty: pull it), and `false` to leave out the system images of k3s and scan only the images of the lock (`true`) |
| `NUCLEI_TARGETS`, `NUCLEI_SEVERITY`, `NUCLEI_ARGS`, `NUCLEI_TEMPLATES_DIR`, `NUCLEI_CONNECT_SECONDS` | The addresses to scan besides the ones a JDUB cluster publishes, the severities, the arguments (which leave out the templates that attack or flood a server), a folder of templates of your own (empty: the pinned ones), and the seconds to wait for an address to answer |

## Adding a job

1. Write its function in `src/jdub/ci/jobs.py`, or in `src/jdub/ci/e2e.py` when it scans a running cluster (it takes the context and returns 0 passed, 127 could not run, anything else problems), add it to `JOBS`, and name its tools in `TOOLS` of `jobs.py`. A tool that is not in `vars/tools.env` goes there first, then `./ci/run.sh pin NAME`.
2. Set it to `use: true` in `pipelines/definition.yaml`.
3. Run `./ci/run.sh export` and commit the three files with the change.
4. Add a test in `tests/test_ci_jobs.py`. Its fake programs record how they were started, so the test can check the arguments without the real tool.

A job that only JDUB runs, such as the scan of the images, goes under `own` in `pipelines/definition.yaml` instead: its stage (one of the shared stages), its mode, `when: image` when it needs Docker and a network, the files it leaves in `ci-out`, and why it is JDUB's. Its function goes into `JOBS` of its own module, which `run.py` lists, and `./jdub lint pin` checks the entry.

## Taking a newer pipeline from SAM

1. Copy SAM's new `pipeline.env` over the file in `pipelines/shared/`. The tools are not SAM's to give any more: JDUB owns them (`vars/tools.lock`).
2. Add any new job to `pipelines/definition.yaml`.
3. Run `python3 scripts/pin_pipeline.py` and read the difference in Git before committing it.
4. Run `./ci/run.sh export` and `./jdub lint pin`.

## What this does not prove

- **Little of this has run on a real forge.** The three files parse and pass yamllint (checked again on 10 Dec 2026 with the version and the settings of the job) and Checkov, and every job except the Grype scan, the Nuclei scan and the NeuVector scan has run for real through `./ci/run.sh` (on 5 Dec 2026, with the versions that `./ci/run.sh pin` had taken that day; the `tests` job was run as its test files, in batches). On 10 Dec 2026 the `tests` job ran on GitHub for the first time that anyone has told me of: every test file passed except `test_ci_cli`, which failed there and nowhere else, because the job hands its own `CI_OUT`, `CI_ROOT` and `CI_HOME` to the tests and a test that runs `jdub ci` in a folder of its own wrote its reports into the folder of the run. `tests/run_all.py` now starts each test file without the variables of the run (`tests/test_run_all.py` holds that). The results of the other jobs of that run were not looked at, no workflow has run on Gitea or GitLab, and the release workflow has not run anywhere. What is untested is exactly what only a forge does: the artifacts of the jobs reaching the gate, the `exit_codes` rule of GitLab, the skipped job and the box of the manual run, and whether a Gitea of your version supports the artifact actions that are pinned.
- **Grype has not scanned anything yet.** Where it was built, the database server could not be reached, so the job ends as `did not run`. Grype fetches its database itself, so on a computer with a network it should run; what it finds has not been seen.
- **The gate does not judge findings** (above).
- **The scan of the images has never run against Docker or the real scanner.** There is no Docker on the computer it was written on. Its tests use a Docker that is a script, which records what it was asked and writes the reports a scan would leave: they prove the job's order of commands, how it reads the file, when it fails and that it cleans up, not that NeuVector's scanner reads an image from the registry this way on your computer. The shape of `scan_result.json` is the one SAM's earlier job read on its runner (`report.vulnerabilities`, each with `name`, `severity`, `package_name`, `package_version`, `fixed_version`); a report that holds no list of vulnerabilities is counted as none, and nobody has seen the scanner write that for a clean image. The k3s archive has not been unpacked and loaded for real. The lock pins the hash of the k3s archive for amd64 only, so an arm64 run fails that part with a message that says so. Docker Hub can refuse an anonymous run that pulls many images. Only Docker is tried, not Podman. The same holds for `jdub ci scan`, which SAM's pipeline calls: it has run only against the same Docker that is a script, and whether the scanner reads SAM's image of about 8 GB from the registry of the scan in less than twenty minutes is not known; it also needs disk for the image twice, in Docker and in the registry.
- **Nuclei has not scanned a cluster that JDUB made.** The job ran with the real program against stand-in listeners and with the templates for Kubernetes, containers and registries; the whole set of templates was not run to its end. On a forge the job always ends as `did not run`, and the release workflow does not run it yet.
- **Nine OpenTofu tests are skipped on a forge.** `tests/test_iac.py` needs `tofu` and `terragrunt`, which the lock files do not carry. On a computer that has them they run: the header of `tests/test_iac.py` lists the three environment variables that name the two programs and a file of OpenTofu settings.
- **The Python tools are not pinned by hash** (above).
- **The release proof is not part of this pipeline.** Building the seed, signing the release and trying the installer on a clean runner is `.github/workflows/release.yml`. It is built, and tried here only against stand-ins; [RELEASE.md](RELEASE.md) says what was and was not tried.
