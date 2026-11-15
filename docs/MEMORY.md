# Memory

JDUB has to run on a small laptop, so what it uses is measured and written down instead of guessed. The aim is that the whole platform fits in 6 GB while idle. That number is `JDUB_MEMORY_TARGET_MB`; it is a target taken from the design, and **nothing has been measured on a real machine yet**.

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
memory in use by jdub-a (idle)
  jdub-a-node-1    server           NNN.N MiB
  jdub-a-registry  registry          NN.N MiB
  jdub-a-garage    object-store      NN.N MiB
  jdub-a-dns       dns               NN.N MiB
  total                             NNN.N MiB
  budget for the whole platform      6144 MiB
  left for what arrives with M2 to M5  NNNN.N MiB
```

## The figures

| What | Measured |
| --- | --- |
| One node (A1), idle | not measured yet |
| Three nodes (A3), idle | not measured yet |
| Helper containers | not measured yet |

The real figures arrive with the first run of `./jdub accept` on a real computer: the report keeps the idle table. The figures the stand-in runtime prints in tests are made up and are never shown here.

## If the cluster does not fit your computer

- Give the container runtime more memory: Docker Desktop's Settings, Resources on a Mac, and the `.wslconfig` file on Windows ([Installation](INSTALLATION.md)).
- Use one node (`A1`) rather than three.
- `JDUB_OPS_MEMORY_MB` limits each helper container (256 by default).
- The warning at `up` (`the runtime offers N GB ...`) comes from `JDUB_MIN_MEMORY_MB`.
