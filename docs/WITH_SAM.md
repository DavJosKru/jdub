# Working with SAM

SAM and JDUB are two products. SAM is the assistant; JDUB is the platform it can deploy to. SAM never reaches inside JDUB: it calls the `jdub` command, only when you press a button, when an app is tested or when SAM's own pipeline installs its scanners, and it reads, and never writes, the one folder where `jdub tools install` puts those scanners. JDUB works without SAM, and SAM works without JDUB, except that SAM's scanners are JDUB's programs: where there are none, its scans say so.

JDUB asks for protection against a future quantum computer on the paths it controls ([Post-quantum protection](POST_QUANTUM.md)), and SAM's own security guide says what SAM does about its ways in and out: SAM ends no TLS itself, so what protects them is the proxy in front. A SAM that is hosted in a JDUB cluster is reached through the cluster's front door, so the front door's setting is the one that applies to it.

## What you will have at the end

SAM's helm button starts a local JDUB cluster, stops it and tears it down, and shows JDUB's guides in its Browser.

## What you need first

JDUB installed as in [Installation](INSTALLATION.md), with a seed ready ([Air-gapped operation](AIRGAP.md)), and SAM with its JDUB view switched on (it is on by default).

## Steps

1. Tell SAM where the command is. If `jdub` is on your PATH there is nothing to do. Otherwise put the full path of the file `jdub` in the JDUB folder (`jdub.cmd` on Windows) into SAM's setting `JDUB_COMMAND`, for one person with the line `SAM_JDUB_COMMAND=...` in SAM's `env` file.
2. Press the helm button, then **Run local cluster**. SAM runs `jdub up --profile standard` (one node) and shows the lines it prints; the last one is `cluster ready`. A SAM that was made before the profiles were renamed asks for `A`, the first name of `standard`, which still works.
3. **Stop** runs `jdub down` (the data is kept). **Tear down** runs `jdub destroy` (the data volumes are kept; use `jdub destroy --purge` yourself to remove them).
4. In SAM's Browser, JDUB's guides appear as a favourite: SAM runs `jdub docs --path` and reads the Markdown files in the folder it prints.

## What each button gets today

| SAM runs | JDUB today |
| --- | --- |
| `jdub --version` | `jdub 0.1.0` |
| `jdub up --profile standard` | Works as described in [Start here](GETTING_STARTED.md) |
| `jdub down`, `jdub destroy` | Work. `destroy` makes no last backup and scales no apps down yet, because there are no apps and no backups until milestones M4 and M5 |
| `jdub docs --path` | Prints the folder of these guides on its first line |
| `jdub open pipeline --print` | Exits with 69 and says `jdub: open failed: the pipeline arrives with milestone M2 ...` |
| `jdub test run --project PATH --json` | Exits with 69 and says `jdub: test failed: testing an app on the cluster arrives with milestone M9 ...` |

When a command fails, SAM shows JDUB's own one-line message. An exit with 69 means that this JDUB does not have that part yet: SAM says so, and when it was testing an app it writes "not verified here" instead of asking the agent to fix the app. The contract between the two (the words SAM uses, the exit codes, the first line of each answer) is tested in both products.

## Where SAM finds its scanners

SAM's scans of your project, of the files you edit and of its own pipeline use the programs that JDUB's own pipeline runs (Gitleaks, Opengrep, Checkov and the others). They are JDUB's, so SAM carries none of them and never downloads one. `jdub tools install` puts them in one folder, each checked against its hash, and `jdub tools list` says what is there. With no network, `jdub tools install --from FOLDER` takes them from the folder of a JDUB release ([Installation](INSTALLATION.md) has the step). The folder is `jdub-ci` in your cache folder (`~/.cache/jdub-ci` on Linux), or the one that `CI_HOME` names. SAM's start command shows that folder to SAM read-only, and SAM puts its programs at the end of its program path, so a program that SAM's own image carries is used first. A scanner that is missing is answered with one line that says to get them with JDUB. SAM's own scanning guide says which scanner looks for what.

## If it does not work

Run the same command yourself in a terminal: SAM shows what it printed, so the message is the same. If SAM says the command is not installed, `JDUB_COMMAND` is not pointing at the file.
