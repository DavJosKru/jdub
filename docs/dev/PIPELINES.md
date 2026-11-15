# The pipeline JDUB shares with SAM

Decision 8 of the design record says that SAM and JDUB run one pipeline definition, so that a change to the gate reaches both. This page says what M0 did of that, and how to move it on.

## What is in the repository

| Path | What it is |
| --- | --- |
| `pipelines/shared/pipeline.env` | SAM's pipeline definition, copied as it is: stages, jobs, modes |
| `pipelines/shared/ci-tools.lock` | The versions of the tools the jobs run, copied as it is |
| `pipelines/shared/PINNED` | The SHA-256 of each of the two files |
| `pipelines/definition.yaml` | JDUB's own list of the shared jobs: each one `use: true` with its stage, or `use: false` with the reason |

## What is checked

`./jdub lint pin` fails when a shared file differs from its hash, when a file was added or removed without being pinned, when a shared job is missing from the definition, when the definition lists a job the shared file does not have, when a job's stage differs, and when a job is switched off with no reason. So a job SAM adds cannot be missed, and nothing in the shared files changes without a person re-pinning it. `tests/test_lint.py` plants each of these and checks that it is found, and `tests/test_sam_contract.py` compares the shared files with SAM's own when SAM's repository is next to this one.

## What is not done

The job scripts (SAM's `ci` folder) are **not** copied: the pin covers the definition only. They arrive with milestone M2, when the definition's own schema is agreed and a runner exists. The toolbox image that would run the jobs, and a first run through the shared gate, are not built, so the M0 test "the skeleton image passes the shared gate" has not run. `e2e-sam` is switched off in the definition with that reason: it tests SAM's own terminal, and JDUB's end-to-end test is `jdub accept` until M2 agrees one.

## Taking a newer pipeline from SAM

1. Copy SAM's new `pipeline.env` and `ci-tools.lock` over the files in `pipelines/shared/`.
2. Add any new job to `pipelines/definition.yaml`.
3. Run `python3 scripts/pin_pipeline.py` and read the difference in Git before committing it.
4. Run `./jdub lint pin`.
