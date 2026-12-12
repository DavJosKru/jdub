# The release

This page is for the people who build JDUB. It says what a release is, how one is made by hand and on a forge, what the installer trusts and why, what was tried here and how, what was not, and what to touch when you change it. The page for the person who sets a release up is [Installation](../INSTALLATION.md). The reasons are decisions 23 and 29 of [the design record](EVALUATION.md), and the pipeline that judges a commit before a release is made from it is on [its own page](PIPELINES.md).

## Where it stands

When this page was written (5 Dec 2026, version 0.1.0, milestone M1) the release build, the signing, the check, the installer, the GitHub publisher and the workflow were written and tested on a computer with no forge and no container engine. **No release has been made.** The workflow has never run on a forge, no seed was built or loaded here, and the key that signs releases has not been made.

| Part | Where | State |
| --- | --- | --- |
| The commands `jdub release build`, `sign`, `check`, `fingerprint`, `publish`, `keygen` and `tools` | `src/jdub/release/` | Built and tested (How it was tried). `sign` and `keygen` were also run once with the real cosign |
| The scanners in a release: the tools file, and `jdub tools install --from` for a computer with no internet | `src/jdub/release/tools_part.py`, `src/jdub/toolbox.py` | Built and tested, and run once with the real programs and Python 3.10 (How it was tried). The wheels for Python 3.11 and 3.12 were never gathered here |
| The installer | `installer/jdub-setup.sh` | Built and tested with real Bash in a throwaway home. Never run with a real container engine |
| The workflow | `.github/workflows/release.yml` | Written, and held to its rules by tests that read it. Never run on a forge |
| The signing key | `release/cosign.pub` | Not made. You make it once (The signing key) |
| The seed | `./jdub seed build` | Built in M1. The workflow makes the seed of `amd64` only |
| The first release | | Not made. The steps are under Your first release |

**The lock.** A tag must be on a commit whose `bundles/lock.json` already holds the pins: the seed job runs `./jdub seed build` and fails when the build changes the lock. When this page was written the last commit still had the lock with empty digests, and the digests of the four images and the `amd64` hash of the k3s files were in the working copy, not committed. Commit them before the first tag.

## What a release holds

A release is one folder of files. A person downloads every file into one empty folder and runs `jdub-setup.sh` from it. The names carry the version (0.1.0 below).

| File | What it is |
| --- | --- |
| `jdub-setup.sh` | The installer, as it is in `installer/` |
| `jdub-0.1.0.tar.gz` | The program: one folder, `jdub-0.1.0`. Made from one commit it is the same bytes every time: the entries in sorted order, owner root with no name, mode 0644 (0755 for folders and the launch scripts), times from `SOURCE_DATE_EPOCH` (else the time of the last commit, else now), and gzip with no time in it |
| `jdub-0.1.0-seed-amd64.images.tar`, `jdub-0.1.0-seed-amd64.k3s-airgap-images-amd64.tar.zst`, `jdub-0.1.0-seed-amd64.SEED.json` | The seed of one processor family, as `seed build` made it. A file larger than `RELEASE_PART_MIB` (1900) is cut into `.part01`, `.part02` and so on, 99 at most. The installer joins the parts and checks the whole against its hash |
| `jdub-0.1.0-tools.tar` | The scanners, when the release is built with `--tools`: the programs of `vars/tools.lock` as they were downloaded, the wheels of the Python tools, and `TOOLS.json` (What the tools file carries). One file, an uncompressed tar made the same way as the program archive. It is 778 MiB for the real programs and the wheels for Python 3.10 |
| `RELEASE.json` | The manifest: the version, the milestone, when it was made, the commit (and whether the files differed from it), the program, the installer, the key, the tools file (or `null`), and each seed with its files, parts and hashes |
| `SHA256SUMS` | The hash of every other file, in the form `sha256sum -c` reads |
| `SHA256SUMS.sig` | The signature of that list, when the release is signed |
| `cosign.pub` | The public key that checks the signature, when `release/cosign.pub` exists |

**What the program carries.** `vars/release.env` says it: `RELEASE_INCLUDE` lists what goes in and `RELEASE_EXCLUDE` what is left out. The pipeline and the release build (`src/jdub/ci`, `src/jdub/release`, `vars/ci.env`, `vars/release.env`) are left out: a program that never downloads has no use for them, and a set-up copy says that it does not carry the release build when asked. Your own configuration under `iac/config` is never carried, only its README pages. A link among the files is refused, because the archive holds files only.

**What the tools file carries.** The programs and the wheels that JDUB's own pipeline runs, so that a computer with no internet gets the same scanners by the same hashes (decision 35). `jdub release tools` gathers them on a computer with the internet, for Linux on x86-64 only. Each program of `vars/tools.lock` is downloaded and kept under its hash, and a download whose hash is not the lock's is refused. For each Python of `RELEASE_TOOLS_PYTHON` (`3.10 3.11 3.12`), that Python's own `pip download` fetches the wheels of the Python tools of `vars/tools-python.lock`, for the `manylinux2014`, `manylinux_2_17` and `manylinux_2_28` platforms and with source packages refused. Each version runs its own pip because pip decides a dependency's markers by the Python that runs it, so one pip told to pretend would gather the wrong set. Checkov is gathered on its own, because it has an environment of its own. The folder it writes holds `downloads/SHA256` for each program, `wheels/` and `TOOLS.json`, which names the Python versions and the hash of both lock files, and of every download and wheel. It adds nothing to what the makers published: the licence text a program has is the one its download holds, and no licence text or source is added for the programs that come bare (decision 35, question 9; [the credits](../CREDITS.md) say which).

`jdub release build --tools FOLDER` packs that folder. It first reads the folder back and lists every difference in one message: another version of JDUB gathered it, the lock files it was gathered for are not the ones the program carries, a download or a wheel is missing or is not the file TOOLS.json describes, a file is there that TOOLS.json does not list, or a Python tool has no wheel. Then it writes the tools file (sorted, owner root, mode 0644, times from the build time, so the same folder gives the same bytes) and names it in `RELEASE.json` with its hash. On the customer's computer `jdub tools install --from RELEASE_FOLDER` puts each program in place by its hash and installs the Python tools from the wheels, with pip told to use no index, and the wheels are checked against `TOOLS.json` first. It never touches the network.

**What the build refuses.** A `--out` folder that has files in it and is not a release. A version that is not the one `--expect-version` names (the tag, with or without its `v`). A seed that another version of JDUB built, whose images differ from `bundles/lock.json`, or that lacks a file. Two seeds of one processor family. A seed file that would need more than 99 parts, and a program archive or a tools file larger than one part. A `--tools` folder that was not made by `jdub release tools`, that another version of JDUB gathered, or that was gathered for other lock files than the ones the program carries. Last, a folder that does not check out when the build reads it back the way the installer will, which is a fault in JDUB and is said to be.

## Making one by hand

You need Python 3.10, Bash and Git; a computer with the internet and a container engine for the seed, and every Python of `RELEASE_TOOLS_PYTHON` on the path (`python3.10`, `python3.11` and `python3.12`) for the tools; cosign to sign (`./jdub ci tools cosign` puts the pipeline's own copy on the computer, checked against a hash); OpenSSL to check the signature; and `gh` with a token (`GH_TOKEN`) only to publish.

```
./jdub seed build                                  # the one step that fetches what the release carries
./jdub release tools                               # the scanners and the wheels of the Python tools, into tools-out (the internet; Linux on x86-64)
./jdub release keygen                              # once: the key pair (The signing key)
./jdub ci tools cosign                             # cosign, where the release commands look for it
./jdub release build --seed SEED_FOLDER --tools tools-out --expect-version v0.1.0
COSIGN_PRIVATE_KEY="$(cat ~/.jdub-release-keys/cosign.key)" COSIGN_PASSWORD=... ./jdub release sign
./jdub release check --require-signature --fingerprint THE-DIGITS
./jdub release publish --tag v0.1.0 --repo OWNER/NAME     # GitHub only
```

`SEED_FOLDER` is the folder `seed build` wrote: `JDUB_SEED_DIR` in `vars/jdub.env`, which is empty and then means the folder `seed` in the state folder. Give `--seed` once for each processor family, and not at all for a program with no seed (the release then says so in a note). The folder that `release build` makes is `release-out` (`RELEASE_OUT`, which `.gitignore` keeps out of the repository), and the other commands take it when no folder is named. `release tools` writes `tools-out` (`RELEASE_TOOLS_OUT`, also kept out of the repository) or the folder you name, and a Python of `RELEASE_TOOLS_PYTHON` that is not on the computer is an error that names it. A release built without `--tools` has no tools file: `release check` says so in a note, and the release cannot put the scanners on a computer with no internet. `--commit ID` names the commit the release is made from, and the manifest says when the files differ from it. `sign` reads the **text** of the private key from `COSIGN_PRIVATE_KEY` and its password from `COSIGN_PASSWORD`, signs `SHA256SUMS`, and then checks the signature with OpenSSL, the way a computer with no network will: a signature that does not check is taken away and is an error. `publish` puts the folder on GitHub as a draft, checks that every file arrived whole, and only then makes it public (Limits says what it refuses).

## On a forge

`.github/workflows/release.yml` is written by hand (the pipeline file beside it is generated, and this one is not). It starts on a tag that begins with `v`, or by hand from the Actions page, which rehearses everything but the publishing. Runs for one ref queue and are never cancelled by a newer one. The workflow reads the code with no write rights, and only the last job can write.

| Job | After | What it does | Keeps |
| --- | --- | --- | --- |
| `judge` | | Runs the whole pipeline on the tagged commit, with its history (`bash ci/run.sh pipeline`). Up to 240 minutes | `judge`: `ci-out`, 30 days |
| `neuvector` | | Scans the images the release carries, beside the judge, with one job for each image: a matrix over the images that `bundles/lock.json` pins and `system` (the system images of k3s), each running `bash ci/run.sh job "neuvector-$IMAGE" --image` with NeuVector's scanner. On a tag the scans are gate jobs (`PIPELINE_MODE_NEUVECTOR=gate`), so a tag is not released unless every image was scanned; a finding does not stop it. A rehearsal reports a scan that did not finish and goes on. Each needs Docker on its runner. Up to 120 minutes for each | `neuvector-IMAGE`: `ci-out`, 30 days |
| `seed-amd64` | `judge`, `neuvector` | `./jdub seed build`, then fails if the build changed `bundles/lock.json`: the tagged commit lacked a pin. Up to 120 minutes | `seed-amd64`, 3 days |
| `tools` | `judge`, `neuvector` | Puts Python 3.10, 3.11 and 3.12 on the runner (the action `actions/setup-python`, pinned by commit), then `./jdub release tools tools-out`. Up to 60 minutes | `tools-folder`, 3 days |
| `release` | `seed-amd64`, `tools` | Runs in the environment `release` (give it reviewers and the run waits for a person before anything is signed). Gets the seed and the tools. Puts cosign on the runner, makes the folder (`--tools tools-out`, and `--expect-version` on a tag), signs it with the two secrets, and reads it back with `release check` (`--require-signature` on a tag). Without the key a tag stops with an error and a rehearsal goes on with a warning. Up to 60 minutes | `release-folder`, 14 days |
| `proof` | `release` | Gets the release folder and nothing of the repository, sets JDUB up from it the way a person will (`jdub-setup.sh --fingerprint` with the variable `RELEASE_KEY_FINGERPRINT`, or `--allow-unsigned` when the folder is not signed), puts the scanners on the runner from the folder alone (`jdub tools install --from release-folder`), starts each of the thirteen commands and fails when `jdub tools list` shows a tool that is not in place, and then runs `jdub accept`, which makes a cluster on a network with no way out and checks every promise. Up to 90 minutes | `proof-report`, 30 days |
| `publish` | `proof` | On a tag only, and the only job with `contents: write`: `jdub release publish release-out --tag` the tag | The release on GitHub |

The jobs run on the machines of the forge, unless the repository variable `CI_RUNNER` holds a label or a JSON list of labels (as in the pipeline). The actions are pinned by commit: checkout, upload and download of artifacts, and `actions/setup-python`, which only the `tools` job uses. Nothing that a stranger can start (a pull request, an issue) starts a run.

**What it needs once:**

1. The signing key, and `release/cosign.pub` committed (The signing key).
2. Two repository secrets: `COSIGN_PRIVATE_KEY`, the whole text of `cosign.key`, and `COSIGN_PASSWORD`. Only the `release` job reads them.
3. One repository variable: `RELEASE_KEY_FINGERPRINT`, the digits you publish apart from the release.
4. An environment called `release`, with the people who must approve a run as its reviewers. GitHub makes it on the first run when it is not there, with no reviewers, and then nothing waits.
5. A runner with Docker (the scan of the images, the seed build and the proof need it) and `gh` (the publish job needs it), and the internet for the `tools` job (it downloads the programs, the Pythons and the wheels). GitHub's own machines have all three, and a runner of your own needs them put there.
6. `bundles/lock.json` committed with its pins (Where it stands).

**Your first release**, in order:

1. `./jdub release keygen`, then the secrets, the variable and the environment above. Commit `release/cosign.pub` and `bundles/lock.json`.
2. Run the workflow by hand on the branch (Actions, Release, Run workflow). It rehearses all of it but the publishing, and with the key set it makes a signed folder that you can download from the run. Read the `proof-report` it keeps.
3. Tag the commit `v0.1.0`, which is `VERSION` in `src/jdub/__init__.py`, and push the tag. The `release` job waits for its reviewers.
4. Publish the fingerprint where people read it, apart from the release (The signing key).
5. On a clean computer, download every file of the release into one folder and run `bash jdub-setup.sh --check`, then `bash jdub-setup.sh --fingerprint THE-DIGITS`. That is the test that counts, and nobody has run it yet.

## The signing key

cosign makes the signature, and nothing is written to a transparency log (`--tlog-upload=false`), so a computer with no network can check it with OpenSSL alone: cosign signs with ECDSA over SHA-256, which `openssl dgst -sha256 -verify` accepts. Keyless signing through Sigstore was ruled out because checking it needs the network (decision 23, option E). `./jdub release keygen` makes the pair in `~/.jdub-release-keys` (a folder only you can open; it asks for a password, or takes `COSIGN_PASSWORD`), copies the public half to `release/cosign.pub`, and prints what to do next:

1. Commit `release/cosign.pub`, before the first release is built.
2. Make the secret `COSIGN_PRIVATE_KEY` of the repository from the whole content of `cosign.key`.
3. Make the secret `COSIGN_PASSWORD` from the password you chose.
4. Keep a backup of `cosign.key` somewhere safe and private, then remove it from this computer. Whoever holds it can publish releases that people accept.
5. Publish the fingerprint where people can read it, apart from the release.

The fingerprint is the SHA-256 of the file `cosign.pub`, and 16 hex digits of it are enough to compare. `./jdub release fingerprint` prints them, and all 64 too. **Where to publish it is not decided.** Question 1 of decision 23 asks, and my default is the project's website and the installation guide. The release page does not carry it, on purpose: whoever can replace the files can replace a fingerprint beside them (decision 23, option F). Until you answer, the installation guide says only that the publisher gives it to you apart from the files.

If the key is lost or leaked: make a new pair, commit the new `cosign.pub`, replace the two secrets and publish the new fingerprint. Nothing revokes the old key: people who trust it keep trusting it until they are told.

## What the installer trusts

The installer checks everything before it changes anything. Every file of the folder is read against `SHA256SUMS`, the parts of a seed are joined and the whole is read against the hash in `RELEASE.json`, and a missing or changed file stops it with the file's name. What the signature adds depends on what you give it:

| You give it | What it proves |
| --- | --- |
| Nothing | The files are whole, and the signature, when there is one, was made by the key in the folder. That key came with the files, so this proves nothing about who made them, and the installer says so |
| `--fingerprint HEX` | The key in the folder is the one the publisher named (16 digits or more, in either case, with or without colons or spaces). The signature then says that the holder of that key made the list, and the list says that every file is the one that was listed |
| `--key FILE` | A key you already trust, from earlier or from another source: the list must be signed with it, and not with the key in the folder |
| `--allow-unsigned` | Lets a folder that is not signed be set up. The hashes say the files are whole and nothing says who made them. For a test build |

Checking a signature needs OpenSSL. Without it the installer stops, and `--allow-unsigned` is the way on, with a note that the signature was not checked. The installer never uses root and never touches the network, and a test fails if it names a network program. It puts the program in `~/.local/share/jdub/jdub-VERSION` and points `current` at it, puts the command in `~/.local/bin`, and keeps your configuration in `~/.config/jdub`, which an update never touches. `--remove` takes the program and the command away and keeps your configuration, your clusters and the seed. The installer does not open the tools file. It checks that the file `RELEASE.json` names is in the folder and is listed in `SHA256SUMS`, so it is whole like every other file, and its last lines say how to install the scanners: `jdub tools install --from FOLDER`. That command is the program's and not the installer's: it holds each program to the hash in `vars/tools.lock` and each wheel to `TOOLS.json`, and refuses a tools file gathered for other lock files than the ones of that program, and, for the Python tools, wheels for another Python than the one that runs jdub: the programs are put in place first, and the line says that the Python tools were not installed. `jdub seed load` checks a seed's files against the seed's own list and does not check this signature: the installer and `jdub release check` are where it is checked.

## How it was tried

| What | Where | Tests |
| --- | --- | --- |
| The build: the same bytes twice, the parts, what it refuses | `tests/test_release.py` | 33 |
| The reader, `jdub release check`: a whole release is accepted, and damage of many kinds (a changed or missing file, a wrong key, a bad list, a release that is not signed when it must be) is named and refused | `tests/test_release_check.py` | 23 |
| The installer, with real Bash in a throwaway home: what it checks, what it changes, what it refuses before it has changed anything, and the line that installs the scanners | `tests/test_release_setup.py` | 31 |
| The words of the command reach the build, the gatherer of the tools, the signer and the checker | `tests/test_release_cli.py` | 15 |
| Signing and the key pair, with a stand-in cosign that signs with OpenSSL: what JDUB asks of cosign and what it does with the answer is tested, and cosign is not | `tests/test_release_sign.py` | 9 |
| Publishing, with a stand-in `gh` that keeps releases the way the forge does | `tests/test_release_publish.py` | 7 |
| This repository's own release, built, set up by the real installer in a throwaway home, and the program that was set up is run with `JDUB_RUNTIME=fake` | `tests/test_release_program.py` | 6 |
| The workflow: who may write, where the two secrets go, the order of the jobs, pinned actions, no event that a stranger can start, the Pythons of the tools job, and a start line in the proof for every tool of the lock files | `tests/test_release_workflow.py` | 13 |
| Gathering the tools (with a stand-in pip and a stand-in download), packing the tools file, reading a folder back, and what `release check` says of it | `tests/test_release_tools.py` | 27 |
| Installing from a release folder, its tools file or a loose tools folder: no network, every hash, a line that says why when it cannot be done, and nothing left behind | `tests/test_toolbox_release.py` | 25 |

That is 189 tests in ten files, and eight of them share `tests/release_support.py`: a small repository to make a release from, a seed that fits its lock, and ways to change a release folder and seal it again. Run the fast eight together (they take seconds) and the installer's two apart:

```
python3 -m unittest tests.test_release tests.test_release_check tests.test_release_cli tests.test_release_sign tests.test_release_publish tests.test_release_workflow tests.test_release_tools tests.test_toolbox_release
python3 -m unittest tests.test_release_setup tests.test_release_program
```

They need Bash, tar and gzip, and OpenSSL for the signature checks.

**By hand, once, on 4 Dec 2026.** The real cosign 3.1.4 signed a test release. OpenSSL verified the signature, `jdub release check` accepted the folder, the installer accepted the right fingerprint and refused a wrong one, the program that was set up ran, and `--remove` took it away. The key made for that was deleted afterwards.

**By hand, once, on 9 Dec 2026, with the real programs.** On Linux x86-64 with Python 3.10 and the internet, `jdub release tools` gathered the 12 programs (714 MiB as downloaded) and 103 wheels (64 MiB) in 68 seconds. `jdub release build --tools` made a release with a tools file of 815,800,320 bytes (778 MiB) in 15 seconds, and `jdub release check` read the whole file through, hashing every download and wheel, and accepted it in 5 seconds. `jdub tools install --from` that release folder put all 16 tools in a fresh tools folder (83 seconds), and each of the 13 commands that the proof starts ran and ended with 0. The install never asks the network, and a test makes a download fail the test, but this run was not on a computer whose network was cut.

## What was not tried

- **The scan of the images, here or on a forge.** The `neuvector` jobs (one for each image of the seed) have never run against a real Docker or the real scanner: there is none on the computer it was written on, and its tests use a Docker that is a script. `jdub ci scan`, the same code pointed at one image, ran for real on 11 Dec 2026, on a small image and on SAM's image of about 12 GB ([PIPELINES.md](PIPELINES.md) says what was seen). A tag also needs the scan to finish, so a first tag may show a failure that no test here could (a pull limit of Docker Hub, the system images of k3s that have to be unpacked with `zstd`, which the runner must have (`vars/host-programs.env` lists it, and the workflow files install nothing), or a scan that reaches the scanner's limit of twenty minutes). [PIPELINES.md](PIPELINES.md) lists what is unproven.
- **The image of JDUB is not part of a release.** The toolbox image is built by the job `build-image` and scanned by six jobs on a push to `main` ([PIPELINES.md](PIPELINES.md), The image of JDUB), and the release workflow neither builds nor scans it: no tag waits for it, and no release carries it. It has also never been built with a real engine. A job of the release workflow that builds and scans it, as a gate on a tag, can be added once the first real build has shown what it takes.
- **The workflow on a forge.** No run has happened. Whether the pinned actions resolve, whether the runner has Docker and `gh`, and whether the time limits and the artifacts are enough is not known.
- **`release publish` on GitHub.** It was run against a stand-in `gh` only. GitHub's limit of 2 GiB for a file is why a seed is cut into parts, and the real answers of an upload (a retry, a slow file) were not seen.
- **A real seed.** `seed build` needs the internet and a container engine, which these tests did not have: the release tests use a small made-up seed that fits the lock. The size of the real one is not measured, so the number of parts, the runner's disk and the time of the upload are unknown. The installer loads a seed with Docker or Podman, and the tests put a stand-in program in its place.
- **The proof job on a runner.** `jdub accept` ran against a stand-in runtime. The job does not cut the runner's own network: only the cluster's network has no way out, and the installer stays off the network because a test says it names no network program. A promise that is skipped (SKIP) does not fail the job.
- **The `tools` job on a forge, and Python 3.11 and 3.12.** The job never ran. The wheels for 3.11 and 3.12 were never gathered: the computer used here has Python 3.10 only, and the tests use a stand-in pip. Wheels differ between Python versions for the packages with compiled parts, so a Python tool installs from a release only on one of the versions in `TOOLS.json`, and the size of the tools file with all three is not measured. The limit is one part (1900 MiB).
- **A customer's Python.** The Python tools are installed into a virtual environment that the customer's own Python makes, which needs its `venv` module (the package `python3-venv` on Debian and Ubuntu), and a computer with no internet may lack it. Decision 36 asks whether a release should carry a Python of its own.
- **Pinned wheels.** The lock holds `name==version`. The hashes of the wheels are those of the day the tools were gathered, in `TOOLS.json`, and the dependencies are whatever pip found that day. Pinning the whole set in the lock files is not done.
- **A scan of the cluster the proof makes.** The proof starts every scanner and scans nothing (decision 35, question 3).
- **Windows.** The installer is a Bash script, so on Windows it runs inside WSL 2. No Windows installer exists (decision 29).
- **arm64.** The installer takes `--arch arm64` and a release can hold more than one seed, but the workflow builds `amd64` only, and the lock has no `arm64` hash for the k3s files.
- **Gitea and GitLab.** `release publish` talks to GitHub only, and there is no release workflow for the other two.
- **One installer for SAM and JDUB** (decision 29). This installer sets JDUB up alone, and it installs nothing that JDUB needs: Python 3.10 or newer, and Docker or Podman for the seed, must already be there. The host kit of decision 18 is not in the release.
- **The images of the seed** are pinned by digest and nothing more: not hardened, and no scan of them is judged. The `neuvector` jobs (one for each image) scan them with NeuVector before a release and keep the reports in their artifacts `neuvector-IMAGE`, but a finding stops nothing, because the gate that judges them is milestone M8 and today's `gate` job judges how the other jobs ended. So the release page, and the `SEED.json` of a seed, still say `not scanned`: that is the word for a scan nobody judges, and it does not say that no scan ran. Attaching the report to the release is not done.
- **Cosign in the tests.** The suite signs with a stand-in. The real cosign was run by hand once.
- **Revoking a key**, and a node image for providers (decision 34 is design only).

## Limits

- GitHub refuses a file of 2 GiB, so a seed file larger than `RELEASE_PART_MIB` (1900 MiB) is cut into at most 99 parts. A program archive or a tools file larger than one part stops the build, and the setting cannot go past what GitHub accepts.
- A 0.x version is published as a pre-release.
- The tag must be `v` and the version of the folder, which is `VERSION` in `src/jdub/__init__.py`, and the tag must already be on the forge (`--verify-tag`).
- `publish` refuses a folder that does not check out or is not signed.
- A release that is public is never replaced: fix what is wrong in a new version. A draft that an earlier try left is removed first, and a draft whose files did not all arrive stays a draft, with a message that says to run it again.

## Changing it

| What | Where |
| --- | --- |
| The folder's contents and the build | `src/jdub/release/build.py`, settings in `vars/release.env` |
| Reading a folder (the checks) | `src/jdub/release/check.py` |
| Signing, and making the key | `src/jdub/release/sign.py` |
| Putting it on GitHub | `src/jdub/release/publish.py` |
| Gathering and packing the scanners | `src/jdub/release/tools_part.py` (the build; a release does not carry it) |
| Putting the scanners on a computer from a release | `src/jdub/toolbox.py` (a release carries it) and the lock files in `vars/` |
| The command | `src/jdub/release/cli.py`, and its row in [the commands](../COMMANDS.md) |
| The installer | `installer/jdub-setup.sh` |
| The workflow | `.github/workflows/release.yml`, by hand |

The installer and `check.py` are two readers of one format. A change to the format (a new file, a new field) is made in `build.py`, `check.py` and the installer together, and in `tests/release_support.py`, which seals the folders the tests use. The installer is a shell script: it names no network program (a test enforces it), it has the comment block that every shell file has, and it stays under 500 lines (it is 382). The tools file has two readers as well, `tools_part.py` (the build) and `toolbox.py` (the install), and the name `RELEASE.json` is written in both `jdub.release` and `jdub.toolbox` because the build is not in the program a release ships: a test holds the two equal. The workflow is held to its rules by `tests/test_release_workflow.py`: change it and those tests say which rule you broke. A new word of the command needs its row in `docs/COMMANDS.md`, or `tests.test_docs` fails.

## Where the decisions are

Decision 23 of [the design record](EVALUATION.md) is the release job: a seed that is signed, a proof with no network, and a publish only on a pass. Decision 29 is the one installer for SAM and JDUB, which is not built. Decision 18 is the host kit, which the release does not carry yet. Decision 34 is the node image that providers will need, and the release carries none. Decision 35 is the scanners, the one list that the tools file carries. Decision 36 asks whether a release should carry a Python of its own for the Python tools.
