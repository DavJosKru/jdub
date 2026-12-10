"""The post-quantum setting: what the check says about it, from what the rules know of each tool, and nothing it has not been shown."""
from __future__ import annotations

from jdub.fleet.facts import Facts


def quantum_notes(facts: Facts) -> None:
    """Say what crypto.quantum cannot promise in this fleet: FIPS mode, the impact level and classical.

    Notes, not errors, because a site may choose each of these and decision 30 says why each is open.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        None.
    """
    fleet, notes = facts.fleet, facts.out.notes
    mode = fleet["crypto"]["quantum"]
    if mode == "hybrid" and fleet["nodes"]["fips"]:
        notes.append("crypto.quantum is hybrid and nodes.fips is true: the FIPS build of a program may not offer the post-quantum group (Istio's FIPS policy and its post-quantum policy "
                     "are separate values of one setting, and Red Hat says post-quantum is not available in FIPS mode), so hybrid may not reach every channel on these machines "
                     "(decision 30, question 3)")
    if mode == "hybrid" and fleet["fleet"]["level"] == "il6":
        notes.append("crypto.quantum is hybrid at il6: CNSA 2.0 asks for ML-KEM-1024 and allows hybrid only where NSA recommends it, and the hybrid words are ML-KEM-768 "
                     "(libreswan 5.4 and OpenSSH have no 1024), so this does not meet it (decision 30, question 2)")
    if mode == "classical":
        notes.append("crypto.quantum is classical: nothing is set against a future quantum computer, so traffic recorded now can be read later, and a program built with Go 1.24 or later "
                     "may still offer the hybrid group by itself; the Department of War asks for approval before post-quantum is used, which is the usual reason for classical (decision 30)")
