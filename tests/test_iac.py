"""The OpenTofu and Terragrunt files of iac/shipped.

They merge a cluster's configuration the way config.py does, and the module passes its own tests.

The first two tests read files only and always run. The others need the programs tofu and terragrunt, and are skipped where there are none: put them
on the PATH, or name them with JDUB_TEST_TOFU and JDUB_TEST_TERRAGRUNT. JDUB_TEST_TOFU_RC names a file of OpenTofu settings (a mirror of the
providers, for a computer with no internet); without it the providers come from the registry.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests import support
from jdub import config, configcmd
from jdub.profile import ALIASES

TOFU = os.environ.get("JDUB_TEST_TOFU") or shutil.which("tofu")
TERRAGRUNT = os.environ.get("JDUB_TEST_TERRAGRUNT") or shutil.which("terragrunt")
RC = os.environ.get("JDUB_TEST_TOFU_RC", "")
SHIPPED = support.REPO / "iac" / "shipped"
MODULE = SHIPPED / "modules" / "nodes-container"
HEAD = "schemaVersion: 1\nkind: config\n"
FILES = {
    "all.yaml": HEAD + """cluster:
  domain: lab.example
  disable: [traefik, servicelb]
capabilities:
  registry: ops-registry
programs:
  istio:
    enabled: true
    settings: {mesh: ambient, replicas: 2, zones: [a, b], resources: {limits: {cpu: 1, memory: 1Gi}}}
settings:
  JDUB_STOP_SECONDS: 60
""",
    "profiles/local-dev.yaml": HEAD + "network:\nprograms:\n  ops-garage: {enabled: false}\n",
    "clusters/test/cluster.yaml": HEAD + """cluster:
  profile: local-dev
  apiPort: 6500
network:
  isolated: true
capabilities:
  object-store: garage
programs:
  garage: {settings: {replicas: 3}}
  keda:
settings:
  JDUB_STOP_SECONDS: 90
""",
    "clusters/test/apps/istio.yaml": "settings: {mesh: sidecar, zones: [c], resources: {limits: {memory: null}}}\n",
    "clusters/test/apps/kyverno.yaml": "# nothing here yet\n",
}


def python_side(lab, cluster):
    """Read a cluster's configuration with config.py, as much of it as the Terragrunt units also give.

    Inputs:
        lab: the lab the files are in.
        cluster: the cluster's name.
    Returns:
        A dict of the name, the cluster, the network, the capabilities, the settings and each program's switch and layers of settings.
    Calls:
        config.resolve - Read the configuration of a cluster: the profile, the files of the stack, and the merge of them.
    """
    conf = config.resolve(lab.cfg, cluster, "", ALIASES)
    return {"name": conf.name, "cluster": conf.cluster, "network": conf.network, "capabilities": conf.capabilities, "settings": conf.settings,
            "programs": {n: {"enabled": p.enabled, "settings_layers": list(p.layers)} for n, p in conf.programs.items()}}


def terragrunt_side(lab, cluster, **env):
    """Read the same configuration with the Terragrunt units.

    Render the unit of the nodes and take the merged configuration it holds.

    Inputs:
        lab: the lab the files are in.
        cluster: the cluster's name.
        env: more environment variables for the run.
    Returns:
        (the exit code, the error text, the merged configuration as a dict, empty when the run failed). Settings are written as text, as config.py writes them.
    Calls:
        os.environ.items
        subprocess.run - runs an outside command and waits
        json.JSONDecoder
        json.loads - parses JSON text
        json.dumps - writes JSON text
    """
    names = {"JDUB_SHIPPED": str(lab.root / "iac" / "shipped"), "JDUB_ROOT": str(lab.root), "JDUB_CONFIG_DIR": str(lab.root / "iac" / "config"), "JDUB_CLUSTER": cluster,
             "JDUB_AIRGAP_IMAGES": str(lab.path / "airgap.tar.zst"), "TG_TF_PATH": str(TOFU), "TF_CLI_CONFIG_FILE": RC}
    given = {k: v for k, v in os.environ.items() if not k.startswith("JDUB_") and k != "TF_CLI_CONFIG_FILE"}
    given.update({k: v for k, v in names.items() if v})
    given.update(lab.env)
    given.update(env)
    unit = lab.root / "iac" / "shipped" / "terragrunt" / "units" / "nodes"
    done = subprocess.run([str(TERRAGRUNT), "render", "--json"], cwd=unit, env=given, capture_output=True, text=True, timeout=150)
    if done.returncode:
        return done.returncode, done.stderr, {}
    found, _ = json.JSONDecoder().raw_decode(done.stdout[done.stdout.index("{"):])
    merged = json.loads(json.dumps(found["locals"]["config"]))
    merged["settings"] = {key: str(value) for key, value in merged["settings"].items()}
    return 0, done.stderr, merged


class StaticTests(unittest.TestCase):
    """What the files say, without running anything."""

    def test_a_unit_gives_the_module_every_value_it_needs_and_none_it_lacks(self):
        """The inputs of the unit are the variables of the module.

        Every one without a default is given, and none names a variable the module lacks.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.split - splits text on a pattern
            re.search - finds a pattern in text
            re.findall - lists every pattern match
            self.assertEqual
            self.assertTrue
        """
        variables = (MODULE / "variables.tf").read_text(encoding="utf-8")
        blocks = re.split(r'(?m)^variable "', variables)[1:]
        names = {block.split('"')[0] for block in blocks}
        required = {block.split('"')[0] for block in blocks if not re.search(r"(?m)^\s+default\s*=", block)}
        unit = (SHIPPED / "terragrunt" / "units" / "nodes" / "terragrunt.hcl").read_text(encoding="utf-8")
        given = set(re.findall(r"(?m)^  (\w+)\s*=", unit.split("inputs = {")[1]))
        self.assertEqual(sorted(given - names), [])
        self.assertEqual(sorted(required - given), [])
        self.assertTrue(required)

    def test_the_units_need_nothing_from_each_other(self):
        """A unit reads the layers (config.hcl) and its own module, and no other unit.

        Each can be left out, swapped or run alone.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            self.assertNotIn
            self.assertEqual
            re.findall - lists every pattern match
        """
        units = sorted((SHIPPED / "terragrunt" / "units").glob("*/terragrunt.hcl"))
        self.assertTrue(units)
        for unit in units:
            text = unit.read_text(encoding="utf-8")
            self.assertNotIn("dependency ", text, unit)
            self.assertNotIn("dependencies", text, unit)
            self.assertEqual(sorted(set(re.findall(r'read_terragrunt_config\("\$\{get_env\("JDUB_SHIPPED"\)\}/terragrunt/([\w.]+)"', text))), ["config.hcl"], unit)


@unittest.skipUnless(TOFU and TERRAGRUNT, "tofu and terragrunt are not installed here (JDUB_TEST_TOFU and JDUB_TEST_TERRAGRUNT name them)")
class MergeTests(unittest.TestCase):
    """Terragrunt and config.py read the same files and must end with the same cluster."""

    def setUp(self):
        """Make a lab with an empty configuration folder.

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

    def put(self, files):
        """Write files into the configuration folder of the lab.

        Inputs:
            files: file name to text, from iac/config.
        Returns:
            Nothing.
        Calls:
            None.
        """
        for name, text in files.items():
            path = self.lab.root / "iac" / "config" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")

    def same(self, cluster="test", **env):
        """Read the cluster both ways and check that the two agree on everything the units use.

        Inputs:
            cluster: the cluster's name.
            env: more environment variables for Terragrunt (the lab's own are always given).
        Returns:
            The merged configuration.
        Calls:
            terragrunt_side - Read the same configuration with the Terragrunt units.
            self.assertEqual
            json.loads - parses JSON text
            json.dumps - writes JSON text
            python_side - Read a cluster's configuration with config.py, as much of it as the Terragrunt units also give.
        """
        code, err, merged = terragrunt_side(self.lab, cluster, **env)
        self.assertEqual(code, 0, err[-1500:])
        expected = json.loads(json.dumps(python_side(self.lab, cluster)))
        for key in ("name", "cluster", "network", "capabilities", "settings", "programs"):
            self.assertEqual(merged[key], expected[key], key)
        return merged

    def test_a_cluster_nobody_configured(self):
        """With no file of yours, both give the cluster that JDUB has always made.

        And the settings file is the bottom of the stack.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.same - Read the cluster both ways and check that the two agree on everything the units use.
            self.assertEqual
        """
        merged = self.same()
        self.assertEqual((merged["cluster"]["nodes"], merged["cluster"]["profile"], merged["network"]["isolated"]), (1, "standard", False))
        self.assertEqual(sorted(merged["programs"]), ["ops-dns", "ops-garage", "ops-registry"])

    def test_every_layer_merges_the_same(self):
        """The files of every layer, with a block with nothing under it, a program with nothing under it.

        A file of only comments, null and a swap.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.put - Write files into the configuration folder of the lab.
            self.same - Read the cluster both ways and check that the two agree on everything the units use.
            self.assertEqual
        """
        self.put(FILES)
        merged = self.same()
        self.assertEqual((merged["cluster"]["nodes"], merged["cluster"]["domain"], merged["cluster"]["apiPort"], merged["cluster"]["disable"]), (3, "lab.example", 6500, ["traefik", "servicelb"]))
        self.assertEqual({n: p["enabled"] for n, p in merged["programs"].items()}, {"garage": True, "istio": True, "keda": False, "ops-dns": True, "ops-garage": False, "ops-registry": True})
        self.assertEqual(len(merged["programs"]["istio"]["settings_layers"]), 2)
        self.assertEqual(merged["settings"], {"JDUB_STOP_SECONDS": "90"})

    def test_the_template_of_config_init_changes_nothing_in_either(self):
        """The file 'jdub config init' writes has only comments and empty blocks.

        And a file of comments is one too: both read them as no change at all.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.same - Read the cluster both ways and check that the two agree on everything the units use.
            self.put - Write files into the configuration folder of the lab.
            configcmd.template
            self.assertEqual
        """
        before = self.same("lab")
        self.put({"clusters/lab/cluster.yaml": configcmd.template("lab", ""), "all.yaml": "# nothing yet\n"})
        self.assertEqual(self.same("lab"), before)

    def test_an_environment_variable_wins_in_both(self):
        """A variable named like a line of the settings file is above every layer.

        And an empty one is not there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.close
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.put - Write files into the configuration folder of the lab.
            self.same - Read the cluster both ways and check that the two agree on everything the units use.
            self.assertEqual
        """
        self.lab.close()
        self.lab = support.Lab(JDUB_API_PORT="7100", JDUB_K3S_DISABLE="metrics-server", JDUB_NETWORK_SUBNET="172.30.0.0/24", JDUB_K3S_ARGS="")
        self.put(FILES)
        merged = self.same()
        self.assertEqual((merged["cluster"]["apiPort"], merged["cluster"]["disable"], merged["network"]["subnet"]), (7100, ["metrics-server"], "172.30.0.0/24"))

    def test_the_profile_of_the_command_line_wins_in_both(self):
        """JDUB_PROFILE is the profile the command line asked for.

        It wins over the cluster's file, and a profile of yours is read like a shipped one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.put - Write files into the configuration folder of the lab.
            terragrunt_side - Read the same configuration with the Terragrunt units.
            self.assertEqual
        """
        self.put(FILES)
        self.put({"profiles/mine.yaml": HEAD + "cluster:\n  nodes: 5\n  label: my five\n"})
        code, err, merged = terragrunt_side(self.lab, "test", JDUB_PROFILE="mine")
        self.assertEqual(code, 0, err[-1500:])
        self.assertEqual((merged["cluster"]["profile"], merged["cluster"]["nodes"], merged["cluster"]["label"]), ("mine", 5, "my five"))

    def test_a_file_that_is_not_yaml_is_an_error_and_never_skipped(self):
        """A file that has lines and does not hold together stops the run, as it does in config.py.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.put - Write files into the configuration folder of the lab.
            terragrunt_side - Read the same configuration with the Terragrunt units.
            self.assertNotEqual
        """
        self.put({"all.yaml": HEAD + "cluster: [unclosed\n"})
        code, _, _ = terragrunt_side(self.lab, "test")
        self.assertNotEqual(code, 0)


@unittest.skipUnless(TOFU, "tofu is not installed here (JDUB_TEST_TOFU names it)")
class ModuleTests(unittest.TestCase):
    """The module of the nodes passes its own tests, which run against mock providers.

    No container is made.
    """

    def test_the_module_passes_its_tests(self):
        """Copy the module (OpenTofu writes beside it), start it with no backend.

        And run the test file of the module.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            Path - builds a filesystem path
            shutil.copytree - copies a folder tree
            shutil.ignore_patterns
            subprocess.run - runs an outside command and waits
            self.skipTest
            self.assertEqual
            re.search - finds a pattern in text
            self.assertTrue
        """
        env = dict(os.environ, TF_IN_AUTOMATION="1")
        if RC:
            env["TF_CLI_CONFIG_FILE"] = RC
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp) / "module"
            shutil.copytree(MODULE, here, ignore=shutil.ignore_patterns(".terraform*", "*.tfstate*", "*.lock.hcl"))
            started = subprocess.run([str(TOFU), "init", "-input=false", "-backend=false", "-no-color"], cwd=here, env=env, capture_output=True, text=True, timeout=170)
            if started.returncode and "Failed to query available provider packages" in started.stdout + started.stderr:
                self.skipTest("the providers cannot be fetched here: " + (started.stdout + started.stderr)[-300:])
            self.assertEqual(started.returncode, 0, started.stdout + started.stderr)
            tested = subprocess.run([str(TOFU), "test", "-no-color"], cwd=here, env=env, capture_output=True, text=True, timeout=170)
            self.assertEqual(tested.returncode, 0, tested.stdout + tested.stderr)
            found = re.search(r"(\d+) passed, 0 failed", tested.stdout)
            self.assertTrue(found and int(found.group(1)) >= 7, tested.stdout)


if __name__ == "__main__":
    unittest.main()
