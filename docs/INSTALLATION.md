# Installation

There are two ways to get JDUB onto a computer. **From a release** is the way for a computer with no internet: you download a set of files once, carry them over, and run one installer, which checks every file before it changes anything. **From the JDUB folder** is what you use today on a computer that has the internet, and what the people who build JDUB use. Both need a container runtime and Python, and neither brings them: this page says what to install.

**No release has been published yet.** The first one waits for a signing key and for a run of the release pipeline on a forge, and nobody has done either. Until it exists, the way in is the one under Steps that is called From the folder. [The release](dev/RELEASE.md) says where the release stands and what the installer was and was not tried with.

**This is the part milestone M1b will remove.** Today you install a container runtime and Python yourself, and this page says how. M1b is designed ([decision 18](dev/EVALUATION.md)) and not built: it will bring both with JDUB, on Windows inside a small Linux of its own and on Linux where there is no engine. Where a Windows has no WSL 2, the kit will also carry Microsoft's offline package for it, run once with an administrator's approval. What no program can do is switch virtualization on in the firmware, and the kit will say so when that is the problem. Decision 29 goes one step further and is designed too: one offline folder for SAM and JDUB together, which uses a Docker or Podman that already works, brings one only where there is none, and is run with one command on Windows or Linux. Until it exists and has been tested, the list below is what you need.

## What you will have at the end

`jdub --version` prints `jdub 0.1.0` and `jdub status` prints `state: absent` (no cluster made yet) instead of an error about the container runtime. Set up from a release the command is `jdub`. From the folder it is `./jdub`, which is how the other guides write it.

## What you need first

| Need | Why | Notes |
| --- | --- | --- |
| A release: every file of it, in one folder | The installer reads the whole folder | The files are `jdub-setup.sh`, the program (`jdub-0.1.0.tar.gz`), the seed files, the scanners (`jdub-0.1.0-tools.tar`, when the release carries them), `RELEASE.json`, `SHA256SUMS`, `SHA256SUMS.sig` and `cosign.pub`. A file that is missing or changed is found, and nothing is set up. Not needed when you set up from the folder |
| The fingerprint of the signing key | It tells you who made the files | The publisher gives it to you apart from the files. Without it the installer still checks that every file is whole, and says that this does not show who made them. Where it is published is not decided yet ([the release](dev/RELEASE.md)) |
| Bash, tar, gzip, awk and sha256sum (or shasum) | The installer is a Bash script | Linux and macOS have them. On Windows the installer runs inside WSL 2: there is no Windows installer yet |
| OpenSSL | To check the signature | Most systems have it. Without it the installer stops, and `--allow-unsigned` goes on without checking |
| Docker Desktop, Docker Engine or Podman | JDUB's nodes are containers. The installer needs one only to load the seed | Docker is the one JDUB was written against. Podman is supported by the code and has not been tried: its privileged containers and its cgroup settings may need changes. |
| 4 GB of memory for containers, 6 GB better | The platform is meant to fit in 6 GB when idle (see [Memory](MEMORY.md)); one idle node with its helper containers used 554 MiB in the first real measurement and 677 MiB in the second | A warning is printed when the runtime offers less than `JDUB_MIN_MEMORY_MB`. |
| cgroup v2 | Kubernetes 1.35 and later refuse to run on the older cgroup v1 unless they are told to | `docker info` prints `Cgroup Version: 2` when you have it, and `./jdub up` prints it too. Recent Linux and recent WSL (2.5.1 and later) are on it. On cgroup v1 JDUB tells each node to accept it and prints a warning, a way out that the Kubernetes project does not recommend and means to remove; `JDUB_CGROUP_V1=refuse` stops instead. [Troubleshooting](TROUBLESHOOTING.md) says how to move to cgroup v2. |
| Python 3.10 or newer | JDUB is Python. The installer does not set it up | Standard library only. |
| A few gigabytes of free disk | The release folder, the program, the seed once it is loaded into the container runtime, and the cluster's data | Not measured yet. |

## Steps

### From a release

1. Put every file of the release into one empty folder, and open a terminal in it.
2. Look first. `bash jdub-setup.sh --check` reads every file against its hash, checks the computer against the list above, says what it would do, and changes nothing. A good run ends with `Ready: version 0.1.0 can be set up here` and `Nothing was changed.` When the release is signed it also says which key signed it, and that the key came with the files, so it proves nothing about who made them until you compare its fingerprint with the one you were given.
3. Set it up, giving the fingerprint: `bash jdub-setup.sh --fingerprint THE-DIGITS`. It compares the digits (16 or more, in either case) with the key in the folder, and then checks the signature. When they differ it stops with `do not trust this release until they agree` and `Nothing on this computer was changed.`: get the files again from a place you trust, and ask the publisher for the digits again.
4. When it says `JDUB 0.1.0 is installed`, add the line it printed for your PATH if `~/.local/bin` was not on it. It also prints what to type next: `jdub up` makes a cluster of one node on this computer.
5. Check the chain with `jdub --version` and `jdub status`. `status` asks the container runtime about itself, so it is the quickest way to find out whether Docker is running. Then go on with [Start here](GETTING_STARTED.md).
6. Optional: the programs JDUB's own pipeline scans and checks with. If the release carries them, the installer ends with a line that says how, and `jdub tools install --from FOLDER` puts them in your cache folder, FOLDER being the release folder. It needs no network and checks every program against its hash. `jdub tools list` shows what is in place, and `jdub tools path` prints the folder to put in front of your PATH to run them by name. Install only some by naming them: `jdub tools install gitleaks grype`.

The installer needs no network and no administrator rights, and it changes nothing until every file has checked out. It puts the program in `~/.local/share/jdub/jdub-0.1.0` (each version has a folder of its own, and `current` points at the one in use), the command `jdub` in `~/.local/bin`, and loads the seed into Docker or Podman. Your configuration lives in `~/.config/jdub`, and the installer never touches it. The installer sets JDUB up and nothing it needs: Python and the container runtime must already be there.

**Updating.** Run the installer of the newer release the same way. The old version's folder stays beside the new one, your configuration is not touched, and running the installer again for a version that is already there says so and does no harm.

**The options of the installer.** Put them after `bash jdub-setup.sh`.

| Option | What it does |
| --- | --- |
| `--check` | Only looks: checks the folder and the computer, says what would be done, changes nothing. Exit status 0 when it can be set up |
| `--fingerprint DIGITS` | The fingerprint of the signing key as the publisher gave it to you apart from the release |
| `--key FILE` | A key you already trust: the list of hashes must be signed with it and not with the key in the folder. Needs OpenSSL |
| `--allow-unsigned` | Sets up a release that is not signed. For a test build: the hashes then say the files are whole, and nothing says who made them |
| `--no-seed` | Sets up the program and leaves the seed alone. Run it again later to load the seed |
| `--prefix DIR`, `--bin DIR`, `--config DIR` | Where the program, the command and your configuration go instead of `~/.local/share/jdub`, `~/.local/bin` and `~/.config/jdub` |
| `--arch ARCH` | Which seed to load, `amd64` or `arm64`. The default is this computer's |
| `--folder DIR` | The release folder, when it is not the one the installer is in |
| `--remove` | Takes the program and the command away. Your configuration, your clusters and the seed are kept |

### From the folder

**Windows.** Install Docker Desktop with the WSL 2 backend and start it. To give containers more memory, create the file `.wslconfig` in your user folder with these lines, then run `wsl --shutdown` and start Docker Desktop again:

```
[wsl2]
memory=6GB
```

Install Python 3.10 or newer from python.org, with the `py` launcher ticked. The `python` shortcut that Windows has before that, which opens the Microsoft Store, is not Python. Open a terminal in the JDUB folder and type `jdub.cmd --version`. The script runs `py -3` and then `python` to see which works, and says so when neither does. Run it from Command Prompt or PowerShell: a double-click gives it no command, so it only lists the commands, waits for a key and closes ([Troubleshooting](TROUBLESHOOTING.md) has the first row for it).

**macOS.** Install Docker Desktop and start it. Give it memory in Settings, Resources (at least 4 GB). Python 3 comes with the developer tools or from python.org. In the JDUB folder type `./jdub --version`. If the system says the file is not allowed to run, type `chmod +x jdub` once.

**Linux.** Install Docker Engine (or Podman), start it, and make sure your user may talk to it (for Docker, membership of the `docker` group). Python 3.10 or newer is on most current systems. In the JDUB folder type `./jdub --version`.

Check the whole chain with:

```
./jdub --version
./jdub status
```

`status` asks the container runtime about itself, so it is the quickest way to find out whether Docker is running. Then go on with [Start here](GETTING_STARTED.md).

## Taking JDUB away again

`jdub destroy --purge --yes` removes the cluster and everything JDUB made for it (from the folder, `./jdub destroy --purge --yes`). Then, if you set JDUB up from a release, run `bash jdub-setup.sh --remove`, which takes the command and the program away and says what it kept. If you set it up from the folder, delete the JDUB folder. Either way, delete the folder `.jdub` in your home folder (it holds the cluster's keys, its kubeconfig and the seed) and, from a release, `.config/jdub` (your configuration) when you want them gone too. The seed's images stay in your container runtime until you remove them there; `jdub seed status` lists their names.

## If it does not work

The installer stops with a line that starts with `STOP`, says what is wrong, and ends with `Nothing on this computer was changed.` Put the thing right and run it again.

| What it says | What to do |
| --- | --- |
| `the key in this folder has the fingerprint ..., not ...` | The files are not the ones the publisher signed, or the digits you were given are wrong. Do not install. Get the files again from a place you trust and ask the publisher for the digits again |
| `files that do not match SHA256SUMS (damaged, incomplete or changed)` | It names the files. Download them again |
| `SHA256SUMS is not in ...: this is not a whole release` | Put every file of the release into the one folder |
| `SHA256SUMS is not signed` | The release is a test build. If you made it yourself, `--allow-unsigned`. If someone else made it, do not install it |
| `OpenSSL is needed to check the signature and is not installed` | Install OpenSSL, or use `--allow-unsigned`, which goes on without checking |
| It says that Python 3.10 or newer is needed | Install it: the table under What you need first says how it is used |
| `jdub tools install` says the release is `a release with no tools file` | That release was made without the scanners. Use a release that has the `jdub-0.1.0-tools.tar` file, or get the programs on a computer that has the internet |
| `jdub tools install` says the wheels are for other versions of Python than the one that runs jdub | The programs were installed, and the Python tools (Ruff, yamllint and Checkov) were not: the release carries them only for the versions the message lists. Run jdub with one of those to install them. The Python that runs jdub also needs its `venv` module, which some systems install separately |

Once JDUB runs, the first line of a failure says what is wrong. `docker is not installed (or not on the PATH)`, `neither docker nor podman is installed` and `docker does not answer` mean the runtime is missing or not started. See [Troubleshooting](TROUBLESHOOTING.md).
