# charts/apps

The programs of the cluster (policy, metrics, logs, runtime security, identity), one folder each with its chart, its default values and its tests, arrive with milestone M5. This folder is empty on purpose until then.

What you write for a program in `iac/config` (`programs: NAME: settings:`, or `clusters/NAME/apps/NAME.yaml`) is what its chart will be given as values, merged layer by layer.
