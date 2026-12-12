"""The rules of the checks of an image: who it runs as, which files it holds, what it says about itself, what must not be in it, and the reports of the findings."""
import json
import unittest
from typing import Any, Dict, Iterable, List, Optional, Tuple

from tests import archives, support  # noqa: F401  (support puts src on the path)
from jdub.ci import hardening, layers, report, unauthorized

PASSWD = "root:x:0:0:root:/root:/bin/bash\napp:x:10001:10001::/home/app:/bin/sh\ntoor:x:0:0::/:/bin/sh\n"


def image(things: Iterable[Tuple[Any, ...]] = (), config: Optional[Dict[str, Any]] = None, passwd: str = PASSWD) -> layers.Image:
    """Make an image of things.

    Inputs:
        things: each (path, kind, mode) and, for a file, its size.
        config: the configuration, or the usual one.
        passwd: the text of /etc/passwd.
    Returns:
        The image.
    Calls:
        layers.Item - One thing the image holds: its path (no slash at the start), what it is (file, dir, link or other), its permission bits and its size.
        layers.Image - What an archive holds: the configuration of the image, the things its layers stack up to (by path) and its /etc/passwd.
        archives.config_with - Make a configuration with other settings in its config part.
    """
    items = {one[0]: layers.Item(one[0], one[1], one[2], one[3] if len(one) > 3 else 0) for one in things}
    return layers.Image(config if config is not None else archives.config_with(), items, passwd)


def rules(**settings: str) -> hardening.Rules:
    """Make hardening rules from the usual settings and some others.

    Inputs:
        settings: the settings after IMAGE_HARDENING_ (RUN_AS_ROOT=high), which replace the usual ones.
    Returns:
        The rules.
    Calls:
        hardening.from_settings - Make the rules from the settings.
    """
    usual = {"RUN_AS_ROOT": "high", "SETID_FILES": "medium", "WORLD_WRITABLE": "medium", "SECRETS": "high", "BASE_PINNED": "medium", "LABELS": "low", "HEALTHCHECK": "low",
             "PRIVILEGED_PORTS": "low", "SECRET_WORDS": "PASSWORD PASSWD SECRET TOKEN API_KEY APIKEY ACCESS_KEY PRIVATE_KEY CREDENTIAL CREDENTIALS",
             "LABEL_NAMES": "org.opencontainers.image.title org.opencontainers.image.version"}
    usual.update(settings)
    return hardening.from_settings({"IMAGE_HARDENING_" + name: value for name, value in usual.items()})


def found(result: List[report.Finding]) -> List[Tuple[str, str]]:
    """List what a check found as rule and place.

    Inputs:
        result: the findings.
    Returns:
        Each finding's (rule, where).
    Calls:
        None.
    """
    return [(one.rule, one.where) for one in result]


GOOD_LABELS = {"org.opencontainers.image.title": "t", "org.opencontainers.image.version": "1", "org.opencontainers.image.base.name": "ubi:9", "org.opencontainers.image.base.digest": "sha256:" + "a" * 64}


class HardeningTests(unittest.TestCase):
    """The rules that read the configuration and the files of an image."""

    def check(self, things=(), config=None, **settings: str) -> List[Tuple[str, str]]:
        """Run the hardening check on an image.

        Inputs:
            things: the things of the image.
            config: its configuration, or a good one.
            settings: the rules' settings.
        Returns:
            What was found, as rule and place.
        Calls:
            found - List what a check found as rule and place.
            hardening.check - Look at an image for everything the rules do not allow.
            image - Make an image of things.
            archives.config_with - Make a configuration with other settings in its config part.
            rules - Make hardening rules from the usual settings and some others.
        """
        return found(hardening.check(image(things, config or archives.config_with(Labels=GOOD_LABELS, Healthcheck={"Test": ["CMD", "true"]})), rules(**settings)))

    def test_an_image_that_does_everything_right_has_nothing_found(self):
        """An image that does everything right has nothing found.

        A user that is not root, no setuid file, labels, a pinned base, a health check and no low port find nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.check - Run the hardening check on an image.
        """
        self.assertEqual(self.check([("usr/bin/jdub", "file", 0o755), ("tmp", "dir", 0o1777), ("usr/bin", "dir", 0o755)]), [])

    def test_root_is_found_by_the_name_the_number_and_what_passwd_says(self):
        """Root is found by the name, the number and what passwd says.

        No USER, root, 0, a number with a group, and a name that passwd gives the number 0 are root; others are not.

        An unknown name is not a finding: nobody can say who it is.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.check - Run the hardening check on an image.
            archives.config_with - Make a configuration with other settings in its config part.
        """
        root = [("image-run-as-root", "config/User")]
        labels = {"Labels": GOOD_LABELS, "Healthcheck": {"Test": ["CMD", "true"]}}
        for user in (None, "", "root", "0", "0:0", "root:root", "toor", " root "):
            self.assertEqual(self.check(config=archives.config_with(User=user, **labels)), root, repr(user))
        for user in ("10001", "10001:10001", "app", "ghost", "app:wheel"):
            self.assertEqual(self.check(config=archives.config_with(User=user, **labels)), [], user)

    def test_setuid_setgid_and_world_writable_things_are_found_and_the_sticky_folder_is_not(self):
        """Setuid, setgid and world-writable things are found, and a sticky folder is not.

        A file with a setid bit and a file or folder that anyone may write are found; a sticky folder, a link and a folder with setuid are not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.check - Run the hardening check on an image.
            hardening.check
            image - Make an image of things.
            archives.config_with - Make a configuration with other settings in its config part.
            rules - Make hardening rules from the usual settings and some others.
        """
        things = [("usr/bin/su", "file", 0o4755), ("usr/bin/wall", "file", 0o2755), ("usr/bin/both", "file", 0o6755), ("var/tmp", "dir", 0o1777), ("srv/open", "dir", 0o777),
                  ("srv/open/file", "file", 0o666), ("srv/link", "link", 0o777), ("srv/setid-dir", "dir", 0o4755), ("tmp", "dir", 0o1777), ("srv/fine", "file", 0o644)]
        self.assertEqual(self.check(things), [("image-setid-file", "usr/bin/both"), ("image-setid-file", "usr/bin/su"), ("image-setid-file", "usr/bin/wall"),
                                              ("image-world-writable", "srv/open"), ("image-world-writable", "srv/open/file")])
        said = {one.where: one.message for one in hardening.check(image(things, archives.config_with(Labels=GOOD_LABELS, Healthcheck={"Test": ["CMD", "true"]})), rules())}
        self.assertEqual(said["usr/bin/both"], "has the setuid and setgid bit (mode 6755)")
        self.assertEqual(said["srv/open"], "can be written by everyone (mode 0777)")

    def test_allowed_and_skipped_paths_are_left_alone(self):
        """An allowed path or a skipped path is not a finding.

        A path in the allow list of a rule is not a finding for that rule, and a skipped path is not looked at.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.check - Run the hardening check on an image.
        """
        things = [("usr/bin/su", "file", 0o4755), ("usr/bin/mount", "file", 0o4755), ("srv/open", "dir", 0o777), ("opt/vendor/bin", "file", 0o4755)]
        self.assertEqual(self.check(things, SETID_ALLOW="usr/bin/su mount", WORLD_WRITABLE_ALLOW="srv/", SKIP="opt/vendor/"), [])
        self.assertEqual(self.check(things, SETID_ALLOW="usr/bin/su", SKIP="opt/"), [("image-setid-file", "usr/bin/mount"), ("image-world-writable", "srv/open")])

    def test_secrets_are_found_by_the_words_in_their_names_and_no_value_is_ever_written(self):
        """Secrets are found by the words in their names, and no value is ever written.

        A secret variable with a value is found by its name; pointers, references, empty values and other words are not; the value is not in the finding.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            archives.config_with - Make a configuration with other settings in its config part.
            self.assertEqual
            self.check - Run the hardening check on an image.
            hardening.check - Look at an image for everything the rules do not allow.
            image - Make an image of things.
            rules - Make hardening rules from the usual settings and some others.
            self.assertNotIn
        """
        env = ["API_TOKEN=hunter2hunter2", "GITHUB_TOKEN=ghp_value", "TOKENIZERS_PARALLELISM=false", "DB_PASSWORD_FILE=/run/secrets/db", "SECRET_KEY=$FROM_VAULT",
               "MY_SECRET=", "TOKEN_URL=https://x", "SECRET_ID=12", "PATH=/usr/bin", "NOT_AN_ASSIGNMENT", "api-key=lowercase-value", "SESSION_SECRET={{ vault }}"]
        config = archives.config_with(Env=env, Labels=GOOD_LABELS, Healthcheck={"Test": ["CMD", "true"]})
        self.assertEqual(self.check(config=config), [("image-secret-env", "env/API_TOKEN"), ("image-secret-env", "env/GITHUB_TOKEN"), ("image-secret-env", "env/api-key")])
        text = " ".join(one.message for one in hardening.check(image((), config), rules()))
        for value in ("hunter2hunter2", "ghp_value", "lowercase-value"):
            self.assertNotIn(value, text)
        self.assertEqual(self.check(config=config, SECRET_ALLOW="API_TOKEN api-key GITHUB_TOKEN"), [])

    def test_the_commands_that_built_the_image_are_read_for_secrets_and_for_urls_with_a_password(self):
        """The build steps are read for secrets and for URLs with a password.

        A build step that sets a secret name to a value, or holds a URL with a user and a password, is found by its number.

        A variable the environment already shows is found once. A step with no secret is not a finding.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            archives.with_history - Give a configuration other build steps.
            archives.config_with - Make a configuration with other settings in its config part.
            self.assertEqual
            self.check - Run the hardening check on an image.
            hardening.check
            image - Make an image of things.
            rules - Make hardening rules from the usual settings and some others.
            self.assertNotIn
        """
        steps = ["RUN echo fine", "ARG GITHUB_TOKEN=ghp_abc123", "RUN curl https://user:pass@example.com/file", "RUN curl https://example.com/file", "RUN curl https://user:$PASS@example.com",
                 "ENV API_TOKEN=abc"]
        config = archives.with_history(archives.config_with(Env=["API_TOKEN=abc"], Labels=GOOD_LABELS, Healthcheck={"Test": ["CMD", "true"]}), *steps)
        self.assertEqual(self.check(config=config), [("image-secret-env", "env/API_TOKEN"), ("image-secret-history", "history/2"), ("image-secret-history", "history/3")])
        said = " ".join(one.message for one in hardening.check(image((), config), rules()))
        self.assertNotIn("ghp_abc123", said)
        self.assertNotIn("pass@", said)

    def test_the_labels_the_base_the_health_check_and_the_ports_are_read_from_the_configuration(self):
        """Labels, base, health check and ports are read from the configuration.

        A label that is missing or empty, a base with no digest, no health check and a port below 1024 (1023 is, 1024 is not) are found.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            archives.config_with - Make a configuration with other settings in its config part.
            self.assertEqual
            self.check - Run the hardening check on an image.
        """
        bare = archives.config_with(Labels={"org.opencontainers.image.title": " "}, ExposedPorts={"80/tcp": {}, "8080/tcp": {}, "53/udp": {}, "1023/tcp": {}, "1024/tcp": {}})
        self.assertEqual(self.check(config=bare), [("image-base-not-pinned", "label/org.opencontainers.image.base.digest"), ("image-label-missing", "label/org.opencontainers.image.title"),
                                                   ("image-label-missing", "label/org.opencontainers.image.version"), ("image-no-healthcheck", "config/Healthcheck"),
                                                   ("image-privileged-port", "port/1023"), ("image-privileged-port", "port/53"), ("image-privileged-port", "port/80")])
        unpinned = dict(GOOD_LABELS, **{"org.opencontainers.image.base.digest": "latest"})
        self.assertEqual(self.check(config=archives.config_with(Labels=unpinned, Healthcheck={"Test": ["NONE"]})),
                         [("image-base-not-pinned", "label/org.opencontainers.image.base.digest"), ("image-no-healthcheck", "config/Healthcheck")])

    def test_a_rule_that_is_off_is_not_checked_and_a_severity_that_does_not_exist_is_refused(self):
        """A rule that is off is not checked, and a severity that does not exist is refused.

        off, no, none and an empty setting switch a rule off, and another word is an error that names the setting.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            archives.config_with - Make a configuration with other settings in its config part.
            self.assertEqual
            self.check - Run the hardening check on an image.
            rules - Make hardening rules from the usual settings and some others.
            hardening.from_settings - Make the rules from the settings.
            self.assertRaisesRegex
        """
        bare = archives.config_with(User=None)
        self.assertEqual([rule for rule, _ in self.check(config=bare, RUN_AS_ROOT="off", LABELS="", HEALTHCHECK="no", BASE_PINNED="none", SECRETS="false")], [])
        self.assertEqual(sorted(rules(RUN_AS_ROOT="off", LABELS="").severity), ["base", "health", "ports", "secrets", "setid", "writable"])
        self.assertEqual(hardening.from_settings({}).severity, {})
        with self.assertRaisesRegex(ValueError, "IMAGE_HARDENING_RUN_AS_ROOT must be one of info, low, medium, high, critical or off"):
            hardening.from_settings({"IMAGE_HARDENING_RUN_AS_ROOT": "severe"})

    def test_the_words_of_a_name_are_whole_words(self):
        """TOKEN is in GITHUB_TOKEN and in token-value, and not in TOKENIZERS; API_KEY is two words together.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            hardening.has_word - Say whether a name holds one of the words as whole words.
            self.assertFalse
            self.assertEqual
            hardening.tokens - Split a name into its words in upper case.
        """
        self.assertTrue(hardening.has_word("GITHUB_TOKEN", ["TOKEN"]))
        self.assertTrue(hardening.has_word("my-token-value", ["TOKEN"]))
        self.assertFalse(hardening.has_word("TOKENIZERS_PARALLELISM", ["TOKEN"]))
        self.assertTrue(hardening.has_word("STRIPE_API_KEY", ["API_KEY"]))
        self.assertFalse(hardening.has_word("API_VALUE_KEY", ["API_KEY"]))
        self.assertEqual(hardening.tokens("a.b-c_d"), ["A", "B", "C", "D"])


class UnauthorizedTests(unittest.TestCase):
    """The rules for what the image must not hold."""

    PATHS = "id_rsa id_ed25519 root/.ssh/ home/*/.ssh/ root/.bash_history .netrc **/.docker/config.json .git/"

    def check(self, things, **settings: str) -> List[Tuple[str, str]]:
        """Run the check on an image.

        Inputs:
            things: the things of the image.
            settings: the settings after IMAGE_UNAUTHORIZED_ (PATHS=...), over the usual ones.
        Returns:
            What was found, as rule and place.
        Calls:
            found - List what a check found as rule and place.
            unauthorized.check - Look at what an image holds for the paths and sizes the rules do not allow.
            image - Make an image of things.
            unauthorized.from_settings - Make the rules from the settings.
        """
        usual = {"PATHS": self.PATHS, "SEVERITY": "high"}
        usual.update(settings)
        return found(unauthorized.check(image(things), unauthorized.from_settings({"IMAGE_UNAUTHORIZED_" + name: value for name, value in usual.items()})))

    def test_the_keys_and_histories_of_a_login_are_found_where_they_are_and_certificates_are_not(self):
        """Keys, histories and the credentials of a build are found by path; certificates are fine.

        Keys, histories and the credentials of a build are found by their path; a certificate bundle is fine.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.check - Run the check on an image.
        """
        things = [("root", "dir", 0o700), ("root/.bash_history", "file", 0o600, 40), ("home/me/.ssh", "dir", 0o700), ("home/me/.ssh/id_ed25519", "file", 0o600, 400),
                  ("home/me/.docker/config.json", "file", 0o600, 90), ("etc/pki/tls/certs/ca-bundle.crt", "file", 0o644, 9000), ("etc/ssl/key.pem", "file", 0o600, 10),
                  ("opt/app/.git", "dir", 0o755), ("opt/app/.git/config", "file", 0o644, 90), ("opt/app/.gitignore", "file", 0o644, 9), ("root/.netrc", "file", 0o600, 10)]
        self.assertEqual(self.check(things), [("unauthorized-path", "home/me/.docker/config.json"), ("unauthorized-path", "home/me/.ssh"), ("unauthorized-path", "opt/app/.git"),
                                              ("unauthorized-path", "root/.bash_history"), ("unauthorized-path", "root/.netrc")])

    def test_a_finding_names_the_pattern_and_the_place_and_nothing_of_what_is_in_the_file(self):
        """The message says which pattern matched; the findings are in path order.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            unauthorized.check - Look at what an image holds for the paths and sizes the rules do not allow.
            image - Make an image of things.
            unauthorized.from_settings - Make the rules from the settings.
            self.assertEqual
        """
        result = unauthorized.check(image([("home/a/id_rsa", "file", 0o600, 5)]), unauthorized.from_settings({"IMAGE_UNAUTHORIZED_PATHS": "id_rsa", "IMAGE_UNAUTHORIZED_SEVERITY": "medium"}))
        self.assertEqual([(one.rule, one.severity, one.where, one.message) for one in result], [("unauthorized-path", "medium", "home/a/id_rsa", "is not allowed in the image (the pattern id_rsa)")])

    def test_a_file_over_the_limit_is_found_and_skipped_paths_are_not_looked_at(self):
        """IMAGE_UNAUTHORIZED_MAX_FILE_MB finds a big file; IMAGE_UNAUTHORIZED_SKIP leaves paths out.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.check - Run the check on an image.
        """
        things = [("opt/model.bin", "file", 0o644, 30 * 1048576), ("opt/small", "file", 0o644, 10), ("vendor/id_rsa", "file", 0o600, 1), ("opt/dir", "dir", 0o755, 0)]
        self.assertEqual(self.check(things, MAX_FILE_MB="25", SKIP="vendor/"), [("unauthorized-size", "opt/model.bin")])
        self.assertEqual(self.check(things, MAX_FILE_MB="0"), [("unauthorized-path", "vendor/id_rsa")])
        self.assertEqual(self.check(things, PATHS="", MAX_FILE_MB="25"), [("unauthorized-size", "opt/model.bin")])

    def test_a_check_with_nothing_on_asks_for_nothing_and_a_wrong_setting_is_refused(self):
        """No severity, no pattern and no limit means the rules are not on; a bad severity or size is an error.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertFalse
            unauthorized.from_settings - Make the rules from the settings.
            self.assertTrue
            self.assertRaisesRegex
            self.assertEqual
            self.check - Run the check on an image.
        """
        self.assertFalse(unauthorized.from_settings({}).on)
        self.assertFalse(unauthorized.from_settings({"IMAGE_UNAUTHORIZED_PATHS": "id_rsa", "IMAGE_UNAUTHORIZED_SEVERITY": "off"}).on)
        self.assertFalse(unauthorized.from_settings({"IMAGE_UNAUTHORIZED_SEVERITY": "high"}).on)
        self.assertTrue(unauthorized.from_settings({"IMAGE_UNAUTHORIZED_PATHS": "id_rsa", "IMAGE_UNAUTHORIZED_SEVERITY": "high"}).on)
        with self.assertRaisesRegex(ValueError, "IMAGE_UNAUTHORIZED_MAX_FILE_MB must be a number of megabytes"):
            unauthorized.from_settings({"IMAGE_UNAUTHORIZED_MAX_FILE_MB": "big"})
        with self.assertRaisesRegex(ValueError, "IMAGE_UNAUTHORIZED_SEVERITY must be one of"):
            unauthorized.from_settings({"IMAGE_UNAUTHORIZED_SEVERITY": "bad"})
        self.assertEqual(self.check([("id_rsa", "file", 0o600, 1)], SEVERITY="off"), [])


class ReportTests(unittest.TestCase):
    """The reports of the findings: the log, the SARIF file and the severity that fails a job."""

    FOUND = [report.Finding("image-setid-file", "medium", "usr/bin/su", "has the setuid bit (mode 4755)"), report.Finding("image-run-as-root", "high", "config/User", "has no USER, so it runs as root"),
             report.Finding("image-label-missing", "low", "label/x", "does not carry the label x")]

    def test_the_findings_that_fail_a_job_are_the_ones_at_the_severity_or_worse(self):
        """The job fails on IMAGE_RULES_FAIL and above, and a wrong level is an error.

        The job fails on high and above unless IMAGE_RULES_FAIL says another level; a wrong level is an error.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            report.failing - Pick the findings that fail a job.
            self.assertRaises
        """
        self.assertEqual([one.rule for one in report.failing(self.FOUND, {})], ["image-run-as-root"])
        self.assertEqual([one.rule for one in report.failing(self.FOUND, {"IMAGE_RULES_FAIL": "medium"})], ["image-setid-file", "image-run-as-root"])
        self.assertEqual(report.failing(self.FOUND, {"IMAGE_RULES_FAIL": "critical"}), [])
        with self.assertRaises(ValueError):
            report.failing(self.FOUND, {"IMAGE_RULES_FAIL": "loud"})

    def test_the_log_lists_the_worst_first_and_cuts_a_long_list(self):
        """The log lists the worst first and cuts a long list.

        The worst finding comes first; after forty there is one line that says how many more; the last line has the counts.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            report.lines - Write what a check found, for the log.
            self.assertEqual
            report.Finding - One thing that breaks a rule: the rule, how bad it is, where it is and what is wrong.
        """
        said = report.lines("image-hardening", self.FOUND, 1)
        self.assertEqual(said[0], "  high     image-run-as-root  config/User  has no USER, so it runs as root")
        self.assertEqual(said[-1], "image-hardening: 3 found, 1 of them fail the job")
        many = [report.Finding("image-world-writable", "medium", f"srv/{n:03}", "x") for n in range(45)]
        long = report.lines("image-hardening", many, 0)
        self.assertEqual((len(long), long[40], long[-1]), (42, "  ... and 5 more (all of them are in the report)", "image-hardening: 45 found, 0 of them fail the job"))

    def test_the_sarif_file_names_the_rule_the_level_and_the_place_of_each_finding(self):
        """The SARIF file names the rule, the level and the place of each finding.

        The file has one result for each finding, with the rule, the level SARIF knows, the place and the severity.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            json.loads - parses JSON text
            report.sarif - Write the findings as a SARIF file.
            self.assertEqual
        """
        document = json.loads(report.sarif("image-hardening", self.FOUND))
        run = document["runs"][0]
        self.assertEqual((document["version"], run["tool"]["driver"]["name"]), ("2.1.0", "image-hardening"))
        self.assertEqual([rule["id"] for rule in run["tool"]["driver"]["rules"]], ["image-label-missing", "image-run-as-root", "image-setid-file"])
        self.assertEqual([(one["ruleId"], one["level"], one["locations"][0]["physicalLocation"]["artifactLocation"]["uri"], one["properties"]["severity"]) for one in run["results"]],
                         [("image-label-missing", "note", "label/x", "low"), ("image-run-as-root", "error", "config/User", "high"), ("image-setid-file", "warning", "usr/bin/su", "medium")])
        self.assertEqual(json.loads(report.sarif("image-unauthorized", []))["runs"][0]["results"], [])


if __name__ == "__main__":
    unittest.main()
