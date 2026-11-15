# pipelines

`shared/` is the pipeline JDUB shares with SAM, copied as it is and pinned by hash (`shared/PINNED`). `definition.yaml` says which of its jobs JDUB uses and why not, for each one it does not. The job scripts and the generated files for GitHub, GitLab and Gitea arrive with milestone M2. See `docs/dev/PIPELINES.md`.
