"""Putting a release on GitHub: gh is replaced by a stand-in that keeps releases the way the forge does, so what JDUB asks and what it does with the answers is what is tested."""
import json
import re
import subprocess
import unittest
from pathlib import Path

from tests import release_support as rs
from jdub import VERSION, JdubError
from jdub.release import publish

FLAGS_WITH_VALUE = ("--repo", "--title", "--notes-file")


class FakeGh:
    """A stand-in for gh: releases with files, drafts and ids, and a note of every call."""

    def __init__(self, releases=None, drop=(), shrink=(), fail=None):
        """Say what the forge holds and how it misbehaves.

        Inputs:
            releases: releases that are already there, as the API shows them (id, tag_name, draft, html_url, assets).
            drop: names of files the forge loses on upload.
            shrink: names of files it keeps only half of.
            fail: the first two words of a call that fails (["api", "-X"] fails every API call that has a method).
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.releases, self.drop, self.shrink, self.fail, self.calls = [dict(item) for item in (releases or [])], set(drop), set(shrink), fail, []

    def __call__(self, argv, **more):
        """Answer one call as gh would.

        Inputs:
            argv: gh and its words.
            more: the options of subprocess.run.
        Returns:
            The answer, as subprocess.run gives it.
        Calls:
            self.calls.append
            subprocess.CompletedProcess
            self.create - Make a draft from the files named, as `gh release create` does.
            re.search - finds a pattern in text
            json.dumps - writes JSON text
            self.releases.remove
        """
        words = list(argv[1:])
        self.calls.append(words)
        if self.fail and words[: len(self.fail)] == self.fail:
            return subprocess.CompletedProcess(argv, 1, "", "first line\nHTTP 403: Resource not accessible by integration")
        if words[:2] == ["release", "create"]:
            return self.create(argv, words)
        method = words[words.index("-X") + 1] if "-X" in words else "GET"
        path = next(word for word in words[1:] if word.startswith("repos/"))
        if path.endswith("/releases"):
            tag = re.search(r'tag_name == "([^"]+)"', words[words.index("--jq") + 1]).group(1)
            return subprocess.CompletedProcess(argv, 0, "".join(json.dumps({"id": item["id"], "draft": item["draft"], "url": item["html_url"]}) + "\n" for item in self.releases if item["tag_name"] == tag), "")
        item = next(release for release in self.releases if str(release["id"]) == path.rsplit("/", 1)[1])
        if method == "DELETE":
            self.releases.remove(item)
        elif method == "PATCH":
            item.update(draft=False, html_url=f"https://example.test/o/r/releases/tag/{item['tag_name']}")
        else:
            return subprocess.CompletedProcess(argv, 0, "".join(json.dumps(asset) + "\n" for asset in item["assets"]), "")
        return subprocess.CompletedProcess(argv, 0, "", "")

    def create(self, argv, words):
        """Make a draft from the files named, as `gh release create` does.

        Inputs:
            argv: gh and its words.
            words: the words after gh.
        Returns:
            The answer, as subprocess.run gives it.
        Calls:
            Path - builds a filesystem path
            self.releases.append
            subprocess.CompletedProcess
        """
        files, index = [], 3
        while index < len(words):
            files += [] if words[index].startswith("--") else [words[index]]
            index += 2 if words[index] in FLAGS_WITH_VALUE else 1
        assets = [{"name": Path(name).name, "size": Path(name).stat().st_size // (2 if Path(name).name in self.shrink else 1), "state": "uploaded"} for name in files if Path(name).name not in self.drop]
        number = 100 + len(self.releases)
        self.releases.append({"id": number, "tag_name": words[2], "draft": True, "html_url": f"https://example.test/o/r/releases/tag/untagged-{number}", "assets": assets})
        return subprocess.CompletedProcess(argv, 0, "https://example.test/draft\n", "")


@unittest.skipUnless(rs.have("openssl"), "OpenSSL is not installed, and it makes the keys that sign the folder")
class PublishTests(rs.Case):
    """A signed release folder, an environment that finds gh, and the way gh is replaced."""

    def setUp(self):
        """Make a signed release and a folder that holds a gh to find.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            rs.make_keys - Make an ECDSA key pair of the kind cosign makes, with OpenSSL.
            rs.sign_with - Sign SHA256SUMS the way cosign does it: ECDSA over SHA-256, written as base64 text.
        """
        super().setUp()
        keys = self.lab.path / "keys"
        self.out = self.made(RELEASE_PUBLIC_KEY=str(rs.make_keys(keys)))
        rs.sign_with(self.out, keys / "cosign.key")
        (self.lab.path / "bin").mkdir()
        (self.lab.path / "bin" / "gh").write_text("#!/bin/sh\n", encoding="utf-8")
        (self.lab.path / "bin" / "gh").chmod(0o755)
        self.env, self.lines = {"PATH": str(self.lab.path / "bin"), "GITHUB_REPOSITORY": "o/r", "GH_TOKEN": "token"}, []

    def put(self, fake, tag="", repo="", env=None):
        """Put the release on the forge that the stand-in stands for.

        Inputs:
            fake: the stand-in for gh.
            tag: the tag (default: v and the version).
            repo: OWNER/NAME (default: from the environment).
            env: the environment (default: the one of the test).
        Returns:
            The address of the public release.
        Calls:
            publish.publish - Put a release folder on GitHub: a draft, then a check that every file arrived whole, then public.
        """
        return publish.publish(self.out, tag, repo, env or self.env, self.lines.append, fake)

    def kinds(self, fake):
        """Name what each call of the stand-in was, in order.

        Inputs:
            fake: the stand-in for gh.
        Returns:
            For each call: list, create, delete, assets or publish.
        Calls:
            None.
        """
        names = []
        for words in fake.calls:
            names.append("create" if words[0] == "release" else "delete" if "DELETE" in words else "publish" if "PATCH" in words else "list" if "--paginate" in words else "assets")
        return names

    def test_the_release_is_drafted_then_checked_then_made_public_in_that_order(self):
        """Every file goes up as a draft, the forge is asked what it holds, and only then it is made public.

        The calls are in that order.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeGh - A stand-in for gh: releases with files, drafts and ids, and a note of every call.
            self.put - Put the release on the forge that the stand-in stands for.
            self.assertEqual
            self.kinds - Name what each call of the stand-in was, in order.
            Path - builds a filesystem path
            self.out.iterdir
            self.assertFalse
            self.assertIn
        """
        fake = FakeGh()
        link = self.put(fake)
        self.assertEqual(self.kinds(fake), ["list", "create", "list", "assets", "publish", "list"])
        create = fake.calls[1]
        self.assertEqual((create[2], "--draft" in create, "--verify-tag" in create, "--prerelease" in create), (f"v{VERSION}", True, True, True))
        self.assertEqual(sorted(Path(word).name for word in create if word.startswith(str(self.out))), sorted(path.name for path in self.out.iterdir()))
        self.assertEqual(link, f"https://example.test/o/r/releases/tag/v{VERSION}")
        self.assertFalse(fake.releases[0]["draft"])
        self.assertIn("each is whole", self.lines[-1])

    def test_a_folder_that_does_not_check_out_is_not_put_on_the_forge(self):
        """A changed file, and a folder that is not signed, stop before gh is asked anything.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeGh - A stand-in for gh: releases with files, drafts and ids, and a note of every call.
            self.assertRaisesRegex
            self.put - Put the release on the forge that the stand-in stands for.
            rs.seal - Write RELEASE.json and SHA256SUMS again for a changed folder.
            self.assertEqual
        """
        fake = FakeGh()
        with (self.out / "jdub-setup.sh").open("ab") as handle:
            handle.write(b"\n# changed\n")
        with self.assertRaisesRegex(JdubError, "does not check out"):
            self.put(fake)
        (self.out / "SHA256SUMS.sig").unlink()
        rs.seal(self.out)
        with self.assertRaisesRegex(JdubError, "does not check out.*not signed"):
            self.put(fake)
        self.assertEqual(fake.calls, [])

    def test_a_tag_that_does_not_name_the_version_or_a_repository_that_is_not_one_is_refused(self):
        """The tag must be the version of the folder, with or without the v; the repository must be OWNER/NAME.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeGh - A stand-in for gh: releases with files, drafts and ids, and a note of every call.
            self.subTest
            self.assertRaisesRegex
            self.put - Put the release on the forge that the stand-in stands for.
            self.assertEqual
        """
        fake = FakeGh()
        for tag in ("v9.9.9", '0.1.0" or true', "latest"):
            with self.subTest(tag=tag), self.assertRaisesRegex(JdubError, "does not name version"):
                self.put(fake, tag=tag)
        for repo in ("nothing", "a/b/c", "o/r; rm"):
            with self.subTest(repo=repo), self.assertRaisesRegex(JdubError, "OWNER/NAME"):
                self.put(fake, repo=repo, env={"PATH": self.env["PATH"]})
        self.assertEqual(fake.calls, [])
        self.put(FakeGh(), tag=VERSION)

    def test_no_gh_is_said_in_words(self):
        """On a computer without gh the message says what to do.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            self.put - Put the release on the forge that the stand-in stands for.
            FakeGh - A stand-in for gh: releases with files, drafts and ids, and a note of every call.
        """
        with self.assertRaisesRegex(JdubError, "gh, the GitHub command line, is not installed"):
            self.put(FakeGh(), env={"PATH": str(self.lab.path / "nowhere"), "GITHUB_REPOSITORY": "o/r"})

    def test_a_public_release_is_never_replaced_and_an_unfinished_draft_is_removed(self):
        """A public release of the tag stops the run.

        A draft left by an earlier try is deleted before the new one is made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            self.put - Put the release on the forge that the stand-in stands for.
            FakeGh - A stand-in for gh: releases with files, drafts and ids, and a note of every call.
            self.assertEqual
            self.kinds - Name what each call of the stand-in was, in order.
            self.assertIn
        """
        tag = f"v{VERSION}"
        old = {"id": 7, "tag_name": tag, "draft": False, "html_url": "https://example.test/old", "assets": []}
        with self.assertRaisesRegex(JdubError, "already public"):
            self.put(FakeGh([old]))
        fake = FakeGh([{**old, "draft": True}])
        self.put(fake)
        self.assertEqual(self.kinds(fake), ["list", "delete", "create", "list", "assets", "publish", "list"])
        self.assertEqual([item["draft"] for item in fake.releases], [False])
        self.assertIn("removed the unfinished draft", self.lines[0])

    def test_a_draft_that_is_not_the_folder_is_left_a_draft_and_never_made_public(self):
        """A file lost on upload and a file cut short each stop the run before the release is made public.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.out.iterdir
            FakeGh - A stand-in for gh: releases with files, drafts and ids, and a note of every call.
            self.subTest
            self.assertRaisesRegex
            re.escape
            self.put - Put the release on the forge that the stand-in stands for.
            self.assertNotIn
            self.kinds - Name what each call of the stand-in was, in order.
            self.assertTrue
        """
        names = sorted(path.name for path in self.out.iterdir())
        for fake, said in ((FakeGh(drop=[names[0]]), f"{names[0]} did not arrive"), (FakeGh(shrink=[names[1]]), f"{names[1]} is ")):
            with self.subTest(said=said), self.assertRaisesRegex(JdubError, f"left a draft.*{re.escape(said)}"):
                self.put(fake)
            self.assertNotIn("publish", self.kinds(fake))
            self.assertTrue(fake.releases[0]["draft"])

    def test_gh_failing_is_said_with_its_own_last_line(self):
        """An answer of 403 from the forge ends the run with what gh said.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            self.put - Put the release on the forge that the stand-in stands for.
            FakeGh - A stand-in for gh: releases with files, drafts and ids, and a note of every call.
        """
        with self.assertRaisesRegex(JdubError, "gh api repos/o/r/releases failed: HTTP 403: Resource not accessible"):
            self.put(FakeGh(fail=["api"]))


if __name__ == "__main__":
    unittest.main()
