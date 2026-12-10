"""The renderer: what `jdub fleet render` writes from two files that passed the check, the same way every time.

The check says the two files agree with each other. The renderer turns them into what each cluster and each machine is given: node-group variables,
host firewall rules, the names the cluster's DNS answers, the front door, the policies and one values file for each program that runs. Nothing here
reaches a machine or a cluster: it writes files into one folder, with a manifest, so that a change can be read in Git before it is applied.
"""
