# Layout of the repository

One repository, one command (`jdub`, with `jdub.cmd` for Windows). Python 3.10 or newer, standard library only. The folders follow decision 7 of the design record; those that are empty hold a README that says which milestone fills them.

| Path | What it holds | Milestone |
| --- | --- | --- |
| `jdub`, `jdub.cmd` | The wrappers: find Python and the folder, run `python -m jdub`. `jdub` keeps LF and the execute flag, `jdub.cmd` keeps CRLF | M1 |
| `src/jdub/` | The program. `cli.py` reads the words; `lifecycle.py` is up, down, destroy and kubectl; `cluster.py` and `ops.py` say what the machines are and how to wait for them; `seed.py` is the only module that uses the network; `status.py`, `measure.py` and `accept.py` report; `runtime.py` drives Docker or Podman and `runtime_fake.py` stands in for them | M1 |
| `src/jdub/nodes/` | The `nodes` contract, the container adapter (CaiN) and the in-memory adapter; see [NODES.md](NODES.md) | M1 |
| `src/jdub/lint/` | The checks of `jdub lint`: neutral, airgap, names, docs, schemas, pin and standards | M0, and `standards` with decision 22 |
| `src/jdub/standards/` | The code behind the apps page and the standards page: it reads `docs/data`, checks it (`check.py`, `check_fedramp.py`) and writes the two pages (`render_apps.py`, `render_standards.py`, `render_families.py`); see [STANDARDS_DATA.md](STANDARDS_DATA.md) | Decision 22 |
| `vars/` | `jdub.env` (every setting, each with a comment), `lint.env`, `codestyle.env` | M0 |
| `bundles/lock.json` | The versions of every image and file JDUB runs, and their digests once pinned | M1 |
| `live/A/profile.yaml` | Profile A: a values file, with its variants | M1 |
| `schemas/` | JSON Schemas for `profile` (used now) and `jdub`, `app`, `workspace` (drafts for M7, M5 and M6) | M0 |
| `examples/` | One valid file of each kind, checked against its schema | M0 |
| `pipelines/` | The shared pipeline (pinned) and JDUB's definition of which jobs it uses; see [PIPELINES.md](PIPELINES.md) | M0 |
| `scripts/` | `codecheck.py`, `docscan.py` and `commentscan.py` (copied from SAM, hashes in `FROM_SAM.txt`) and `pin_pipeline.py`; `gen_standards.py`, which writes the apps and standards pages from `docs/data`, and `build_nist_extract.py`, which makes NIST's extract from files carried in; and `spikes/windows-wsl/`, a probe for M1b that asks a Windows PC what it allows and removes what it made (see [decision 18](EVALUATION.md)) | M0, M1b |
| `tests/` | Unit, contract and process tests; `run_all.py` runs every file and lists any that were skipped | M0 |
| `docs/` | The user guides, and `docs/dev/` these notes. `APPS.md` and `STANDARDS.md` are made from `docs/data` and are never edited by hand | M0 |
| `docs/data/` | Six data files: the apps by level, the FedRAMP reading, the list of links, and extracts of NIST SP 800-53 Rev 5.2.0, the DoD DevSecOps guidebook and ISO/IEC 27002:2022 | Decision 22 |
| `ci-out/` | What checks and the acceptance run write on this machine (never committed) | M1 |
| `core/`, `lib/`, `modules/`, `overlays/`, `platform/`, `workspaces/` | Empty on purpose; each has a README with its milestone | M2 to M7 |

Where JDUB keeps things on a computer: the **state folder** (`JDUB_STATE_DIR`, by default `.jdub` in the home folder) holds `seed/`, and for each cluster `NAME/secrets.json` (made once, mode 600 where the system has modes), `NAME/cluster.json` (the variant the cluster was made as, so later commands need no `--profile`) and `NAME/kubeconfig`. Nothing is written to the repository except `bundles/lock.json` (when a builder pins digests) and `ci-out/`.

Everything JDUB makes in the container runtime is named after the cluster and labelled `io.jdub.managed=true`, `io.jdub.cluster=NAME` and `io.jdub.role=ROLE`, and JDUB only ever finds and removes things by those labels.
