# config

Your files. This is the only folder of JDUB that you edit, and an update of JDUB never changes it. It holds this page and nothing else until you write a file; every file is optional, and with none you get the cluster JDUB has always made.

| File | What it changes |
| --- | --- |
| `all.yaml` | Every cluster on this computer |
| `profiles/NAME.yaml` | Every cluster of the profile `NAME`. A file here also makes a profile of your own |
| `clusters/NAME/cluster.yaml` | The cluster `NAME`: its profile, its nodes, domain, ports and network, which programs are on, which program does each job, and any line of the settings file for this cluster only |
| `clusters/NAME/apps/PROGRAM.yaml` | One program, in the cluster `NAME` only: on or off, and its settings. The file is named after the program and holds the lines that would sit under that program in `cluster.yaml` |
| `overlays/` | Changes that nothing above offers (milestone M5) |

A later file in that list wins over an earlier one, line by line; the shipped defaults are under all of them, and an environment variable or a flag is over all of them.

```
./jdub config init NAME             write clusters/NAME/cluster.yaml, every line commented out
./jdub config show NAME             every value of the cluster, and the file it comes from
./jdub config check                 read every file here and list every problem
./jdub config path                  where this folder is
```

The guide [Cluster configuration](../../docs/CONFIG.md) says what every line does. [examples/config.yaml](../../examples/config.yaml) is a complete cluster file.

Keep this folder in Git: it is the definition of your clusters. To keep it outside the JDUB folder, for example when JDUB runs from a container or a folder you replace on every update, set `JDUB_CONFIG_DIR` to the folder where it is.
