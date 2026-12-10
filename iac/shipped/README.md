# shipped

JDUB's own files. An update of JDUB replaces this folder, and a container may mount it read-only, so nothing here is meant to be edited: change a file in [../config](../config/README.md) instead.

| Folder | What it holds | State |
| --- | --- | --- |
| [defaults](defaults/README.md) | What every cluster starts from, and the two profiles of one computer | Built |
| [catalogue](catalogue/README.md) | Every program JDUB knows, what it gives and needs, and the rules that the fleet check holds a fleet to | Built |
| [modules](modules/README.md) | The OpenTofu modules: the machines of a cluster | `nodes-container` built; the rest M7 |
| [terragrunt](terragrunt/README.md) | The units that read the configuration and run the modules | The unit of the nodes built |
| [charts](charts/apps/README.md) | The Helm charts of the programs: `apps`, `lib` (the library chart they share) and `platform` | Milestones M2 to M5 |
| [workspaces](workspaces/README.md) | The workspaces of the development environment | Milestone M6 |

A unit never reads another unit, and a program never depends on the way another is installed: each unit reads the merged configuration and its own module or chart, so any one can be left out or swapped alone. `tests/test_iac.py` checks that no unit reads another.

Provider words (the names of a cloud's services) may appear only in a module that is an adapter for that provider. `./jdub lint neutral` checks the rest of this folder.
