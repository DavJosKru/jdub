"""JDUB, "Just Works Kubernetes Deployments": a platform that makes a cluster on a laptop or on machines you supply, with no internet needed.

This package is the `jdub` program. Milestone M1 (the walking skeleton) is what exists: the laptop cluster of Profile A, made of containers.
Standard library only, Python 3.10 or newer.
"""
from __future__ import annotations

VERSION = "0.1.0"
MILESTONE = "M1"


class JdubError(Exception):
    """Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is."""
