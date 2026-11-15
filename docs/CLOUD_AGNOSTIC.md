# Cloud agnostic by design

JDUB is built so that nothing above the machines knows what the machines are. A laptop cluster and a production cluster are the same design; only the thing that produces the machines differs.

## What you will have at the end

You know what is built of this today, what is only a design, and how the rule is enforced.

## The idea

A node in Kubernetes is a machine that runs the node software. JDUB asks one small interface, called `nodes`, for machines, and a machine is only this: a name, a role, an address, a way to run commands on it, and disks. Everything above the interface (installing Kubernetes, waiting for it, reading its state, the helper services) is written against that and nothing below it.

| Where the machines are | Adapter | Way to run commands | Built |
| --- | --- | --- | --- |
| Containers on this computer (CaiN) | `container` | `exec` into the container | Yes, milestone M1 |
| Machines you supply (virtual or physical) | `ssh` | SSH | No, milestone M7 |
| Machines on a cloud account | `aws` first | SSH | No, milestone M7 |

So moving from one cloud to another means changing the adapter and nothing else; a second adapter is what proves that, and none exists yet. Until one does, this is the design's promise and not a measured fact.

## What is enforced today

- **The contract test.** Every adapter must pass the same test: it makes machines, finds them again, stops and starts them, runs commands only on running ones, keeps disks when machines are removed, and reports memory only for running ones. The container adapter passes it, and so does an in-memory one used by the tests.
- **The provider-neutral check.** `./jdub lint neutral` fails when a file above the adapters names a cloud provider. A planted provider name is how that check is tested. Only an adapter may name its provider.
- **No provider services.** The design uses machines, disks and a private network, and nothing a provider sells on top (no managed Kubernetes, load balancer, managed database or cloud DNS).

## If it does not work

A failure of the check names the file and the line. Move the provider-specific part into the adapter, or use the neutral words of the interface.
