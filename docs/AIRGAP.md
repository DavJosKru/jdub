# Air-gapped operation

JDUB works with no internet, always. Nothing in it reaches for the internet while it makes, runs, stops or removes a cluster. The one thing that needs a connection is fetching the files a cluster is made from, and that is a separate command that you run once, on a computer that has a connection, or not at all if someone gives you the files.

## What you will have at the end

A cluster made on a computer with no connection, and a way to check that it really had none.

## What you need first

The words of this page: a **seed** is the folder of everything a cluster is made from, a **builder** is a computer that has a connection and makes the seed, and the **lock** is the list of exact versions (and, after the first build, exact digests) that the seed is checked against. A **release folder** is a seed together with the JDUB program, an installer and a list of hashes, made so that one command sets everything up.

## What is in a seed

| File | What it is |
| --- | --- |
| `images.tar` | The container images of the cluster, saved as one archive: k3s, the registry, the object store and the DNS server |
| `k3s-airgap-images-amd64.tar.zst` (or `arm64`) | The system images k3s needs on its first start, taken from the k3s release and checked against the hash the release publishes |
| `SEED.json` | A list of the images with their digests, the SHA-256 and size of each file above, and what was and was not done to the images (`assurance`) |

By default the seed lives in the folder `seed` inside the state folder (`.jdub` in your home folder). `JDUB_SEED_DIR` puts it somewhere else, for example on a drive.

## What the seed promises, and what it does not

The seed promises that it is the same bytes every time and that nothing changed on the way: each image is pinned by digest, the k3s system images match the hash their release publishes, and `seed load` checks every file against `SEED.json`.

It does **not** promise that the images are safe. They are the upstream projects' own images, taken as shipped:

- **not scanned** for vulnerabilities, secrets or malware,
- **not hardened**,
- **no signature checked** (the upstream images are not verified against any signature), and
- **no evidence** written.

A release adds one promise to this, and only one: the files of a release folder, the seed among them, are listed with their hashes, and that list can be signed, so the installer can tell that the files are the ones the maintainer made. That says nothing about what is inside the images.

The first digest JDUB sees for a tag is the one it trusts from then on. Making every image pass those steps is the release gate, milestone M8, and nothing in JDUB does it yet. Until then do not describe a JDUB cluster as hardened or as running scanned images. `seed build`, `seed status` and `up` each say so, and `SEED.json` records it under `assurance`.

## Steps

1. **On the builder**, build the seed:

   ```
   ./jdub seed build
   ```

   It pulls each image, records its digest in the lock the first time, saves the archive, downloads the k3s system images and compares their hash with the one the release publishes. A later build pulls by digest, so a tag that was moved is refused instead of used. A download whose hash is wrong is removed.

2. **Carry the folder** the last line named (`the seed is in ...`) to the computer with no connection: a drive, a share, anything.

3. **On the offline computer**, load it:

   ```
   ./jdub seed load FOLDER
   ```

   Every file is checked against `SEED.json` first. One changed byte and nothing is loaded. Then the images are loaded into the container runtime and the system images are kept where `up` looks for them.

4. Check it, and make the cluster:

   ```
   ./jdub seed status
   ./jdub up
   ```

   When something is missing, `up` stops before it makes anything and says what is missing and which of the two commands fixes it.

A computer that has a connection does steps 1 and 3 in one go: `seed build` also leaves the seed where `up` looks for it.

**From a release folder instead.** When someone gives you a release folder, steps 1 to 3 are one command, run inside that folder: `bash jdub-setup.sh` checks every file, sets JDUB up and loads the seed. Then do step 4. [Installation](INSTALLATION.md) has the steps and says what the installer prints at each point.

## Proving that nothing needed the internet

- `./jdub up --isolated` puts the cluster on a network that has no way out. No port can then be published on your computer, so no kubeconfig is written, and `./jdub kubectl get nodes` is how you look at it.
- `./jdub accept` does the same for a whole run, and then tries to reach an address on the internet from inside a node (`JDUB_PROBE_URL`). The check passes only when that fails. If the image has no `wget`, the check says SKIP and does not claim a pass.
- `./jdub lint` fails when any file other than the seed builder imports a network module, and when an image in the lock has no fixed tag. That guards the promise for every later change.

## What this does not cover yet

- The container runtime and Python themselves must already be installed. JDUB does not install them, and the installer of a release does not either. Milestone M1b plans to change that (see [Installation](INSTALLATION.md)).
- Later milestones add more to the seed (the deployment pipeline, the gateway, the Core apps). Each arrives with its own entry in the lock and in the seed, and with its own check here.
- On a network with no way out a node has no default route, and k3s needs one: it waits 60 seconds for one and then ends (the first `./jdub accept` showed exactly that). JDUB gives each node a route that leads nowhere (`ip route add default dev eth0`) right after it starts, every time it starts. With that route one node and three nodes came up on such a network, the first of three could be stopped and taken back, and a node could not reach an address on the internet (the acceptance run of 2026-11-15). If `./jdub up` works and `./jdub up --isolated` does not, say so with the report.

## If it does not work

`the download of ... failed` means `seed build` was run on a computer with no connection: build the seed elsewhere and carry it. `... does not match its hash: the copy is damaged, so nothing was loaded` means the folder changed on the way: copy it again. [Troubleshooting](TROUBLESHOOTING.md) has the rest.
