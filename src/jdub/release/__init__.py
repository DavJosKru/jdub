"""The release of JDUB: one folder of files that a person downloads, checks and installs on a computer with no internet.

`jdub release build` makes the folder from a seed that `jdub seed build` made: the program as one archive that carries no pipeline and no downloader, the
seed (cut into parts when a file is too big for a forge), the tools file (the programs and Python wheels that JDUB's own pipeline uses, so that the same tools
can be put on a computer with no internet), the installer, a manifest and the list of hashes. `jdub release check` reads such a folder the way the installer
does. build.py makes the folder, tools_part.py gathers, packs and reads the tools file, check.py reads the folder, cli.py is the command, and the installer
itself is installer/jdub-setup.sh.
"""
from __future__ import annotations

PROGRAM = "jdub-{version}.tar.gz"            # the program archive; it holds one folder, jdub-VERSION
MANIFEST = "RELEASE.json"                    # what the release is made of: the program, the seeds, their parts and hashes
SUMS = "SHA256SUMS"                          # the hash of every other file, in the form sha256sum -c reads
SIGNATURE = "SHA256SUMS.sig"                 # the signature of the list, made by cosign with no transparency log (a computer with no network can check it)
KEY = "cosign.pub"                           # the public key that checks the signature; its fingerprint is published apart from the release
TOOLS = "jdub-{version}-tools.tar"           # the tools file: programs as they were downloaded, the wheels of the Python tools and TOOLS.json (jdub tools install --from reads it)
INSTALLER = "jdub-setup.sh"                  # the installer, as it is named in the release
SEED_NAME = "jdub-{version}-seed-{arch}"     # the prefix of the files of the seed of one processor family
BUILDING = "BUILDING.txt"                    # left in the folder while a build works and taken away when it is done: a build that stopped halfway can be replaced
