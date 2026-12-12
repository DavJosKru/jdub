# The tools that scan, check and sign

This page is for the people who build JDUB. It says which programs scan, check and sign JDUB, where the one list of them is, how a newer version is taken, how a program gets onto a computer, what a person who installs JDUB gets of them, and what is not built yet. The reason is decision 35 of [the design record](EVALUATION.md); [PIPELINES.md](PIPELINES.md) says which job runs which tool, and [RELEASE.md](RELEASE.md) says what a release carries.

## One list, and the same programs everywhere

JDUB owns one list of these programs. Its own pipeline runs them, a release carries them (the tools file), and a person who installs JDUB gets the same programs by the same hashes, so the computer that tests JDUB and the computer that runs it do not trust different tools. SAM keeps no list of its own for the scanners it installs: its runner has these programs installed by JDUB, from the commit of JDUB that SAM pins, and its editor scan and its pipeline find the scanners in the tools folder that JDUB fills (see What is not built yet for what SAM's image still builds itself).

| Path | What it is | In the program a release ships |
| --- | --- | --- |
| `vars/tools.env` | What is wanted: one line for each tool, with `latest` or an exact tag. **You edit this file** | yes |
| `vars/tools.lock` | The programs: tag, address, SHA-256 and the path inside the download, one line each. **Written by `jdub ci pin`, never by hand** | yes |
| `vars/tools-python.lock` | The Python tools, each pinned to a version. Written by `jdub ci pin` | yes |
| `vars/host-programs.env` | The programs of the system that the jobs and the release start and that JDUB does not download (see The programs that the system holds). **You edit this file** | yes |
| `src/jdub/toolbox.py` | The one installer, and the command `jdub tools`. It checks every download against its hash and has no network of its own | yes |
| `src/jdub/ci/tools.py` | The only code that downloads a program (and the check that something listens at an address, for the Nuclei job) | no |
| `src/jdub/ci/pin.py` | `jdub ci pin`: looks up the newest releases, downloads each to record its hash and writes the two lock files | no |

A release leaves out `src/jdub/ci` (`RELEASE_EXCLUDE` in `vars/release.env`), so the product never downloads a tool. `jdub lint airgap` allows only `src/jdub/seed.py` and `src/jdub/ci/tools.py` to import a network module.

## The tools

The versions are in the lock files and `./jdub tools list` prints them, so this page does not repeat them.

| Tool | What it is for | Job that runs it |
| --- | --- | --- |
| Gitleaks | Secrets in the files and the history, and in the files of JDUB's own image | `gitleaks`, `image-secrets` |
| Opengrep | Code patterns: the three rules of `ci/rules/jdub.yaml` | `opengrep` |
| Ruff | Python mistakes and its security rules (`S`), which stand where Bandit stood | `ruff` |
| ShellCheck | Shell scripts | `shellcheck` |
| yamllint | YAML files | `yamllint` |
| Checkov | OpenTofu modules and workflow files | `checkov` (own environment, made only when asked for) |
| Syft | The bill of materials of the source, and of JDUB's own image | `sbom-source`, `sbom` |
| Grype | Known vulnerabilities in the packages Syft listed, and in JDUB's own image | `grype-source`, `grype` |
| Nuclei, and `nuclei-templates` | What a running cluster publishes, scanned with the templates. The templates are a folder of data pinned by hash like a program | `nuclei` |
| Cosign | Signs and checks a release | `jdub release sign` and the release workflow |
| hadolint, Kubeconform, Conftest, the SCAP content (`ssg-rhel9`) | Dockerfiles, Kubernetes manifests, policies in Rego, and the content OpenSCAP checks an image against | None yet: JDUB has one recipe for an image (`image/Containerfile`) and no manifest or policy, and the jobs for hadolint and for OpenSCAP on that image are not written (PIPELINES.md says why each is off) |
| PyYAML | What Checkov reads YAML with | with Checkov |

The tools are the ones chosen on 3 Dec 2026. Semgrep, TruffleHog, Bandit, ZAP, OSV-Scanner, kube-linter and SAM's NeuVector scan job are out and are in no lock file. ClamAV and OpenSCAP are kept in the standards and are in no lock file today: they check images, and the jobs that would run them on JDUB's own image are not written yet. The two checks of what is in an image, `image-hardening` and `image-unauthorized`, are not on the list: they are JDUB's own code, which reads the archive of the image, so they need no program ([PIPELINES.md](PIPELINES.md), The image of JDUB). NeuVector's scanner is back for JDUB's own scan of the images in its seed (9 Dec 2026; one job for each image since 11 Dec 2026) and of JDUB's own image (the job `neuvector-scan`, 11 Dec 2026), and it is in no lock file either: it is a container image that the jobs pull, so it needs Docker and not this folder ([PIPELINES.md](PIPELINES.md), The scan of the images and The image of JDUB).

## Taking a newer version

```
./jdub ci pin              # every tool: the newest release, and the hash of what its address serves now
./jdub ci pin nuclei       # one tool; the others keep their locked line
```

A tool whose line in `vars/tools.env` says `latest` is looked up: for a program, the release that GitHub names as the latest of its repository; for a Python tool, the newest version on PyPI that Python 3.10 can run. A line with an exact tag holds the tool where it is, which is how to roll one back: type the tag, run `jdub ci pin NAME`, commit both lock files. Each download is tried three times, its SHA-256 is recorded, and the lock files are written together or not at all: when one tool cannot be resolved nothing is written and the message names it.

**What this trusts.** The hash is of what the address served when you ran the command (trust on first use). Nothing here checks the checksum file or the signature that a tool's own release may carry. Every later install, on a runner or at a customer, is checked against that hash and refused when it differs. A newer version is a change to read in Git before it is committed, and the pipeline run that follows is the test of it.

## How a program gets onto a computer

`toolbox.install` puts a tool in the tools folder (`CI_HOME`; by default `jdub-ci` in your cache folder). It is given a function that gets a file, and that is the only difference between a runner and a customer:

| Where | The function | The network |
| --- | --- | --- |
| A computer that builds JDUB | `jdub.ci.tools.fetch`: downloads the address of the lock file | yes: this is the one use of it in the pipeline |
| The image of JDUB | The same function: the last step of `image/Containerfile` runs `jdub tools install` in a copy of the repository, so every program of the lock files is in the image, in `/opt/jdub-tools` (`CI_HOME`), each checked against its hash | yes, while the image is built; the image itself needs none |
| A computer that installs JDUB | `toolbox.from_archive`: copies the file named by its hash out of the tools file of a release (`toolbox.from_folder` does the same for a loose tools folder) | none |

Inside the tools folder:

| Path | What it is |
| --- | --- |
| `bin/NAME` | A program, made runnable. The jobs put this folder first on the path |
| `data/NAME/` | A folder of data (the Nuclei templates). The row's path inside the download ends in a slash, the files under it are copied out without that path, and the folder is replaced whole when the hash changes |
| `downloads/SHA256` | Every download, kept under its hash. This is also the layout inside the tools file of a release |
| `.NAME.sha256` | Beside each tool: the hash it was made from. A tool is in place only when its stamp is the hash of the lock file |
| `venv`, `venv-checkov` | The Python tools: one shared environment, and one of its own for each large tool |

A path that would leave its folder (`..` in a zip or a tar) refuses the download. The programs are built for Linux on x86-64; on another computer `jdub tools install` says so in one line and ends with 1, and `./ci/run.sh tools` ends with 127.

## How a release gets them

`jdub release tools` gathers the programs, and for each Python of `RELEASE_TOOLS_PYTHON` the wheels of the Python tools, on a computer with the internet. `jdub release build --tools` packs them into the tools file `jdub-VERSION-tools.tar` and says so in `RELEASE.json`. The release workflow does both in its `tools` and `release` jobs, and its `proof` job installs from the release folder alone and starts every tool. The format and the checks are in [the release page](RELEASE.md) (What the tools file carries).

## What a person who installs JDUB gets

```
jdub tools list [--json]                         # each tool, its version, and whether it is in place
jdub tools install [NAMES] --from RELEASE_FOLDER # put them in place from a release, with no network
jdub tools path                                  # the folder of the programs, to put on the path
```

`--from` takes the folder of a release, which it reads the tools file of (the file `RELEASE.json` names), or that tools file itself, or a loose tools folder laid out the same way (`downloads`, `wheels` and `TOOLS.json`, which is what `jdub release tools` writes). Each program is held to the hash in `vars/tools.lock`. The wheels are checked against `TOOLS.json`, taken out into a folder that is removed afterwards, and installed with pip told to use no index and to look only there. It is refused, with one line that says why, when the release was built without `--tools`, when the tools were gathered for other lock files than the ones of this copy of JDUB, and when the file cannot be read as a tar. When the wheels are for other Pythons than the one that runs jdub, the programs are put in place first and one line says that the Python tools were not installed and which versions the wheels are for.

Without `--from` the command downloads only where the downloader is, which is a computer that builds JDUB; a shipped copy says `this copy of JDUB never downloads: give the folder of a release with --from FOLDER`.

## The programs that the system holds

The tools above are downloaded and held to a hash. The jobs, the release and the commands also start a few programs that JDUB does not download, because the system holds them. `vars/host-programs.env` lists them, with where each is needed, what it does there and the usual package on Debian and Ubuntu (apt), Red Hat (dnf) and Alpine (apk).

| Program | Needed by | What it does there |
| --- | --- | --- |
| `zstd` | the jobs `neuvector-system` and `neuvector` with `--image` | Unpacks the system images of k3s (`k3s-airgap-images-ARCH.tar.zst`) before they are loaded into the engine and scanned. Without it the job ends as failed with one entry that says `zstd` is not installed, and the other images are still scanned |
| `docker` | `up`, `down`, `destroy`, `status`, `clusters`, `kubectl`, `measure`, `seed` and `accept` (Docker is tried first), and `ci scan`, the `neuvector` jobs and the jobs of JDUB's own image (Docker only) | The command of the container engine. In a toolbox it drives the engine of the host through the socket that the wrapper hands over. The image gets its client by copying it out of Docker's own image `docker:cli`, not from a package |
| `podman` | the commands above except the scan of the images, on a computer that has Podman and no Docker | The command of the container engine, in place of `docker`. JDUB has not been run on it, and the scan of the images does not try it |
| `git` | every job that reads the files of the repository, `build-image`, `release build`, Gitleaks | Lists the files (`git ls-files`), names the commit a release or the image is made from, and is what Gitleaks reads the history with |
| `bash` | the `shell-syntax` job, `ci/run.sh`, the installer | Checks that a shell script parses (`bash -n`) and runs the launch scripts |
| `openssl` | `release check` | Checks the signature of a release, as the installer does |
| `gh` | `release publish` | Puts a release on GitHub as a draft and makes it public once every file has arrived |
| `python3` | every command | Runs JDUB (3.10 or newer) and, through its `venv` module, makes the environments of the Python tools (decision 36) |

**The rule.** Every place that JDUB is meant to run in carries the whole list and the tools of `vars/tools.env`: the toolbox image that the `jdub` wrapper runs (decisions 7 and 15 of [the design record](EVALUATION.md): a wrapper like SAM's, which finds Docker or Podman, mounts the working folder and the state folder, runs the image and hands it the socket of the engine), the host kit and the one installer of decisions 18 and 29, and a runner of a forge. The image is built by `image/Containerfile`: `image/install-programs.sh` installs every line of the list with the package manager of the base (apt, dnf or apk, by the packages the list names for it) and ends by checking each program with `command -v`, and an image that lacks one is not built. Three lines are left out of that step: `docker`, which the recipe copies out of Docker's own image and checks with `docker --version`, and `podman` and `gh`, which are for a person's computer. On Red Hat the list's `python3` (3.9 there) becomes Python 3.12. This was asked for on 11 Dec 2026, so that a scan run through the wrapper has everything it needs, `zstd` among it.

**What keeps the list whole.** `tests/test_host_programs.py` reads the code of `src/jdub` for every program that is started or looked for. It fails when one is on neither this list nor `vars/tools.env`, when a line here is no longer used by the code, when a program is on both lists, and when this page does not name a program of the list.

**What is not built or tried.** The recipe of the toolbox image is written and the job `build-image` builds it ([PIPELINES.md](PIPELINES.md), The image of JDUB), but it has never been built with a real engine, so which packages the repositories of Red Hat give under the names of the list is not known (`python3.12`, `python3.12-pip`, `zstd`, `git`, `openssl`, `bash`, `ca-certificates` in `ubi9-minimal`); the build log says which it took, and the script stops with one line when a family has no package for a program. The `jdub` wrapper that runs the image, like SAM's, is not written: today `jdub` runs Python directly. The workflow files install none of the programs on a runner, so a runner of your own has to be given them, or the jobs have to run inside the image, which is not set up. A missing `zstd` shows as one failed entry in the report of the job `neuvector-system`, and a missing `docker` ends the scan jobs as `did not run` (127). A host that has only Podman is a further question: the scan jobs use Docker only, and whether a Podman in the image can drive the Podman of the host through the socket was not looked at. Nothing has run inside the image: each job starts the registry of the scan and pushes through the engine, so a toolbox that is handed the socket should work, but that is a reading of the code and not a run. The Docker client is copied out of `docker:cli`; I believe it is a static program, which would start on a Red Hat base, and I have not checked or tried that.

## Nuclei and its templates

The Nuclei job (`src/jdub/ci/e2e.py`) scans the API of the nodes and the image registry that a cluster of JDUB publishes on the computer, and the addresses listed in `NUCLEI_TARGETS`. It uses the templates that the lock pins, in `data/nuclei-templates` of the tools folder, or the folder `NUCLEI_TEMPLATES_DIR` names. It passes `-duc` and `-ni` and never asks Nuclei to update itself, because Nuclei's own updater contacts its maker's server with a machine identifier; the templates come from the lock like any other program. The templates that attack or flood a server are left out (`NUCLEI_ARGS`). Nothing answering means the job did not run, which a report job may do.

## NeuVector's scanner

The `neuvector` jobs (`neuvector-k3s`, `neuvector-registry`, `neuvector-garage`, `neuvector-coredns` and `neuvector-system`, one for each image; the code is `src/jdub/ci/neuvector.py`) run only when a run asks for images. They do not use the tools folder: the scanner is the image `docker.io/neuvector/scanner:latest`, and each job pulls it, or loads the file that `NEUVECTOR_SCANNER_ARCHIVE` names on a computer with no internet. The image is named by tag and not by digest on purpose, because the vulnerability database is inside it and a pinned digest would be an old database; each job records the image id and date it ran. A computer with no internet therefore needs that archive made once on a computer that has it (`docker pull` and `docker save`); a release does not carry it yet. The command `jdub ci scan IMAGE...` uses the same scanner and the same two settings, for the images that SAM's pipeline builds, and the job `neuvector-scan` of JDUB's own pipeline uses them for JDUB's own image.

## What is not built yet

- **The scanner of NeuVector is not in a release.** The tools file carries the programs of the lock files, and the scan of the images needs the scanner's image, which a computer with no internet must bring itself (above). The jobs for the images of the seed have never run; `jdub ci scan` ran against the real scanner twice on 11 Dec 2026, on a small image and on SAM's image of about 12 GB ([PIPELINES.md](PIPELINES.md) says what was seen).
- **Nothing scans the cluster a release makes.** The release carries every scanner and the proof job starts each one, but no job runs Nuclei against the cluster that `jdub accept` makes: the program has no command for it yet (decision 35, question 3).
- **SAM's image still builds four of these programs itself.** SAM takes its tools from JDUB: its runner's `ci/install-tools.sh` calls `jdub tools install`, its `vars/ci.env` pins the commit of JDUB (`CI_JDUB_COMMIT`, which is empty until JDUB has a commit to pin), its runner check writes `ci-out/tools.json` (this page's list, with versions and hashes) as the evidence of a run, and a test in SAM compares every tool its scripts ask for with this list when JDUB is checked out beside it. SAM's editor scan and its pipeline find the scanners in the tools folder: SAM's start command shows the folder to SAM read-only, and SAM puts its `bin` at the end of its path, so a program of SAM's own image is used first. SAM never downloads a scanner and says to get them with JDUB. What is left: SAM's image builds Grype, Syft and Cosign from source and downloads OPA, and keeps the small checkers of its editor (ShellCheck, hadolint, yamllint, Ruff, Kubeconform), so those are on its list as well as this one (decision 35, questions 1 and 8). Checkov is a Python tool whose environment belongs to the Python of the computer that installed it, so from the tools folder it may not start inside SAM's container. None of this was run with a container engine.
- **A release does not give a licence text or the source of every tool.** The tools file holds each program as its maker published it. For Gitleaks, Grype, Syft, Nuclei, its templates and ShellCheck the maker's download holds the licence file, and the wheels of Ruff, yamllint, Checkov and PyYAML carry theirs (checked on 9 Dec 2026 in the downloads and the installed packages here). Opengrep, Cosign and hadolint are published as one bare program with no licence text, and I did not open the downloads of Kubeconform, Conftest and the SCAP content or the other hundred or so wheels that Checkov brings. Hadolint, ShellCheck and yamllint are GPL-3.0 and Opengrep is LGPL-2.1, which ask whoever passes the program on to give the recipient the licence text and the way to the source of that version, and a release names only the address each program was downloaded from. Passing a release on outside your own organisation is not covered yet (decision 35, question 9; [the credits](../CREDITS.md) say the same to people).
- **The Python tools are pinned by version, not by hash**, and their dependencies are whatever pip finds on the day. The tools file of a release records the hash of every wheel on the day it was gathered (`TOOLS.json`) and a customer's install is held to those, but the lock files do not hold them, so two gathers on different days can differ, and a runner is not covered.
- **Three Pythons, and the customer's own.** The wheels are gathered for the Pythons of `RELEASE_TOOLS_PYTHON` (3.10, 3.11, 3.12). Only 3.10 was gathered here. The tools install into a virtual environment made by the customer's Python, which needs its `venv` module. Decision 36 asks whether a release should carry a Python of its own.
- **Linux on x86-64 only.** No arm64 program is pinned.
- **The newest versions have been through the pipeline only on the tools that run without a forge or a cluster.** The Nuclei job was tried with the real program against stand-in listeners, never against a cluster that JDUB made, and the full template set was not run to its end.
