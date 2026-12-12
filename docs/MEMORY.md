# Memory

JDUB has to run on a small laptop, so what it uses is measured and written down instead of guessed. The aim is that the whole platform fits in 6 GB while idle. That number is `JDUB_MEMORY_TARGET_MB`; it is a target taken from the design. The real measurements are below: one idle node with its helper containers used 554 MiB the first time and 677 MiB the second, and nothing has been measured for three nodes yet.

## What you will have at the end

A table of what each part of your cluster uses, and whether it fits the budget.

## Steps

1. Make the cluster and let it settle:

   ```
   ./jdub up
   ./jdub measure --settle
   ```

   `--settle` waits `JDUB_SETTLE_SECONDS` first, so that the figures are idle use and not the peak of starting up. Without it the table says "right now".

2. Read it. Each running machine has a row (the servers first, then the registry, the object store and the DNS server), then the total, the budget for the whole platform, and what is left for what the next milestones add. The command exits with 1 when the total is over the budget, and `--json` prints the same figures for a program.

An example of the shape, with made-up numbers that only show the layout:

```
memory in use by jdub-local (idle)
  jdub-local-node-1  server         NNN.N MiB
  jdub-local-registry  registry     NN.N MiB
  jdub-local-garage  object-store   NN.N MiB
  jdub-local-dns   dns              NN.N MiB
  total                             NNN.N MiB
  budget for the whole platform      6144 MiB
  left for what arrives with M2 to M5  NNNN.N MiB
```

## The figures

| What | Measured |
| --- | --- |
| One node (`standard`), idle | 529.9 MiB (the node container: k3s with CoreDNS and the local-path provisioner) |
| Three nodes (`local-dev`), idle | not measured yet |
| Helper containers | 24.2 MiB: registry 7.2, object store 4.9, DNS 12.1 |
| `standard` and the helpers together | 554.1 MiB of the 6144 MiB budget, which leaves 5589.9 MiB for what M2 to M5 add |

These come from `./jdub accept` on 2026-11-15 (17:16 UTC): Docker 29.8.0 inside WSL 2 on Windows, cgroup v1, 11.7 GB offered to containers, 8 processors, read from `docker stats` 60 seconds after the cluster was ready. That is one computer, so read them as a first figure, not a promise. The same check on 2026-12-11 (17:20 UTC, Docker 29.10.0, the same computer) gave 646.1 MiB for the node, 31.2 MiB for the helpers (registry 15.2, object store 4.8, DNS 11.2) and 677.3 MiB together, which leaves 5466.7 MiB; why that is higher than the first time has not been looked into. `./jdub accept` measures one node only. To see three, stop your own cluster (`./jdub down`), then run `./jdub up --profile local-dev --name three` and `./jdub measure --settle --name three`; two clusters that run at once need different `JDUB_API_PORT` and `JDUB_REGISTRY_PORT` settings. The report keeps the idle table. The figures the stand-in runtime prints in tests are made up and are never shown here.

## If the cluster does not fit your computer

- Give the container runtime more memory: Docker Desktop's Settings, Resources on a Mac, and the `.wslconfig` file on Windows ([Installation](INSTALLATION.md)).
- Use one node (`standard`) rather than three (`local-dev`).
- `JDUB_OPS_MEMORY_MB` limits each helper container (256 by default).
- The warning at `up` (`the runtime offers N GB ...`) comes from `JDUB_MIN_MEMORY_MB`.
