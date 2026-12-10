# The nodes contract

An adapter's only job is to produce machines. Everything above it (the cluster module, the helper services, `up`, `status`, `measure`, the acceptance run) is written against `jdub.nodes.contract.Nodes` and nothing below it, so that a laptop cluster and a production cluster are the same design.

## What a machine is

A `Machine` has a name, a role (`server`, `agent`, `registry`, `object-store`, `dns`), a state (`running` or `stopped`), an address on the cluster's private network (empty while stopped), an `Access` (`exec` on the container's name for a container, `ssh` to an address for a virtual machine), its disks, and the host ports it answers on.

A `Spec` is the request for one: name, role, image, command, environment, files to put in before it starts (contents, or a path on this computer for large ones), disks, ports, a memory limit, and `hints`. Hints are neutral words (`privileged`, `tmpfs`, `ulimits`) that an adapter reads when it knows them and ignores when it does not; only the container adapter knows these three.

## The methods

`create(cluster, specs, start)` makes the cluster's private network and the machines that do not exist yet, and returns the machines in the order asked. Making what exists changes nothing. `machines`, `clusters()` (the names of the clusters that have machines on this computer, sorted; a cluster with only its disks left is not listed. `jdub clusters` and the commands that are given no name use it), `start`, `stop`, `destroy(cluster, purge)` (disks stay unless `purge`), `disks`, `run(machine, argv, timeout, stdin)` (only on a running machine), `put`, `logs` and `usage` (memory in bytes of the running machines, and only of those).

Every method is safe to repeat. That is what lets `up` be run again after a failure half way.

## The test every adapter must pass

`check_contract(adapter, cluster, specs)` in `contract.py` returns the list of problems it found, and an adapter passes when it returns none. It makes machines and checks the order of the answer, runs a command only on a running machine, stops and starts, checks that disks outlive the machines and are removed only on purge, that making twice changes nothing, that `usage` names exactly the running machines, and that `clusters` lists a cluster while it has machines and not after they are removed. `tests/test_nodes.py` runs it on the container adapter (on the fake runtime) and on the in-memory adapter, and runs it on adapters that are broken on purpose to show that each rule is really checked.

## Writing an adapter

1. Subclass `Nodes` in `src/jdub/nodes/NAME.py` and name it with `name = "NAME"`.
2. Add it to `adapter_for` in `src/jdub/nodes/__init__.py`, and its words to `WHERE` (the sentence `profile.describe` prints: "in containers", "on machines you supply").
3. Make it pass `check_contract`.
4. A provider word (an account name, a service name) may appear only in the adapter's own file and in `WHERE`. The check `jdub lint neutral` fails the build for one anywhere else under `src/jdub/*.py`, `src/jdub/fleet/`, `iac/shipped/charts/`, `iac/shipped/terragrunt/`, `iac/shipped/defaults/`, the catalogue and the cluster modules. The `nodes-*` modules of `iac/shipped/modules/` are the same adapters written for OpenTofu, and may name their substrate.

## Today

`container` (CaiN: Docker or Podman through their command line, see `src/jdub/runtime.py`), `fake` (in memory, for tests), and the names `ssh` and `aws`, which say that they arrive with milestone M7 when asked for.
