"""The configuration of a cluster.

The layers and the order they win in, the names they may use, the profile a cluster is, and the config command.
"""
import json
import unittest
from pathlib import Path

from tests import support
from jdub import JdubError, config, configcmd, lifecycle, profile as profiles, yamlish
from jdub.profile import ALIASES
from jdub.settings import SettingError, Settings

HEAD = "schemaVersion: 1\nkind: config\n"
SWAPS = """modules:
  ops-registry: {provides: [registry]}
  ops-garage: {provides: [backup-target]}
  ops-dns: {provides: [dns]}
  garage: {provides: [object-store]}
  seaweedfs: {provides: [object-store]}
  istio: {provides: [gateway, mesh]}
"""


class Base(unittest.TestCase):
    """A lab, and a way to write the files of the configuration into it."""

    def setUp(self):
        """Make the lab.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            self.lab.close
        """
        self.lab = support.Lab()
        self.addCleanup(lambda: self.lab.close())

    def write(self, name, text, lab=None, folder="iac/config"):
        """Write one file of the configuration.

        A file that is not one program's gets the two lines every file starts with.

        Inputs:
            name: the file, from the configuration folder.
            text: what is under the first two lines.
            lab: another lab than the test's own.
            folder: the configuration folder, from the JDUB folder.
        Returns:
            The file's path.
        Calls:
            None.
        """
        path = (lab or self.lab).root / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text if "/apps/" in name else HEAD + text, encoding="utf-8", newline="\n")
        return path

    def resolve(self, name="lab", asked="", lab=None):
        """Read the configuration of a cluster.

        Inputs:
            name: the cluster.
            asked: the profile the command line names.
            lab: another lab than the test's own.
        Returns:
            The Config.
        Calls:
            config.resolve - Read the configuration of a cluster: the profile, the files of the stack, and the merge of them.
        """
        return config.resolve((lab or self.lab).cfg, name, asked, ALIASES)

    def refused(self, *words, **kwargs):
        """Read a configuration that must not be read, and check what the message says.

        Inputs:
            words: texts the message must hold.
            kwargs: the arguments of resolve.
        Returns:
            The message.
        Calls:
            self.assertRaises
            self.resolve - Read the configuration of a cluster.
            self.assertIn
        """
        with self.assertRaises(JdubError) as caught:
            self.resolve(**kwargs)
        for word in words:
            self.assertIn(word, str(caught.exception))
        return str(caught.exception)


class LayerTests(Base):
    """What each layer says, and which one wins."""

    def test_with_no_file_of_yours_the_shipped_files_are_the_configuration(self):
        """The shipped base and profile make the cluster.

        And the settings file fills every line they leave out.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.resolve - Read the configuration of a cluster.
            self.assertEqual
        """
        conf = self.resolve()
        self.assertEqual((conf.profile, conf.why, conf.defaulted), ("standard", config.BY_DEFAULT, True))
        self.assertEqual((conf.cluster["nodes"], conf.cluster["domain"], conf.cluster["substrate"], conf.cluster["apiPort"]), (1, "jdub.localhost", "container", 6443))
        self.assertEqual({n: p.enabled for n, p in conf.programs.items()}, {"ops-dns": True, "ops-garage": True, "ops-registry": True})
        self.assertEqual((conf.where["cluster.nodes"], conf.where["cluster.domain"], conf.where["cluster.apiPort"]),
                         ("shipped profile standard", "shipped base", "vars/jdub.env (JDUB_API_PORT)"))
        self.assertEqual(conf.mapped, {})
        self.assertEqual(conf.looked, (("shipped base", "iac/shipped/defaults/base.yaml", True), ("shipped profile standard", "iac/shipped/defaults/profiles/standard.yaml", True),
                                       ("all.yaml", "iac/config/all.yaml", False), ("profiles/standard.yaml", "iac/config/profiles/standard.yaml", False),
                                       ("clusters/lab/cluster.yaml", "iac/config/clusters/lab/cluster.yaml", False)))

    def test_the_second_profile_makes_three_nodes(self):
        """The profile local-dev adds three nodes to the base, and says so in the label.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.resolve - Read the configuration of a cluster.
            self.assertEqual
        """
        conf = self.resolve(asked="local-dev")
        self.assertEqual((conf.cluster["nodes"], conf.cluster["label"], conf.where["cluster.nodes"]), (3, "three nodes (logical)", "shipped profile local-dev"))

    def test_each_layer_wins_over_the_one_before_it(self):
        """All.yaml, the file of a profile and the file of a cluster, each in turn over the one before.

        And the files of an app last.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.resolve - Read the configuration of a cluster.
            self.assertEqual
        """
        for name, label, domain in (("all.yaml", "all.yaml", "a.example"), ("profiles/local-dev.yaml", "profiles/local-dev.yaml", "b.example"),
                                    ("clusters/lab/cluster.yaml", "clusters/lab/cluster.yaml", "c.example")):
            self.write(name, f"cluster:\n  domain: {domain}\n")
            conf = self.resolve(asked="local-dev")
            self.assertEqual((conf.cluster["domain"], conf.where["cluster.domain"]), (domain, label))
        self.write("clusters/lab/cluster.yaml", "programs:\n  istio: {enabled: true}\n")
        self.write("clusters/lab/apps/istio.yaml", "enabled: false\n")
        conf = self.resolve(asked="local-dev")
        self.assertEqual((conf.on("istio"), conf.where["programs.istio.enabled"]), (False, "clusters/lab/apps/istio.yaml"))
        self.assertEqual([label for label, _, there in conf.looked if there][-2:], ["clusters/lab/cluster.yaml", "clusters/lab/apps/istio.yaml"])

    def test_a_line_of_a_layer_replaces_the_line_of_the_settings_file_it_is_named_for(self):
        """A line of the cluster block that has a line of vars/jdub.env of its own is carried to the...

        settings as text.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.resolve - Read the configuration of a cluster.
            self.assertEqual
        """
        self.write("all.yaml", "cluster:\n  apiPort: 6600\n  disable: [traefik, servicelb]\nnetwork:\n  isolated: true\n  subnet: 172.30.0.0/24\n")
        conf = self.resolve()
        self.assertEqual(conf.mapped, {"JDUB_API_PORT": "6600", "JDUB_K3S_DISABLE": "traefik servicelb", "JDUB_NETWORK_INTERNAL": "1", "JDUB_NETWORK_SUBNET": "172.30.0.0/24"})
        self.assertEqual((conf.cluster["apiPort"], conf.cluster["disable"], conf.network["isolated"], conf.where["cluster.apiPort"]), (6600, ["traefik", "servicelb"], True, "all.yaml"))

    def test_an_environment_variable_wins_over_every_layer(self):
        """A variable named like a line of the settings file wins over the files, and the settings keep it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            self.write
            self.resolve - Read the configuration of a cluster.
            self.assertEqual
        """
        lab = support.Lab(JDUB_API_PORT="7100", JDUB_UP_WAIT="45")
        self.addCleanup(lambda: lab.close())
        self.write("clusters/lab/cluster.yaml", "cluster:\n  apiPort: 7000\n  upWaitSeconds: 99\n  nodes: 3\n", lab)
        conf = self.resolve(lab=lab)
        self.assertEqual((conf.cluster["apiPort"], conf.cluster["upWaitSeconds"], conf.cluster["nodes"]), (7100, 45, 3))
        self.assertEqual((conf.where["cluster.apiPort"], conf.where["cluster.nodes"]), ("the environment variable JDUB_API_PORT", "clusters/lab/cluster.yaml"))
        self.assertEqual(conf.mapped, {})

    def test_a_list_replaces_and_a_block_merges_one_line_at_a_time(self):
        """A later layer's list replaces the earlier one.

        And its lines of a block leave the lines it does not name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.resolve - Read the configuration of a cluster.
            self.assertEqual
        """
        self.write("all.yaml", "cluster:\n  disable: [traefik, servicelb]\n  domain: a.example\n")
        self.write("clusters/lab/cluster.yaml", "cluster:\n  disable: [servicelb]\n")
        conf = self.resolve()
        self.assertEqual((conf.cluster["disable"], conf.cluster["domain"]), (["servicelb"], "a.example"))

    def test_the_settings_block_sets_a_line_of_the_settings_file_for_this_cluster(self):
        """A line under settings is a name of vars/jdub.env, written as text.

        And the last layer that names it wins.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.resolve - Read the configuration of a cluster.
            self.assertEqual
        """
        self.write("all.yaml", "settings:\n  JDUB_STOP_SECONDS: 30\n  JDUB_KUBECTL_TIMEOUT: 20\n  JDUB_POLL_SECONDS: 9\n")
        self.write("clusters/lab/cluster.yaml", "settings:\n  JDUB_STOP_SECONDS: 60\n")
        conf = self.resolve()
        self.assertEqual(conf.settings, {"JDUB_STOP_SECONDS": "60", "JDUB_KUBECTL_TIMEOUT": "20", "JDUB_POLL_SECONDS": "1"})
        self.assertEqual((conf.mapped["JDUB_STOP_SECONDS"], conf.where["settings.JDUB_STOP_SECONDS"]), ("60", "clusters/lab/cluster.yaml"))
        self.assertEqual(conf.where["settings.JDUB_POLL_SECONDS"], "the environment variable JDUB_POLL_SECONDS")

    def test_the_configuration_folder_can_be_somewhere_else(self):
        """JDUB_CONFIG_DIR moves the folder, inside the JDUB folder when it is not absolute.

        And the files that were in iac/config are no longer read.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.assertEqual
            self.resolve - Read the configuration of a cluster.
            config.folders
            self.assertIn
        """
        self.write("all.yaml", "cluster:\n  domain: here.example\n")
        self.lab.cfg.values["JDUB_CONFIG_DIR"] = "mine"
        self.write("all.yaml", "cluster:\n  domain: mine.example\n", folder="mine")
        self.assertEqual((self.resolve().cluster["domain"], config.folders(self.lab.cfg)[1]), ("mine.example", self.lab.root / "mine"))
        outside = self.lab.path / "outside"
        self.lab.cfg.values["JDUB_CONFIG_DIR"] = str(outside)
        outside.mkdir()
        (outside / "all.yaml").write_text(HEAD + "cluster:\n  domain: outside.example\n", encoding="utf-8")
        conf = self.resolve()
        self.assertEqual((conf.cluster["domain"], conf.where["cluster.domain"]), ("outside.example", "all.yaml"))
        self.assertIn(str(outside / "all.yaml"), [path for _, path, _ in conf.looked])

    def test_a_block_with_nothing_under_it_and_a_file_of_comments_change_nothing(self):
        """YAML reads a block of only comments as null, and a file of only comments as nothing.

        Neither is a mistake.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.resolve - Read the configuration of a cluster.
            self.write
            self.assertEqual
            config.check_all
        """
        before = self.resolve()
        self.write("clusters/lab/cluster.yaml", "cluster:\n  # nodes: 3\nnetwork:\nprograms:\n  istio:\ncapabilities:\nsettings:\n")
        self.write("all.yaml", "# nothing yet\n")
        self.write("profiles/standard.yaml", "# nothing yet\n")
        self.write("clusters/lab/apps/kyverno.yaml", "# nothing yet\n")
        conf = self.resolve()
        self.assertEqual((conf.cluster, conf.network, conf.settings, conf.capabilities), (before.cluster, before.network, before.settings, before.capabilities))
        self.assertEqual({n: p.enabled for n, p in conf.programs.items() if n not in before.programs}, {"istio": False})
        self.assertEqual(config.check_all(self.lab.cfg), [])


class ProgramTests(Base):
    """Switching programs on and off, swapping one for another, and the settings of each."""

    def test_the_last_layer_that_says_so_switches_a_program(self):
        """A program is off until a layer switches it on, and a later layer may switch it off again.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.resolve - Read the configuration of a cluster.
            self.assertEqual
        """
        self.write("all.yaml", "programs:\n  ops-garage: {enabled: false}\n  istio: {enabled: true}\n")
        conf = self.resolve()
        self.assertEqual((conf.on("ops-garage"), conf.on("istio"), conf.on("kyverno")), (False, True, False))
        self.write("clusters/lab/cluster.yaml", "programs:\n  ops-garage: {enabled: true}\n")
        conf = self.resolve()
        self.assertEqual((conf.on("ops-garage"), conf.where["programs.ops-garage.enabled"]), (True, "clusters/lab/cluster.yaml"))

    def test_a_capability_swaps_the_program_that_gives_it(self):
        """'object-store.

        Garage' turns garage on and the other programs that give an object store off, and a later layer may swap back.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.resolve - Read the configuration of a cluster.
            self.assertEqual
        """
        (self.lab.root / "iac" / "shipped" / "catalogue" / "catalogue.yaml").write_text(SWAPS, encoding="utf-8")
        self.write("all.yaml", "capabilities:\n  object-store: garage\n")
        conf = self.resolve()
        self.assertEqual((conf.on("garage"), conf.on("seaweedfs"), conf.where["programs.seaweedfs.enabled"]), (True, False, "all.yaml (capabilities.object-store)"))
        self.write("clusters/lab/cluster.yaml", "capabilities:\n  object-store: seaweedfs\n")
        conf = self.resolve()
        self.assertEqual((conf.on("garage"), conf.on("seaweedfs"), conf.capabilities), (False, True, {"object-store": "seaweedfs"}))
        self.write("clusters/lab/cluster.yaml", "capabilities:\n  object-store: seaweedfs\nprograms:\n  garage: {enabled: true}\n")
        self.assertEqual((self.resolve().on("garage"), self.resolve().on("seaweedfs")), (True, True))

    def test_settings_of_a_program_merge_as_helm_merges_values(self):
        """Mappings merge, anything else replaces, null removes.

        And each layer's settings are kept in order for Helm.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.resolve - Read the configuration of a cluster.
            self.assertEqual
            self.assertNotIn
        """
        self.write("all.yaml", "programs:\n  istio:\n    enabled: true\n    settings: {mesh: ambient, replicas: 2, zones: [a, b], resources: {limits: {cpu: 1, memory: 1Gi}}}\n")
        self.write("clusters/lab/apps/istio.yaml", "settings: {mesh: sidecar, zones: [c], resources: {limits: {memory: null}}}\n")
        conf = self.resolve()
        istio = conf.programs["istio"]
        self.assertEqual(istio.settings, {"mesh": "sidecar", "replicas": 2, "zones": ["c"], "resources": {"limits": {"cpu": 1}}})
        self.assertEqual(list(istio.layers), [{"mesh": "ambient", "replicas": 2, "zones": ["a", "b"], "resources": {"limits": {"cpu": 1, "memory": "1Gi"}}},
                                              {"mesh": "sidecar", "zones": ["c"], "resources": {"limits": {"memory": None}}}])
        self.assertEqual((conf.where["programs.istio.settings.mesh"], conf.where["programs.istio.settings.replicas"]), ("clusters/lab/apps/istio.yaml", "all.yaml"))
        self.assertNotIn("programs.istio.settings.resources.limits.memory", conf.where)
        (self.lab.root / "iac" / "config" / "clusters" / "lab" / "apps" / "istio.yaml").unlink()
        self.write("clusters/lab/cluster.yaml", "programs:\n  istio: {settings: {resources: null}}\n")
        self.assertEqual(self.resolve().programs["istio"].settings, {"mesh": "ambient", "replicas": 2, "zones": ["a", "b"]})

    def test_the_file_of_an_app_holds_one_programs_entry(self):
        """The file apps/istio.yaml is the entry of istio and has no programs: line of its own.

        It switches the program and sets it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.resolve - Read the configuration of a cluster.
            self.assertEqual
        """
        self.write("clusters/lab/apps/istio.yaml", "enabled: true\nsettings:\n  mesh: ambient\n")
        conf = self.resolve()
        self.assertEqual((conf.on("istio"), conf.programs["istio"].settings, conf.where["programs.istio.enabled"]), (True, {"mesh": "ambient"}, "clusters/lab/apps/istio.yaml"))

    def test_the_real_catalogue_knows_what_the_example_names(self):
        """The programs, the capability and the setting of examples/config.yaml all exist.

        And every program JDUB installs today is in the catalogue.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            config.catalogue
            config.read
            self.assertEqual
            config.names_check
            self.assertLessEqual
            config.OPS.values
        """
        cfg = support.repo_settings()
        known = config.catalogue(cfg)
        layer = config.read(cfg, "example", support.REPO / "examples" / "config.yaml")
        self.assertEqual(config.names_check(cfg, layer, known), [])
        self.assertLessEqual(set(config.OPS.values()), set(known))
        self.assertEqual(known["ops-dns"], ("dns",))


class MistakeTests(Base):
    """A mistake in a file is an error that names the file, the line and what to write instead."""

    def test_a_program_that_is_not_in_the_catalogue(self):
        """A mistyped program in a cluster's file and in the file of an app, each with the closest name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.refused
        """
        self.write("clusters/lab/cluster.yaml", "programs:\n  istoi: {enabled: true}\n")
        self.refused("iac/config/clusters/lab/cluster.yaml: programs.istoi is not a program of the catalogue; did you mean 'istio'?")
        self.write("clusters/lab/cluster.yaml", "cluster: {}\n")
        self.write("clusters/lab/apps/kyvernno.yaml", "enabled: true\n")
        self.refused("iac/config/clusters/lab/apps/kyvernno.yaml: programs.kyvernno is not a program of the catalogue; did you mean 'kyverno'?")

    def test_a_capability_that_nobody_gives_or_a_program_that_does_not_give_it(self):
        """A capability that no program gives.

        And a program that does not give the capability it was chosen for.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.refused
        """
        self.write("all.yaml", "capabilities:\n  object-stor: garage\n")
        self.refused("iac/config/all.yaml: capabilities.object-stor: no program gives 'object-stor'; did you mean 'object-store'?")
        self.write("all.yaml", "capabilities:\n  object-store: istio\n")
        self.refused("capabilities.object-store: istio does not give 'object-store'; these do: garage")

    def test_a_setting_that_is_not_a_line_of_the_settings_file(self):
        """A name under settings must be a line of vars/jdub.env, and the message names the one it looks like.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.refused
        """
        self.write("clusters/lab/cluster.yaml", "settings:\n  JDUB_UP_WAT: 60\n")
        self.refused("iac/config/clusters/lab/cluster.yaml: settings.JDUB_UP_WAT is not a line of vars/jdub.env; did you mean 'JDUB_UP_WAIT'?")

    def test_a_setting_that_is_read_before_any_file(self):
        """The runtime, the state folder.

        The profile and the folder of the configuration itself are read first, so a file cannot change them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.refused
            self.assertTrue
        """
        self.write("all.yaml", "settings:\n  JDUB_STATE_DIR: /elsewhere\n")
        self.refused("iac/config/all.yaml: settings.JDUB_STATE_DIR is read before any file of the configuration, so a file cannot change it; set it in vars/jdub.env or as an environment variable")
        self.write("all.yaml", "settings:\n  JDUB_PROFILE: local-dev\n")
        self.refused("settings.JDUB_PROFILE is read before any file", "'cluster: profile:' picks the profile")
        self.assertTrue(set(config.BEFORE) <= set(self.lab.cfg.values))

    def test_a_line_that_the_schema_does_not_know_and_a_value_it_does_not_allow(self):
        """A mistyped line of a block, and a number of nodes that etcd cannot use, in one message.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.refused
        """
        self.write("clusters/lab/cluster.yaml", "cluster:\n  nodez: 3\n  nodes: 4\n")
        self.refused("iac/config/clusters/lab/cluster.yaml: ", "the key 'nodez' is not known (did you mean 'nodes'?)", "4 is not one of [1, 3, 5]")

    def test_a_file_that_is_not_yaml_or_not_a_mapping(self):
        """A file with a broken line, and one that is a list, each named with what is wrong.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.refused
        """
        self.write("all.yaml", "cluster: [unclosed\n")
        self.refused("iac/config/all.yaml: line 3")
        self.write("all.yaml", "")
        (self.lab.root / "iac" / "config" / "all.yaml").write_text("- a\n- b\n", encoding="utf-8")
        self.refused("iac/config/all.yaml: must hold a mapping of lines")

    def test_check_finds_every_problem_in_every_file_at_once(self):
        """'jdub config check' reads every file whether or not a cluster uses it.

        And lists all the problems, not the first.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            config.check_all
            self.assertEqual
        """
        self.write("all.yaml", "programs:\n  istoi: {enabled: true}\n")
        self.write("profiles/mine.yaml", "cluster:\n  nodes: 2\n")
        self.write("clusters/other/apps/keda.yaml", "enabled: maybe\n")
        found = config.check_all(self.lab.cfg)
        self.assertEqual(len(found), 3)
        self.assertEqual(sorted(line.split(":")[0] for line in found), ["iac/config/all.yaml", "iac/config/clusters/other/apps/keda.yaml", "iac/config/profiles/mine.yaml"])


class ProfileTests(Base):
    """Which profile a cluster is."""

    def test_the_profile_is_chosen_in_a_fixed_order(self):
        """The default, all.yaml, the cluster's file, the environment variable JDUB_PROFILE.

        Then the command line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            config.pick
            self.write
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.assertEqual(config.pick(self.lab.cfg, "lab", "", ALIASES), ("standard", config.BY_DEFAULT))
        self.write("all.yaml", "cluster:\n  profile: local-dev\n")
        self.assertEqual(config.pick(self.lab.cfg, "lab", "", ALIASES), ("local-dev", "all.yaml"))
        self.write("clusters/lab/cluster.yaml", "cluster:\n  profile: standard\n")
        self.assertEqual(config.pick(self.lab.cfg, "lab", "", ALIASES), ("standard", "clusters/lab/cluster.yaml"))
        self.assertEqual(config.pick(self.lab.cfg, "other", "", ALIASES), ("local-dev", "all.yaml"))
        self.assertEqual(config.pick(self.lab.cfg, "lab", "local-dev", ALIASES), ("local-dev", "the command line"))
        env = support.Lab(JDUB_PROFILE="local-dev")
        self.addCleanup(lambda: env.close())
        self.write("clusters/lab/cluster.yaml", "cluster:\n  profile: standard\n", env)
        self.assertEqual(config.pick(env.cfg, "lab", "", ALIASES), ("local-dev", "the environment variable JDUB_PROFILE"))
        self.assertEqual(config.pick(env.cfg, "lab", "standard", ALIASES), ("standard", "the command line"))

    def test_the_first_names_still_work(self):
        """A, A1 and A3 are the names the profiles had first, and SAM's button may still send them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.resolve - Read the configuration of a cluster.
        """
        self.assertEqual([self.resolve(asked=old).profile for old in ("A", "A1", "A3")], ["standard", "standard", "local-dev"])

    def test_a_profile_that_is_not_there_names_the_ones_that_are(self):
        """The message lists the profiles, names the closest, and says when the real ones arrive.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.refused
            self.write
        """
        self.refused("there is no profile 'standar'. The profiles here are local-dev, standard. Did you mean 'standard'? Development, staging, production and dsop arrive with milestone M7",
                     asked="standar")
        self.write("profiles/mine.yaml", "cluster:\n  nodes: 5\n")
        self.refused("The profiles here are local-dev, standard, mine. Development", asked="nothing")

    def test_a_profile_of_yours_is_a_file_in_profiles(self):
        """A file in iac/config/profiles is a profile with no shipped file.

        And sits on the base like the shipped ones.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.resolve - Read the configuration of a cluster.
            self.assertEqual
            config.profile_names
        """
        self.write("profiles/mine.yaml", "cluster:\n  nodes: 5\n  label: my five\nprograms:\n  ops-garage: {enabled: false}\n")
        conf = self.resolve(asked="mine")
        self.assertEqual((conf.profile, conf.cluster["nodes"], conf.cluster["label"], conf.on("ops-garage"), conf.on("ops-dns")), ("mine", 5, "my five", False, True))
        self.assertEqual(config.profile_names(self.lab.cfg), (["local-dev", "standard"], ["mine"]))


class SettingsTests(unittest.TestCase):
    """The settings a cluster's lines are put on top of."""

    def test_overlay_pin_and_explicit(self):
        """An overlay is a new Settings, leaves what a person set for the run.

        And refuses a name the settings file lacks.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Settings
            Path - builds a filesystem path
            self.assertIs
            self.assertEqual
            self.assertRaises
        """
        base = Settings({"A": "1", "B": "2"}, Path("/nowhere"), Path("/nowhere"), explicit=["B"])
        self.assertIs(base.overlay({"A": "1"}), base)
        self.assertIs(base.overlay({"B": "9"}), base)
        mine = base.overlay({"A": "9", "B": "9"})
        self.assertEqual((mine.values, base.values), ({"A": "9", "B": "2"}, {"A": "1", "B": "2"}))
        self.assertEqual(mine.explicit, frozenset(["B"]))
        with self.assertRaises(SettingError):
            base.overlay({"C": "1"})
        base.pin("A", "5")
        self.assertEqual((base.overlay({"A": "7"}).get("A"), sorted(base.explicit)), ("5", ["A", "B"]))


class ClusterTests(Base):
    """The files reach the commands.

    The profile a cluster is, the settings it gets and the ops programs it runs.
    """

    def setUp(self):
        """Make the lab and a seeded fake runtime.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
        """
        super().setUp()
        self.rt = self.lab.runtime()

    def context(self, wanted="", name="", follow=False):
        """Make the context of a command.

        Inputs:
            wanted: the profile the command line names.
            name: the cluster.
            follow: True for a command that only reads or stops.
        Returns:
            (the context, the lines it shows).
        Calls:
            self.lab.context - Bring a context together, with a clock that does not wait and a list that keeps the lines shown.
        """
        ctx, lines, _ = self.lab.context(self.rt, wanted, name, follow)
        return ctx, lines

    def test_the_lines_of_a_cluster_file_are_the_settings_of_that_cluster_only(self):
        """A line of a cluster's file is a setting for that cluster.

        And the settings of the run and of other clusters are not changed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.context - Make the context of a command.
            self.assertEqual
            self.lab.cfg.get - Give one setting as text.
            self.assertNotEqual
        """
        self.write("clusters/lab/cluster.yaml", "cluster:\n  apiPort: 6555\nsettings:\n  JDUB_STOP_SECONDS: 77\n")
        ctx, _ = self.context(name="lab")
        self.assertEqual((ctx.cfg.get("JDUB_API_PORT"), ctx.cfg.get("JDUB_STOP_SECONDS")), ("6555", "77"))
        other, _ = self.context(name="other")
        self.assertEqual((other.cfg.get("JDUB_API_PORT"), self.lab.cfg.get("JDUB_API_PORT")), ("6443", "6443"))
        self.assertNotEqual(other.cfg.get("JDUB_STOP_SECONDS"), "77")

    def test_the_nodes_of_a_file_are_the_machines_that_are_made(self):
        """A file that asks for five nodes makes five node containers, numbered from one.

        And the cluster's own name is on each.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.context - Make the context of a command.
            lifecycle.up
            self.assertEqual
        """
        self.write("clusters/five/cluster.yaml", "cluster:\n  nodes: 5\n  label: five nodes (logical)\n")
        ctx, _ = self.context(name="five")
        lifecycle.up(ctx)
        self.assertEqual(sorted(name for name in self.rt.state["containers"] if "-node-" in name), [f"five-node-{i}" for i in range(1, 6)])

    def test_the_ops_programs_that_are_switched_off_do_not_start(self):
        """A program of the ops host that a file switches off is not started, and is not looked for afterwards.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.context - Make the context of a command.
            self.assertEqual
            lifecycle.up
            self.assertIn
        """
        self.write("all.yaml", "programs:\n  ops-garage: {enabled: false}\n")
        ctx, lines = self.context()
        self.assertEqual(ctx.profile.services, ("registry", "dns"))
        lifecycle.up(ctx)
        self.assertIn("starting the ops host: registry, dns", lines)

    def test_programs_nothing_installs_yet_are_said_so_and_recorded(self):
        """A program switched on that no milestone installs yet is named in a line when the cluster is...

        made, so that nobody waits for it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.context - Make the context of a command.
            self.assertEqual
            profiles.later
            lifecycle.up
            self.assertIn
        """
        self.write("all.yaml", "programs:\n  istio: {enabled: true}\n  keda: {enabled: true}\n")
        ctx, lines = self.context()
        self.assertEqual(profiles.later(ctx.profile), ("istio", "keda"))
        lifecycle.up(ctx)
        self.assertIn("switched on in the configuration, and nothing installs them yet (the apps arrive with milestones M2 to M5): istio, keda", lines)

    def test_a_cluster_is_the_profile_it_was_made_as_unless_a_file_says_otherwise(self):
        """A profile that is only the default gives way to the one the cluster was made as.

        A file of yours that names a profile does not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            lifecycle.up
            self.context - Make the context of a command.
            self.assertEqual
            self.write
            self.assertRaises
            self.assertIn
        """
        lifecycle.up(self.context("local-dev")[0])
        self.assertEqual(self.context()[0].profile.variant, "local-dev")
        self.write("clusters/jdub-local/cluster.yaml", "cluster:\n  profile: standard\n")
        self.assertEqual(self.context(follow=True)[0].profile.variant, "local-dev")
        again = self.context()[0]
        self.assertEqual(again.profile.variant, "standard")
        with self.assertRaises(JdubError) as caught:
            lifecycle.up(again)
        self.assertIn("jdub destroy --purge", str(caught.exception))

    def test_a_record_made_before_the_profiles_were_files_is_still_read(self):
        """A record that says variant, one that says profile and nodes, a first name, and one that is not JSON.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            lifecycle.record_path
            self.assertEqual
            lifecycle.recorded
        """
        path = lifecycle.record_path(self.lab.cfg, "old")
        path.parent.mkdir(parents=True, exist_ok=True)
        for text, expected in (('{"profile": "local", "variant": "local-dev"}', "local-dev"), ('{"profile": "local-dev", "nodes": 3}', "local-dev"),
                               ('{"variant": "A3"}', "local-dev"), ('{"variant": "A"}', "standard"), ("not json", "")):
            path.write_text(text, encoding="utf-8")
            self.assertEqual(lifecycle.recorded(self.lab.cfg, "old"), expected)
        path.unlink()
        self.assertEqual(lifecycle.recorded(self.lab.cfg, "old"), "")


class CommandTests(Base):
    """jdub config: show, init, check and path."""

    def test_show_lists_the_files_and_every_value_with_the_file_it_comes_from(self):
        """The first line says the profile and how it was chosen, then come the files, then the values.

        Then the programs that no file names.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.lab.cli
            self.assertEqual
            self.assertIn
            self.assertTrue
        """
        self.write("clusters/lab/cluster.yaml", "cluster:\n  nodes: 3\nprograms:\n  istio: {enabled: true, settings: {mesh: ambient}}\n")
        code, out, err = self.lab.cli("config", "show", "lab")
        lines = out.splitlines()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(lines[0], "the configuration of the cluster lab: profile standard (chosen by JDUB_PROFILE in vars/jdub.env)")
        self.assertIn("your files are in iac/config", lines)
        self.assertIn("  found     iac/config/clusters/lab/cluster.yaml", lines)
        self.assertIn("  not there iac/config/all.yaml", lines)
        self.assertTrue(any(line.split()[:3] == ["cluster.nodes", "3", "clusters/lab/cluster.yaml"] for line in lines), out)
        self.assertTrue(any(line.split()[:3] == ["programs.istio.settings.mesh", "ambient", "clusters/lab/cluster.yaml"] for line in lines), out)
        self.assertTrue(any(line.startswith("switched on, but nothing installs these yet") and line.endswith("istio") for line in lines), out)
        self.assertTrue(lines[-1].startswith("programs no file mentions") and "kyverno" in lines[-1] and "istio" not in lines[-1], lines[-1])

    def test_show_as_json_is_for_a_program_to_read(self):
        """The same facts as JSON.

        The profile, how it was chosen, the blocks, the programs with their layers, the files and where each value came from.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.lab.cli
            json.loads - parses JSON text
            self.assertEqual
            self.assertIn
        """
        self.write("clusters/lab/apps/istio.yaml", "enabled: true\nsettings: {mesh: ambient}\n")
        code, out, _ = self.lab.cli("config", "show", "lab", "--profile", "local-dev", "--json")
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual((data["name"], data["profile"], data["chosenBy"], data["cluster"]["nodes"]), ("lab", "local-dev", "the command line", 3))
        self.assertEqual(data["programs"]["istio"], {"enabled": True, "settings": {"mesh": "ambient"}, "layers": [{"mesh": "ambient"}]})
        self.assertEqual(data["where"]["programs.istio.settings.mesh"], "clusters/lab/apps/istio.yaml")
        self.assertIn({"label": "all.yaml", "path": "iac/config/all.yaml", "found": False}, data["files"])

    def test_init_writes_a_file_that_changes_nothing_until_a_line_is_uncommented(self):
        """The file is valid as it is, never overwrites a file of yours, and names the profile when asked to.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.resolve - Read the configuration of a cluster.
            self.lab.cli
            self.assertEqual
            self.assertIn
            yamlish.loads
            config.check_all
        """
        before = self.resolve("lab").cluster
        code, out, _ = self.lab.cli("config", "init", "lab", "--profile", "A3")
        path = self.lab.root / "iac" / "config" / "clusters" / "lab" / "cluster.yaml"
        self.assertEqual(code, 0)
        self.assertIn("wrote iac/config/clusters/lab/cluster.yaml: every line in it is a comment", out)
        self.assertEqual(yamlish.loads(path.read_text(encoding="utf-8"))["cluster"], {"profile": "local-dev"})
        self.assertEqual(self.resolve("lab").cluster["nodes"], 3)
        self.assertEqual(config.check_all(self.lab.cfg), [])
        code, _, err = self.lab.cli("config", "init", "lab")
        self.assertEqual(code, 1)
        self.assertIn("iac/config/clusters/lab/cluster.yaml is already there: change it with an editor", err)
        path.unlink()
        self.lab.cli("config", "init", "lab")
        self.assertEqual(self.resolve("lab").cluster, before)

    def test_check_says_every_file_holds_together_or_names_the_problems(self):
        """Exit code 0 and a sentence when all is well, 1 and one line for each problem when not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.lab.cli
            self.write
            self.assertIn
        """
        self.assertEqual(self.lab.cli("config", "check")[:2], (0, "every file of the configuration holds together\n"))
        self.write("all.yaml", "programs:\n  istoi: {enabled: true}\n")
        code, out, _ = self.lab.cli("config", "check")
        self.assertEqual(code, 1)
        self.assertIn("iac/config/all.yaml: programs.istoi is not a program of the catalogue; did you mean 'istio'?", out)

    def test_path_says_where_your_files_are(self):
        """The folder, from JDUB_CONFIG_DIR when it is set, inside the JDUB folder when it is not absolute.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.lab.cli
        """
        self.assertEqual(self.lab.cli("config", "path")[:2], (0, f"{self.lab.root / 'iac' / 'config'}\n"))
        self.assertEqual(self.lab.cli("config", "path", JDUB_CONFIG_DIR="mine")[1], f"{self.lab.root / 'mine'}\n")
        self.assertEqual(self.lab.cli("config", "path", JDUB_CONFIG_DIR=str(self.lab.path / "elsewhere"))[1], f"{self.lab.path / 'elsewhere'}\n")

    def test_a_mistake_in_a_file_stops_a_command_and_names_the_file(self):
        """A file that does not hold together stops 'jdub config show' and 'jdub up' with the same message.

        And exit code 1.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write
            self.lab.cli
            self.assertEqual
            self.assertIn
        """
        self.write("clusters/lab/cluster.yaml", "cluster:\n  nodes: 4\n")
        for words in (("config", "show", "lab"), ("up", "--name", "lab")):
            code, _, err = self.lab.cli(*words)
            self.assertEqual(code, 1)
            self.assertIn("iac/config/clusters/lab/cluster.yaml: $.cluster.nodes: 4 is not one of [1, 3, 5]", err)


class ShippedTests(unittest.TestCase):
    """The files JDUB ships hold together."""

    def test_every_shipped_file_and_the_template_are_valid(self):
        """The base, the profiles.

        The example and the template that 'jdub config init' writes pass the schema and name only what exists.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            config.catalogue
            config.folders
            self.assertGreaterEqual
            config.read
            self.assertEqual
            config.names_check
            yamlish.loads
            configcmd.template
        """
        cfg = support.repo_settings()
        known = config.catalogue(cfg)
        shipped, _ = config.folders(cfg)
        paths = [shipped / "defaults" / "base.yaml", support.REPO / "examples" / "config.yaml"] + sorted((shipped / "defaults" / "profiles").glob("*.yaml"))
        self.assertGreaterEqual(len(paths), 4)
        for path in paths:
            layer = config.read(cfg, path.name, path)
            self.assertEqual(config.names_check(cfg, layer, known), [], path)
        self.assertEqual(sorted(path.stem for path in paths[2:]), ["local-dev", "standard"])
        self.assertEqual(yamlish.loads(configcmd.template("lab", ""))["cluster"], None)


if __name__ == "__main__":
    unittest.main()
