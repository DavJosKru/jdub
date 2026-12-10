# pipelines

`shared/` is the pipeline JDUB shares with SAM, copied as it is and pinned by hash (`shared/PINNED`). `definition.yaml` says which of its jobs JDUB uses and, for each one it does not, why not. JDUB runs the fourteen it uses with its own engine (`./ci/run.sh`, `src/jdub/ci`) on your computer and on a forge, and writes the files for GitHub, Gitea and GitLab from this folder. See `docs/dev/PIPELINES.md`.
