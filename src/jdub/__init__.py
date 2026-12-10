"""JDUB, "Just Works Kubernetes Deployments": a platform that makes a cluster on a laptop or on machines you supply, with no internet needed.

This package is the `jdub` program. Milestone M1 (the walking skeleton) is what exists: the two profiles on a laptop, standard and local-dev, made of containers.
Standard library only, Python 3.10 or newer.
"""
from __future__ import annotations

VERSION = "0.1.0"
MILESTONE = "M1"


NOT_YET = 69       # the exit status of a command that belongs to a later milestone (sysexits.h calls it EX_UNAVAILABLE): not a failure, "this JDUB does not have that yet"


class JdubError(Exception):
    """Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is."""


class NotYet(JdubError):
    """A command that exists only so that SAM's buttons get an honest line: it belongs to a later milestone, and the message says which."""
