# catalogue

Two data files, read by `./jdub fleet check`, `./jdub fleet render` and the check of every file in `iac/config`.

- `catalogue.yaml` lists every program JDUB knows, one line each: the kinds of cluster it is made for, what it provides, what it needs and which settings a fleet may give it. The names in it are the names that `programs:` and `capabilities:` may use in your files, and each job (`object-store`, `registry`, `dns` ...) has one program, because one tool does one job.
- `rules.yaml` holds what the check of the fleet files knows besides the files themselves: the kinds of cluster, the limits with where each comes from, what a provider can do, the pod and service ranges of each distribution, the names every cluster's DNS keeps for itself, and the words that name a cloud service.

`docs/dev/FLEET.md` says what is and is not checked. A line added to `catalogue.yaml` is a program that your own files can name at once; installing it is the work of its chart, in [../charts](../charts/apps/README.md).
