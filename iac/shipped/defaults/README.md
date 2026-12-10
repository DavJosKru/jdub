# defaults

What a cluster is before any file of yours changes it. These files are the same kind as yours (`kind: config`, checked by `schemas/config.schema.json`), and they are the two lowest layers after the settings file:

| File | What it says |
| --- | --- |
| `base.yaml` | What every cluster gets: one node, the domain `jdub.localhost`, k3s in containers, and the three programs that run beside it (the image registry, the object store and the DNS) switched on |
| `profiles/standard.yaml` | One node, called "one node (logical)". The default |
| `profiles/local-dev.yaml` | Three nodes, called "three nodes (logical)": a logical high-availability cluster |

A profile is only a file of values. The profiles of real clusters (`development`, `staging`, `production` and `dsop`) arrive with milestone M7 as more files here. To change what a profile makes on your computer, write `iac/config/profiles/NAME.yaml` with the lines you want; a file of that name in `config` sits on top of this one.
