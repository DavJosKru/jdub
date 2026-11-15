# Working with SAM

SAM and JDUB are two products. SAM is the assistant; JDUB is the platform it can deploy to. SAM never reaches inside JDUB: it only calls the `jdub` command, and only when you press a button or an app is tested. JDUB works without SAM, and SAM works without JDUB.

## What you will have at the end

SAM's helm button starts a local JDUB cluster, stops it and tears it down, and shows JDUB's guides in its Browser.

## What you need first

JDUB installed as in [Installation](INSTALLATION.md), with a seed ready ([Air-gapped operation](AIRGAP.md)), and SAM with its JDUB view switched on (it is on by default).

## Steps

1. Tell SAM where the command is. If `jdub` is on your PATH there is nothing to do. Otherwise put the full path of the file `jdub` in the JDUB folder (`jdub.cmd` on Windows) into SAM's setting `JDUB_COMMAND`, for one person with the line `SAM_JDUB_COMMAND=...` in SAM's `env` file.
2. Press the helm button, then **Run local cluster**. SAM runs `jdub up --profile A` and shows the lines it prints; the last one is `cluster ready`.
3. **Stop** runs `jdub down` (the data is kept). **Tear down** runs `jdub destroy` (the data volumes are kept; use `jdub destroy --purge` yourself to remove them).
4. In SAM's Browser, JDUB's guides appear as a favourite: SAM runs `jdub docs --path` and reads the Markdown files in the folder it prints.

## What each button gets today

| SAM runs | JDUB today |
| --- | --- |
| `jdub --version` | `jdub 0.1.0` |
| `jdub up --profile A` | Works as described in [Start here](GETTING_STARTED.md) |
| `jdub down`, `jdub destroy` | Work. `destroy` makes no last backup and scales no apps down yet, because there are no apps and no backups until milestones M4 and M5 |
| `jdub docs --path` | Prints the folder of these guides on its first line |
| `jdub open pipeline --print` | Fails with `jdub: open failed: the pipeline arrives with milestone M2 ...` |
| `jdub test run --project PATH --json` | Fails with `jdub: test failed: testing an app on the cluster arrives with milestone M9 ...` |

When a command fails, SAM shows JDUB's own one-line message. The contract between the two (the words SAM uses, the exit codes, the first line of each answer) is tested in both products.

## If it does not work

Run the same command yourself in a terminal: SAM shows what it printed, so the message is the same. If SAM says the command is not installed, `JDUB_COMMAND` is not pointing at the file.
