"""A reader for the nftables files that `jdub fleet render` writes, so that a test can say what the rules do with a packet instead of trusting them."""
from __future__ import annotations

import fnmatch
import ipaddress
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

TOKEN = re.compile(r'"[^"]*"|\{[^}]*\}|\S+')
Machine = Tuple[str, str]


@dataclass(frozen=True)
class Packet:
    """One packet to try: who sends it (None for a pod or for the outside), who gets it, and what it is."""

    src: Optional[Machine]
    dst: Machine
    proto: str = "tcp"
    dport: int = 0
    sport: int = 0
    icmp: str = ""
    iif: str = "eth0"
    ct: str = "new"
    addr: str = ""


@dataclass
class Rule:
    """One line of a chain: what a packet must be to match it, and what it does then."""

    tests: List[Callable[[Packet], bool]]
    verdict: str
    text: str


@dataclass
class Chain:
    """A chain with its policy and its rules, in the order that decides."""

    policy: str = "accept"
    rules: List[Rule] = field(default_factory=list)

    def verdict(self, pkt: Packet) -> str:
        """Say what the chain does with a packet: the verdict of the first rule that matches, else the policy.

        Inputs:
            pkt: the packet.
        Returns:
            accept or drop.
        Calls:
            None.
        """
        for rule in self.rules:
            if all(test(pkt) for test in rule.tests):
                return rule.verdict
        return self.policy


def member(name: str, machine: Optional[Machine]) -> bool:
    """Say whether a machine is in one of the sets of the inventory: members_, ops_ or edge_ and a segment.

    Inputs:
        name: the name of the set.
        machine: (segment, role), or None for something that is no machine of the fleet.
    Returns:
        True when it is.
    Calls:
        ValueError
    """
    kind, _, seg = name.partition("_")
    if machine is None:
        return False
    wanted = {"members": machine[0] == seg, "ops": machine == (seg, "ops"), "edge": machine == (seg, "worker")}
    if kind not in wanted:
        raise ValueError(f"the set {name} is none of members_, ops_ or edge_")
    return wanted[kind]


def values(token: str) -> List[str]:
    """Split a value that is one word or a list in braces.

    Inputs:
        token: the text after a match word.
    Returns:
        The items, without quotes.
    Calls:
        None.
    """
    inner = token[1:-1] if token.startswith("{") else token
    return [item.strip().strip('"') for item in inner.split(",")]


def compile_rule(text: str) -> Rule:
    """Read one rule of the forms the renderer writes.

    Inputs:
        text: the line.
    Returns:
        The Rule. A word that the renderer does not write is an error, so that a new form is not read as something else.
    Calls:
        TOKEN.findall
        values - Split a value that is one word or a list in braces.
        fnmatch.fnmatch - matches a name against a wildcard
        address - Make the test for an address match: a set of the inventory, or a list of ranges.
        ValueError
        Rule - One line of a chain: what a packet must be to match it, and what it does then.
    """
    words, tests, verdict, at = TOKEN.findall(text), [], "", 0
    while at < len(words):
        word = words[at]
        if word in ("accept", "drop"):
            verdict, at = word, at + 1
        elif word == "comment":
            at += 2
        elif word == "ct" and words[at + 1] == "state":
            states = set(values(words[at + 2]))
            tests.append(lambda p, s=states: p.ct in s)
            at += 3
        elif word == "iifname":
            names = values(words[at + 1])
            tests.append(lambda p, n=names: any(fnmatch.fnmatch(p.iif, name) for name in n))
            at += 2
        elif word == "ip" and words[at + 1] in ("saddr", "daddr"):
            tests.append(address(words[at + 1], words[at + 2]))
            at += 3
        elif word in ("tcp", "udp") and words[at + 1] in ("dport", "sport"):
            ports = [int(value) for value in values(words[at + 2])]
            tests.append(lambda p, w=word, d=words[at + 1], n=ports: p.proto == w and (p.dport if d == "dport" else p.sport) in n)
            at += 3
        elif word == "meta" and words[at + 1] == "l4proto":
            tests.append(lambda p, w=words[at + 2]: p.proto == w)
            at += 3
        elif word == "icmp" and words[at + 1] == "type":
            kinds = values(words[at + 2])
            tests.append(lambda p, k=kinds: p.proto == "icmp" and p.icmp in k)
            at += 3
        else:
            raise ValueError(f"the reader does not know this rule: {text}")
    if not verdict:
        raise ValueError(f"a rule without a verdict: {text}")
    return Rule(tests=tests, verdict=verdict, text=text)


def address(side: str, value: str) -> Callable[[Packet], bool]:
    """Make the test for an address match: a set of the inventory, or a list of ranges.

    Inputs:
        side: saddr or daddr.
        value: @name, or ranges in braces.
    Returns:
        The test. A range is tried against the address of the packet, which only a pod has.
    Calls:
        member - Say whether a machine is in one of the sets of the inventory: members_, ops_ or edge_ and a segment.
        ipaddress.ip_network
        values - Split a value that is one word or a list in braces.
        ipaddress.ip_address
    """
    if value.startswith("@"):
        return lambda p: member(value[1:], p.src if side == "saddr" else p.dst)
    nets = [ipaddress.ip_network(item) for item in values(value)]
    return lambda p: bool(p.addr) and side == "saddr" and any(ipaddress.ip_address(p.addr) in net for net in nets)


def read(text: str) -> Dict[str, Chain]:
    """Read a file the renderer wrote into its chains.

    Inputs:
        text: the file.
    Returns:
        The chains by name.
    Calls:
        re.match - matches a pattern at the start of text
        Chain - A chain with its policy and its rules, in the order that decides.
        compile_rule - Read one rule of the forms the renderer writes.
        ValueError
    """
    chains: Dict[str, Chain] = {}
    current: Optional[Chain] = None
    in_set = False
    for raw in text.splitlines():
        line = raw.strip()
        named, hook = re.match(r"chain ([a-z]+) \{$", line), re.match(r"type filter hook [a-z]+ priority filter; policy (accept|drop);$", line)
        if not line or line.startswith("#") or line.startswith(("table ", "flush ")):
            continue
        if line.startswith("set ") or in_set:
            in_set = line != "}"
        elif named:
            current = chains.setdefault(named[1], Chain())
        elif hook and current is not None:
            current.policy = hook[1]
        elif line == "}":
            current = None
        elif current is not None:
            current.rules.append(compile_rule(line))
        else:
            raise ValueError(f"the reader does not know this line: {line}")
    return chains


def delivered(sets: Dict[Machine, Dict[str, Chain]], pkt: Packet) -> bool:
    """Say whether a packet gets from its sender to its receiver.

    It goes through the rules of the machines on its way.

    The sender's output chain, the forward chain of the ops host of each end that is not itself an ops host when the ends are in two segments, and the receiver's
    input chain. A sender that is no machine (a pod, or something outside) has no output chain.

    Inputs:
        sets: the chains of each kind of machine, by (segment, role).
        pkt: the packet.
    Returns:
        True when no chain on the way drops it.
    Calls:
        None.
    """
    if pkt.src is not None:
        if sets[pkt.src]["output"].verdict(pkt) == "drop":
            return False
        if pkt.src[0] != pkt.dst[0]:
            for end in (pkt.src, pkt.dst):
                if end[1] != "ops" and sets[(end[0], "ops")]["forward"].verdict(pkt) == "drop":
                    return False
    return sets[pkt.dst]["input"].verdict(pkt) == "accept"


def arrives(sets: Dict[Machine, Dict[str, Chain]], pkt: Packet) -> bool:
    """Say whether the receiver's own input chain lets a packet in, whatever the sender's rules are.

    Inputs:
        sets: the chains of each kind of machine, by (segment, role).
        pkt: the packet.
    Returns:
        True when the receiver accepts it.
    Calls:
        None.
    """
    return sets[pkt.dst]["input"].verdict(pkt) == "accept"


def leaves(sets: Dict[Machine, Dict[str, Chain]], pkt: Packet) -> bool:
    """Say whether the sender's own output chain lets a packet out, whatever the receiver's rules are.

    Inputs:
        sets: the chains of each kind of machine, by (segment, role).
        pkt: the packet.
    Returns:
        True when the sender is a machine of the fleet and sends it, or is not and so has no rules.
    Calls:
        None.
    """
    return pkt.src is None or sets[pkt.src]["output"].verdict(pkt) == "accept"


def passes(sets: Dict[Machine, Dict[str, Chain]], pkt: Packet) -> bool:
    """Say whether the forward chain of each of the two ops hosts lets a packet between two segments by.

    Inputs:
        sets: the chains of each kind of machine, by (segment, role).
        pkt: the packet.
    Returns:
        True when both do, or when the packet stays in one segment or comes from outside.
    Calls:
        None.
    """
    if pkt.src is None or pkt.src[0] == pkt.dst[0]:
        return True
    return all(sets[(seg, "ops")]["forward"].verdict(pkt) == "accept" for seg in (pkt.src[0], pkt.dst[0]))
