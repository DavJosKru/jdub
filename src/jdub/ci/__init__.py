"""JDUB's own pipeline: the jobs of the pipeline it shares with SAM, run on this computer or on a forge (GitHub, GitLab or Gitea).

pipelines/shared/pipeline.env is the one definition (the stages, the jobs, how each runs) and pipelines/definition.yaml says which jobs JDUB uses.
table.py reads them, tools.py puts the pinned programs on the machine (pin.py pins them), jobs.py runs the checks, e2e.py the jobs that look at a running cluster,
image.py builds JDUB's own image and scans it, neuvector.py scans each image that a release carries, run.py runs jobs in order and judges the results,
export.py writes the files that the forges read, and cli.py is the command `jdub ci`, which ./ci/run.sh starts.
"""
from __future__ import annotations

OUT = "ci-out"                       # the folder of the reports and logs of a run
RESULTS = "pipeline"                 # inside it: one result file for each job
LOGS = "logs"                        # inside it: one log for each job
