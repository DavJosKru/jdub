"""The fleet files: the rules and the catalogue hold together, the samples pass with the notes they should, the readers refuse what they must, and `jdub fleet check` says so."""
import copy
import ipaddress
import unittest

from tests import support
from jdub import JdubError, yamlish
from jdub.fleet import data, lints, network
from jdub.fleet.check import check
from jdub.fleet.effective import effective

REPO = support.REPO
NOTES = ["dev: its control plane has one member", "fleet.airgap is true and neuvector, opencost, soar are enabled", "crypto.quantum is hybrid and nodes.fips is true"]
ENABLED = {"mgmt": 46, "dsop": 49, "dev": 43, "staging": 44, "prod": 43}


class DataTests(unittest.TestCase):
    """The rules and the catalogue are read, checked against themselves, and refused when they do not hold together."""

    def setUp(self):
        """Make a lab with a copy of the files the rules are read from.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.lab = support.Lab(("vars", "schemas", "iac"))
        self.addCleanup(self.lab.close)

    def change(self, name, old, new):
        """Change one line of a file of the modules folder in the lab.

        Inputs:
            name: rules.yaml or catalogue.yaml.
            old: the text to find; it must be there once.
            new: what takes its place.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        path = self.lab.root / "iac" / "shipped" / "catalogue" / name
        text = path.read_text(encoding="utf-8")
        self.assertEqual(text.count(old), 1, old)
        path.write_text(text.replace(old, new), encoding="utf-8")

    def test_the_catalogue_holds_together(self):
        """Every need is met by some program, and every scope is a kind that exists.

        Every need of every program is met by another program, and every program is made for kinds of cluster that exist.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            data.load
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            self.assertGreater
            self.assertEqual
            data.integrity
            self.assertTrue
        """
        rules = data.load(support.repo_settings())
        self.assertGreater(len(rules.modules), 50)
        self.assertEqual(data.integrity(rules.modules, rules.remote), [])
        for name, module in rules.modules.items():
            self.assertTrue(module.scope <= set(rules.kinds), name)

    def test_the_programs_and_capabilities_the_checks_name_exist(self):
        """The programs and capabilities that the checks name in code are in the catalogue.

        The checks name a few programs and capabilities in their code; the catalogue must have each, or a rule would never fire.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            data.load
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            self.assertIn
            self.assertEqual
        """
        rules = data.load(support.repo_settings())
        provided = {cap for module in rules.modules.values() for cap in module.provides}
        for name in ("cluster-autoscaler", "keycloak", "soar", "metallb"):
            self.assertIn(name, rules.modules)
        for cap in ("gateway", "node-scaler", "gpu", "node-rotation", "edge-address", "siem", "identity-provider"):
            self.assertIn(cap, provided)
        self.assertEqual(set(rules.remote), {"siem", "identity-provider"})

    def test_a_need_that_no_program_provides_stops_the_run(self):
        """A program that needs what nobody provides stops the run.

        A program that needs something nobody provides is a mistake in JDUB, said with the program and the need.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.change - Change one line of a file of the modules folder in the lab.
            self.assertRaisesRegex
            data.load
        """
        self.change("catalogue.yaml", "gateway-api:         {provides: [gateway-api]}", "gateway-api:         {provides: [gateway-apis]}")
        with self.assertRaisesRegex(JdubError, "istio needs 'gateway-api', which no program provides"):
            data.load(self.lab.cfg)

    def test_a_line_with_a_key_it_may_not_have_stops_the_run(self):
        """A line of the catalogue has the keys the header lists and no others.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.change - Change one line of a file of the modules folder in the lab.
            self.assertRaisesRegex
            data.load
        """
        self.change("catalogue.yaml", "gateway-api:         {provides: [gateway-api]}", "gateway-api:         {provides: [gateway-api], provide: [x]}")
        with self.assertRaisesRegex(JdubError, "gateway-api: a line of the catalogue is a mapping with only these keys"):
            data.load(self.lab.cfg)

    def test_a_scope_that_is_no_kind_of_cluster_stops_the_run(self):
        """A program made for a kind of cluster that does not exist is refused, naming the kind.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.change - Change one line of a file of the modules folder in the lab.
            self.assertRaisesRegex
            data.load
        """
        self.change("catalogue.yaml", "chaos-mesh:          {scope: [development, staging]}", "chaos-mesh:          {scope: [development, nonesuch]}")
        with self.assertRaisesRegex(JdubError, "chaos-mesh: scope names nonesuch, which is no kind of cluster"):
            data.load(self.lab.cfg)

    def test_a_setting_that_names_a_shape_there_is_not_stops_the_run(self):
        """A setting written as the name of a shape needs the shape to exist.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.change - Change one line of a file of the modules folder in the lab.
            self.assertRaisesRegex
            data.load
        """
        self.change("catalogue.yaml", "settings: {retentionDays: days}}\n  alertmanager", "settings: {retentionDays: weeks}}\n  alertmanager")
        with self.assertRaisesRegex(JdubError, "prometheus: settings.retentionDays: 'weeks' is not one of the shapes"):
            data.load(self.lab.cfg)

    def test_a_limit_that_is_not_a_number_stops_the_run(self):
        """The limits of the rules are whole numbers.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.change - Change one line of a file of the modules folder in the lab.
            self.assertRaisesRegex
            data.load
        """
        self.change("rules.yaml", "node-days: 14 ", "node-days: soon ")
        with self.assertRaisesRegex(JdubError, "limits.node-days must be a whole number"):
            data.load(self.lab.cfg)

    def test_the_post_quantum_words_must_be_text_and_the_same_for_both_choices(self):
        """Each choice of crypto.quantum gives every tool the same list of words, and each word is text.

        A word that one choice has and the other lacks stops the run, and so does a number where a release is written as text.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.change - Change one line of a file of the modules folder in the lab.
            self.assertRaisesRegex
            data.load
            self.lab.close
            self.setUp - Make a lab with a copy of the files the rules are read from.
        """
        self.change("rules.yaml", "    secrets-recipients: age             # age's classical recipients, which start with age1\n", "")
        with self.assertRaisesRegex(JdubError, "hybrid and classical must give the same words"):
            data.load(self.lab.cfg)
        self.lab.close()
        self.setUp()
        self.change("rules.yaml", '    go: "1.24" ', "    go: 1.24 ")
        with self.assertRaisesRegex(JdubError, "every word under quantum must be text"):
            data.load(self.lab.cfg)

    def test_the_guide_has_each_tool_of_the_rules_with_its_oldest_release_and_each_word(self):
        """The guide on post-quantum protection has each tool of the rules with its release, and each word.

        The rules and the guide say the same, so that a release or a word cannot change in one and stay in the other.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            data.load
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            self.assertEqual
            self.assertIn
        """
        text = (REPO / "docs" / "POST_QUANTUM.md").read_text(encoding="utf-8")
        names = {"go": "Go", "istio": "Istio", "kubernetes": "Kubernetes", "libreswan": "libreswan", "nss": "NSS", "openssh": "OpenSSH", "openbao": "OpenBao", "sops": "SOPS", "age": "age"}
        rules = data.load(support.repo_settings())
        needs, hybrid = rules.quantum["needs"], rules.quantum["hybrid"]
        self.assertEqual(sorted(needs), sorted(names))
        for tool, release in needs.items():
            self.assertIn(f"{names[tool]} {release}", text, tool)
        for key, word in hybrid.items():
            self.assertIn("age1pq1" if key == "secrets-recipients" else word, text, key)

    def test_the_names_of_the_name_servers_are_reserved_up_to_the_limit(self):
        """A zone keeps edge, ops and the names ns1 up to the limit for itself, and no other name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            data.load
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            self.assertEqual
            self.assertNotIn
        """
        rules = data.load(support.repo_settings())
        self.assertEqual(rules.limits["name-servers"], 8)
        self.assertEqual(sorted(rules.reserved), sorted(["edge", "ops"] + [f"ns{number}" for number in range(1, 9)]))
        self.assertNotIn("ns", rules.reserved)
        self.assertNotIn("ns9", rules.reserved)

    def test_a_file_that_is_missing_or_is_not_yaml_stops_the_run(self):
        """The message names the file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.change - Change one line of a file of the modules folder in the lab.
            self.assertRaisesRegex
            data.load
        """
        self.change("rules.yaml", "kinds: [management, dsop, development, staging, production]", "kinds: [management, dsop, development, staging, production")
        with self.assertRaisesRegex(JdubError, "iac/shipped/catalogue/rules.yaml cannot be read"):
            data.load(self.lab.cfg)
        (self.lab.root / "iac" / "shipped" / "catalogue" / "catalogue.yaml").unlink()
        self.change("rules.yaml", "kinds: [management, dsop, development, staging, production", "kinds: [management, dsop, development, staging, production]")
        with self.assertRaisesRegex(JdubError, "iac/shipped/catalogue/catalogue.yaml cannot be read"):
            data.load(self.lab.cfg)

    def test_the_provider_names_of_the_lint_settings_are_cloud_words_too(self):
        """The provider names of vars/lint.env are cloud words, with no second list.

        The words that nothing above the machines may name include every provider name of vars/lint.env, with no second list of them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            data.load
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            lint.config
            self.assertIn
            self.assertRegex
        """
        from jdub import lint
        rules = data.load(support.repo_settings())
        for word in lint.config(support.repo_settings())["LINT_PROVIDER_WORDS"].split():
            self.assertIn(word, rules.cloud_words)
        self.assertIn("route53", rules.cloud_words)
        self.assertRegex("Elastic_IP", rules.cloud_phrase)

    def test_each_limit_says_where_it_comes_from(self):
        """A number taken from a standard is written with the standard, on its own line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRegex
        """
        text = (REPO / "iac" / "shipped" / "catalogue" / "rules.yaml").read_text(encoding="utf-8")
        self.assertRegex(text, r"node-days: 14\s+# DoD multi-cluster design, Table 10")
        self.assertRegex(text, r"key-days: 730\s+# NIST SP 800-57")
        self.assertRegex(text, r"name-servers: 8\s+# mine, and not from a source")


class ReadingTests(unittest.TestCase):
    """The checks that need no schema, and the way JDUB reads the files."""

    def setUp(self):
        """Read the rules of the repository.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            data.load
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
        """
        self.rules = data.load(support.repo_settings())

    def test_on_and_off_are_text_for_this_reader_and_a_lint_refuses_them(self):
        """The reader keeps on and off as text, and a lint refuses the old words anyway.

        JDUB's reader reads YAML 1.2: only true and false are booleans. A lint refuses the old words anyway, so the files mean the same to any reader.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            yamlish.loads
            lints.old_yaml
            self.assertTrue
        """
        self.assertEqual(yamlish.loads("default: on\nstate: off\nflag: true\nname: 1.10\n"), {"default": "on", "state": "off", "flag": True, "name": 1.1})
        found = lints.old_yaml("fleet.yaml", {"modules": {"tempo": {"default": "on"}}, "no": {"x": "Yes"}, "list": ["fine", "N"]})
        self.assertEqual(len(found), 4, found)
        self.assertTrue(all("older YAML readers" in line for line in found))

    def test_a_cloud_service_is_found_as_a_key_or_a_value_but_not_in_a_sentence_or_a_substrate(self):
        """A cloud service is found as a key or a value, not in a sentence or a substrate.

        What the provider supplies is machines and one network; the one word that names where they come from is `substrate`, and a `why` is for people.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            lints.cloud
            self.assertEqual
            self.assertIn
        """
        doc = {"clusters": {"dev": {"substrate": "ec2", "byo": {"object-store": "s3://acme", "x": "Elastic IP"}}}, "edge": {"nlb": {"source": "dns"}}, "overlays": [{"reason": "uses route53 for now"}]}
        found = lints.cloud("fleet.yaml", doc, self.rules)
        self.assertEqual(len(found), 3, found)
        self.assertIn("clusters.dev.byo.object-store (a value)", found[0])
        self.assertIn("edge.nlb (a key)", found[2])

    def test_a_section_in_the_wrong_file_names_the_right_one(self):
        """A section in the wrong file is refused, and the message names the right file.

        The openings belong in segments.yaml and the modules in fleet.yaml; an unknown section lists the right ones.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            lints.sections
            self.assertIn
            self.assertEqual
        """
        found = lints.sections("fleet.yaml", {"kind": "fleet", "openings": [], "oops": 1}, ["kind"], "segments.yaml", ["openings"])
        self.assertIn("belongs in segments.yaml", found[0])
        self.assertIn("unknown section 'oops' (the sections of this file are kind)", found[1])
        self.assertEqual(lints.sections("fleet.yaml", [1], ["kind"], "segments.yaml", []), ["fleet.yaml: the file must be a mapping of sections"])

    def test_the_size_limit_is_the_rules(self):
        """A file may have the number of lines the rules say, and one more is an error.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            lints.size
            self.assertIn
        """
        self.assertEqual(lints.size({"fleet.yaml": 500, "segments.yaml": 3}, self.rules), [])
        found = lints.size({"fleet.yaml": 501}, self.rules)
        self.assertEqual(len(found), 1)
        self.assertIn("fleet.yaml has 501 lines: a file stays under 500", found[0])

    def test_an_address_or_a_host_name_is_told_from_a_word(self):
        """An address or a host name is told from an ordinary word.

        Names are built from fleet.domain and addresses come from edge or byo, so a setting that looks like either is refused.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            lints.looks_like_address
            self.assertFalse
        """
        for yes in ("10.0.0.1", "backup.example.test", "fe80::1", "a.b.cd"):
            self.assertTrue(lints.looks_like_address(yes), yes)
        for no in ("admin", "0 2 * * *", "1.2.3", "v1.2", 5, None, "dod-pki-bundle"):
            self.assertFalse(lints.looks_like_address(no), no)


class SampleTests(unittest.TestCase):
    """The two sample files are a whole fleet, and what the checks make of it is what the design page says."""

    def setUp(self):
        """Read the rules and the samples.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            data.load
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            support.fleet_samples - Read the two sample files of the fleet as they are.
        """
        self.rules = data.load(support.repo_settings())
        self.fleet, self.seg, self.lines = support.fleet_samples()

    def test_the_samples_have_no_error_and_the_three_notes_that_are_true_of_them(self):
        """The samples have no error and the three notes that are true of them.

        A control plane of one is noted, and so are the programs that have not been shown to run with no internet and the hybrid setting beside FIPS mode; nothing else is.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            check - Check fleet.yaml and segments.yaml, each alone and then against each other.
            self.assertEqual
            self.assertTrue
        """
        result = check(self.rules, self.fleet, self.seg, self.lines)
        self.assertEqual(result.errors, [])
        self.assertEqual(len(result.notes), 3, result.notes)
        for start, note in zip(NOTES, result.notes):
            self.assertTrue(note.startswith(start) or start in note, note)

    def test_each_file_is_under_the_limit_with_room_to_grow(self):
        """The samples are far from 500 lines, so a person has room to add.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertLess
        """
        self.assertLess(self.lines["fleet.yaml"], 200)
        self.assertLess(self.lines["segments.yaml"], 50)

    def test_what_each_cluster_runs_follows_its_kind(self):
        """A program takes its default only in the kinds it is made for; the cluster's own line wins.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            effective - Work out, for each cluster, the state and settings of every program in the catalogue.
            self.assertEqual
            self.assertTrue
            self.assertFalse
        """
        eff = effective(self.rules, self.fleet)
        self.assertEqual({c: sum(1 for s, _ in row.values() if s == "enabled") for c, row in eff.items()}, ENABLED)
        self.assertEqual(eff["mgmt"]["keycloak"][0], "enabled")
        self.assertEqual(eff["prod"]["keycloak"], ("disabled", {}))
        self.assertEqual(eff["dev"]["chaos-mesh"][0], "enabled")
        self.assertEqual(eff["prod"]["chaos-mesh"][0], "disabled")
        self.assertEqual(eff["dev"]["longhorn"][0], "disabled")
        self.assertEqual(eff["prod"]["loki"][1]["retentionDays"], 365)
        self.assertEqual(eff["dev"]["loki"][1]["retentionDays"], 30)
        self.assertEqual(eff["dev"]["neuvector"][1]["controllers"], 1)
        self.assertTrue(eff["dsop"]["neuvector"][1]["scanner"])
        self.assertFalse(eff["prod"]["neuvector"][1]["scanner"])

    def test_a_floating_address_program_is_switched_by_the_edge_and_nothing_else(self):
        """MetalLB is enabled in a cluster whose edge source is metallb, and in no other.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            copy.deepcopy
            self.assertEqual
            effective - Work out, for each cluster, the state and settings of every program in the catalogue.
        """
        fleet = copy.deepcopy(self.fleet)
        self.assertEqual({row["metallb"][0] for row in effective(self.rules, fleet).values()}, {"disabled"})
        fleet["edge"]["prod"] = {"source": "metallb", "pool": "10.0.255.0/28"}
        eff = effective(self.rules, fleet)
        self.assertEqual({c: row["metallb"][0] for c, row in eff.items()}, {"mgmt": "disabled", "dsop": "disabled", "dev": "disabled", "staging": "disabled", "prod": "enabled"})

    def test_the_walls_are_the_openings_and_nothing_else(self):
        """Five openings make 25 flows and 7 tunnels; dev, staging and prod have no tunnel between them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            network.network
            self.assertEqual
            self.assertIn
            self.assertNotIn
        """
        flows, tunnels, apart = network.network(self.rules, self.fleet, self.seg)
        self.assertEqual((len(flows), len(tunnels), len(apart)), (25, 7, 3))
        self.assertIn(("events", "dev", "mgmt", "events", 1514), flows)
        self.assertNotIn(("events", "mgmt", "dev", "events", 1514), flows)
        self.assertEqual({tuple(sorted(pair)) for pair in apart}, {("dev", "staging"), ("dev", "prod"), ("prod", "staging")})

    def test_the_word_environments_stands_for_the_environments_and_nothing_is_guessed(self):
        """expand gives the segments an end of an opening stands for, and the names that are none.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            network.expand
        """
        segs, envs = ["dsop", "dev", "prod", "mgmt"], ["dev", "prod"]
        self.assertEqual(network.expand("environments", segs, envs), (["dev", "prod"], []))
        self.assertEqual(network.expand(["dsop", "lab", "environments"], segs, envs), (["dsop", "dev", "prod"], ["lab"]))

    def test_the_network_has_room_for_the_pools_at_their_largest(self):
        """The sample's range holds far more machines than its pools can need, and the range is a private one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            ipaddress.ip_network
            self.assertTrue
            self.assertGreater
        """
        rng = ipaddress.ip_network(self.seg["network"]["range"])
        self.assertTrue(rng.is_private)
        need = sum(p.get("max", p["size"]) for group in self.fleet["pools"].values() for p in group.values()) + len(self.fleet["clusters"])
        self.assertGreater(rng.num_addresses - 2, need)


class CommandTests(unittest.TestCase):
    """`jdub fleet check` reads the two files of a folder and says what it found, with the exit code the commands guide promises."""

    def setUp(self):
        """Make a lab with the files the command reads.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.lab = support.Lab(("vars", "schemas", "examples", "iac"))
        self.addCleanup(self.lab.close)

    def site(self, fleet=None, segments=None):
        """Make a folder with the two files of the samples, changed as asked.

        Inputs:
            fleet: a function that takes the text of fleet.yaml and gives the text to write.
            segments: the same for segments.yaml.
        Returns:
            The folder.
        Calls:
            None.
        """
        folder = self.lab.path / "site"
        folder.mkdir(exist_ok=True)
        for name, edit in (("fleet.yaml", fleet), ("segments.yaml", segments)):
            text = (self.lab.root / "examples" / name).read_text(encoding="utf-8")
            (folder / name).write_text(edit(text) if edit else text, encoding="utf-8")
        return folder

    def test_with_no_folder_it_checks_the_samples_that_the_setting_names(self):
        """With no folder the command checks the samples that the setting names.

        The answer starts with the files and the verdict, lists the notes, and goes on to the fleet as the files define it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli
            self.assertEqual
            self.assertTrue
            self.assertIn
        """
        code, out, err = self.lab.cli("fleet", "check")
        self.assertEqual((code, err), (0, ""))
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("fleet.yaml 162 lines, segments.yaml 24 lines (a file may have 500)"), lines[0])
        self.assertEqual(lines[1], "== 0 error(s), 3 note(s)")
        for text in ("The network: one range, 10.0.0.0/16", "Each cluster, as the files define it:", "id.mgmt.example.test  ->  keycloak via signin, for everyone",
                     "that is 25 allowed flows", "7 tunnels between ops hosts, made with IPsec through libreswan, in FIPS mode", "3 pairs with no tunnel and no flow: dev-staging, dev-prod, staging-prod",
                     "Names: the zone of each cluster is answered by its name servers (mgmt 4, dsop 4, dev 2, staging 4, prod 4), and its names go only when all of them do.",
                     "Post-quantum: hybrid, which is a post-quantum key exchange beside the classical one wherever a tool has it; certificates and signatures stay classical (decision 30)."):
            self.assertIn(text, out)

    def test_it_checks_the_folder_it_is_given_and_the_setting_names_the_default(self):
        """A folder on the command line wins, and JDUB_FLEET_DIR says which folder is meant when none is given.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.site - Make a folder with the two files of the samples, changed as asked.
            self.lab.cli
            self.assertEqual
            self.assertIn
        """
        folder = self.site(fleet=lambda text: text.replace("ttl: 10 ", "ttl: 9999"))
        code, out, _ = self.lab.cli("fleet", "check", str(folder))
        self.assertEqual(code, 1)
        self.assertIn("dns.ttl: 9999 is above the maximum 300", out)
        code, out, _ = self.lab.cli("fleet", "check", JDUB_FLEET_DIR=str(folder))
        self.assertEqual(code, 1)
        self.assertIn("== 1 error(s), 0 note(s)", out)

    def test_an_error_ends_the_answer_with_the_findings_and_exit_code_1(self):
        """An error gives the findings, leaves out the overview and exits with 1.

        The findings are on the standard output, one for each line, and what the files would make of the fleet is left out.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.site - Make a folder with the two files of the samples, changed as asked.
            self.lab.cli
            self.assertEqual
            self.assertIn
            self.assertNotIn
        """
        folder = self.site(segments=lambda text: text.replace("encryption: fips ", "encryption: none "))
        code, out, err = self.lab.cli("fleet", "check", str(folder))
        self.assertEqual((code, err), (1, ""))
        self.assertIn("  ERROR segments.yaml: encryption: 'none' is not one of fips", out)
        self.assertNotIn("Each cluster, as the files define it:", out)

    def test_a_folder_without_the_files_is_one_line_on_the_error_output(self):
        """The command says which file is missing and where it looked, in the form every command uses.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli
            self.assertEqual
            self.assertTrue
        """
        code, out, err = self.lab.cli("fleet", "check", str(self.lab.path / "nowhere"))
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(err.startswith("jdub: fleet failed: fleet.yaml is not in "), err)
        self.assertEqual(len(err.splitlines()), 1)

    def test_a_file_that_is_not_yaml_names_its_line(self):
        """A flow list that is never closed is refused with the file and the line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.site - Make a folder with the two files of the samples, changed as asked.
            self.lab.cli
            self.assertEqual
            self.assertIn
        """
        folder = self.site(segments=lambda text: text.replace("- dsop\n", "- [dsop\n", 1))
        code, _, err = self.lab.cli("fleet", "check", str(folder))
        self.assertEqual(code, 1)
        self.assertIn("jdub: fleet failed: segments.yaml is not YAML that JDUB reads: line 13: ", err)

    def test_a_file_over_the_limit_is_refused_with_its_length(self):
        """A file of more than 500 lines is an error, whatever else it holds.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.site - Make a folder with the two files of the samples, changed as asked.
            self.lab.cli
            self.assertEqual
            self.assertIn
        """
        folder = self.site(fleet=lambda text: text + "# padding\n" * 400)
        code, out, _ = self.lab.cli("fleet", "check", str(folder))
        self.assertEqual(code, 1)
        self.assertIn("fleet.yaml has 562 lines: a file stays under 500", out)

    def test_the_two_files_are_not_swapped_without_a_word_about_it(self):
        """Each file says what kind it is, so a pair given the wrong way round is refused with that.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.site - Make a folder with the two files of the samples, changed as asked.
            self.lab.cli
            self.assertEqual
            self.assertIn
        """
        folder = self.site(segments=lambda text: text.replace("kind: segments", "kind: fleet"))
        code, out, _ = self.lab.cli("fleet", "check", str(folder))
        self.assertEqual(code, 1)
        self.assertIn("segments.yaml: kind: must be 'segments', and it is 'fleet'", out)

    def test_a_secret_typed_into_a_setting_of_a_program_that_allows_text_is_refused(self):
        """A secret typed as a value is refused, and a reference is asked for.

        No program of the catalogue takes a password as text, so a program that does is tried here: the value must be {ref: name}.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.site - Make a folder with the two files of the samples, changed as asked.
            self.lab.cli
            self.assertEqual
            self.assertIn
        """
        path = self.lab.root / "iac" / "shipped" / "catalogue" / "catalogue.yaml"
        path.write_text(path.read_text(encoding="utf-8").replace("couchdb-ledger:      {}", "couchdb-ledger:      {settings: {apiToken: {type: string}}}"), encoding="utf-8")
        folder = self.site(fleet=lambda text: text.replace("couchdb-ledger:      {default: enabled}", "couchdb-ledger:      {default: enabled, settings: {apiToken: abc123}}"))
        code, out, _ = self.lab.cli("fleet", "check", str(folder))
        self.assertEqual(code, 1)
        self.assertIn("modules.couchdb-ledger.settings.apiToken is a secret typed as a value: write it as {ref: name}", out)


if __name__ == "__main__":
    unittest.main()
