#!/usr/bin/env bash
# ./ci/run.sh COMMAND: JDUB's own pipeline, the checks that a forge (GitHub, Gitea or GitLab) runs on every push. The same command runs on this
# computer and on a forge, so a run that failed there is repeated and fixed here. It is `./jdub ci COMMAND`; the commands are:
#   list      the jobs, their stages and modes (list --all: the jobs of the shared pipeline that JDUB does not run, and why)
#   tools     put the pipeline's tools on this computer, or just the ones named (the jobs do this themselves when they need one)
#   job NAME  run one job the way a forge does: exit 0 passed, 1 a gate job failed, 2 a report job found problems (a warning), 127 a tool is missing
#   pipeline  run every job in the order of the stages, then the gate (pipeline NAME... runs only those jobs)
#   --image   after job, pipeline, list or status: also the jobs that scan the images a release carries (they need Docker and a network)
#   gate      judge the results of the jobs: ci-out/gate.json and ci-out/gate.md
#   status    how the last run went
#   export    write the files of the forges from the definition: export github|gitea|gitlab|all (export --check: are they up to date)
#   check     is the definition sound and are the exported files up to date
# Settings: vars/ci.env. The definition: pipelines/shared/pipeline.env and pipelines/definition.yaml. Guide: docs/dev/PIPELINES.md.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ "$#" -eq 0 ] || [ "$1" = "help" ] || [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
    sed -n '2,13p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    exit 0
fi
exec "$here/../jdub" ci "$@"
