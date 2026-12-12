"""An image saved as an archive, read with no engine: the layers are stacked the way an engine does it, and the patterns of the rules match the way a .gitignore file does."""
import gzip
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from typing import List

from tests import archives, support  # noqa: F401  (support puts src on the path)
from jdub.ci import globs, layers


class Base(unittest.TestCase):
    """A folder for the archives of a test."""

    def setUp(self):
        """Make the folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            self.addCleanup
            Path - builds a filesystem path
        """
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def read(self, *made: bytes, config=None, style: str = "docker") -> layers.Image:
        """Save layers as an image and read it.

        Inputs:
            made: the layers from the bottom to the top.
            config: the configuration, or none for the usual one.
            style: docker or oci.
        Returns:
            The image.
        Calls:
            layers.read - Read an image saved with docker save (or podman save, or an OCI layout) from its file.
            archives.save - Write an image as an archive.
        """
        return layers.read(archives.save(self.dir / "image.tar", list(made), config, style))


class LayerTests(Base):
    """The files of an image are what its layers stack up to."""

    def test_a_file_of_a_higher_layer_takes_the_place_of_the_one_below_and_the_rest_stays(self):
        """The upper layer's mode and size win; what only the lower layer has is still there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.read - Save layers as an image and read it.
            archives.layer - Make the bytes of one layer.
            self.assertEqual
            self.assertIn
        """
        image = self.read(archives.layer([("usr/bin/su", "file", 0o755, "old"), ("etc/hosts", "file", 0o644, "x")]),
                          archives.layer([("usr/bin/su", "file", 0o4755, "newer text"), ("usr/bin/new", "file", 0o700, "")]))
        self.assertEqual((image.items["usr/bin/su"].mode, image.items["usr/bin/su"].size), (0o4755, len("newer text")))
        self.assertIn("etc/hosts", image.items)
        self.assertEqual(image.items["usr/bin/new"].mode, 0o700)
        self.assertEqual(sorted(image.items), ["etc/hosts", "usr/bin/new", "usr/bin/su"])

    def test_a_whiteout_deletes_a_name_with_what_is_in_it_and_an_opaque_marker_empties_a_folder(self):
        """A whiteout deletes a name, and an opaque marker empties a folder.

        .wh.NAME deletes NAME (a folder with all of it) from the layers below, and .wh..wh..opq empties its folder.

        What the same layer adds stays, because a layer hides only what is below it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.read - Save layers as an image and read it.
            archives.layer - Make the bytes of one layer.
            self.assertEqual
        """
        image = self.read(archives.layer([("a", "dir", 0o755), ("a/one", "file", 0o644, "1"), ("a/b", "dir", 0o755), ("a/b/deep", "file", 0o644, "2"), ("keep", "file", 0o644, "k"),
                                          ("pkg", "dir", 0o755), ("pkg/old", "file", 0o644, "o"), ("pkg/older", "file", 0o644, "o")]),
                          archives.layer([("a/.wh.b", "file", 0o644, ""), ("pkg/.wh..wh..opq", "file", 0o644, ""), ("pkg/fresh", "file", 0o644, "f"), (".wh.keep", "file", 0o644, "")]))
        self.assertEqual(sorted(image.items), ["a", "a/one", "pkg", "pkg/fresh"])

    def test_what_each_thing_is_and_its_bits_are_kept(self):
        """Files, links, folders and pipes are told apart, with their special bits.

        A file, a hard link, a folder, a symbolic link and a pipe are told apart, with setuid, setgid and sticky bits.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.read - Save layers as an image and read it.
            archives.layer - Make the bytes of one layer.
            self.assertEqual
        """
        image = self.read(archives.layer([("d", "dir", 0o1777), ("f", "file", 0o6755, "abc"), ("h", "hard", 0o4755, "f"), ("s", "link", 0o777, "f"), ("p", "other", 0o600)]))
        kinds = {path: (item.kind, item.mode, item.size) for path, item in image.items.items()}
        self.assertEqual(kinds, {"d": ("dir", 0o1777, 0), "f": ("file", 0o6755, 3), "h": ("file", 0o4755, 0), "s": ("link", 0o777, 0), "p": ("other", 0o600, 0)})

    def test_the_names_of_the_members_are_made_plain(self):
        """The names of archive members are made into plain paths.

        A name with ./ or / at its start, or a folder name with a / at its end, is the plain path; the top folder is nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.read - Save layers as an image and read it.
            archives.layer - Make the bytes of one layer.
            self.assertEqual
            layers.norm
        """
        image = self.read(archives.layer([("./", "dir", 0o755), (".", "dir", 0o755), ("./usr/", "dir", 0o755), ("/etc/hosts", "file", 0o644, ""), ("./usr/bin//ls", "file", 0o755, "")]))
        self.assertEqual(sorted(image.items), ["etc/hosts", "usr", "usr/bin/ls"])
        self.assertEqual(layers.norm("./a//b/"), "a/b")

    def test_the_text_of_passwd_is_the_one_of_the_last_layer_that_has_it_and_gone_when_it_is_deleted(self):
        """The users come from /etc/passwd as the top layer leaves it.

        The users of the image come from /etc/passwd as the top layer leaves it, and from nowhere when it is gone.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            archives.layer - Make the bytes of one layer.
            self.assertEqual
            self.read - Save layers as an image and read it.
        """
        low, high = archives.layer([("etc/passwd", "file", 0o644, "root:x:0:0::/root:/bin/sh\n")]), archives.layer([("etc/passwd", "file", 0o644, "app:x:7:7::/:/bin/sh\n")])
        self.assertEqual(self.read(low, high).passwd, "app:x:7:7::/:/bin/sh\n")
        self.assertEqual(self.read(low).passwd, "root:x:0:0::/root:/bin/sh\n")
        self.assertEqual(self.read(low, archives.layer([("etc/.wh.passwd", "file", 0o644, "")])).passwd, "")
        self.assertEqual(self.read(archives.layer([("etc/hosts", "file", 0o644, "")])).passwd, "")

    def test_the_configuration_is_read_whole(self):
        """The user, environment, labels and history come back as the file holds them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.read - Save layers as an image and read it.
            archives.layer - Make the bytes of one layer.
            archives.config_with - Make a configuration with other settings in its config part.
            self.assertEqual
        """
        image = self.read(archives.layer([]), config=archives.config_with(User="app", Env=["A=1"]))
        self.assertEqual(image.config["config"]["User"], "app")
        self.assertEqual(image.config["config"]["Env"], ["A=1"])
        self.assertEqual(len(image.config["history"]), 2)

    def test_layers_packed_with_gzip_and_the_layout_of_the_open_container_initiative_are_read_too(self):
        """A gzip layer, an OCI layout, and both together give the same files as the plain ones.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.read - Save layers as an image and read it.
            archives.layer - Make the bytes of one layer.
            self.assertEqual
        """
        things = [("etc", "dir", 0o755), ("etc/passwd", "file", 0o644, "u:x:5:5::/:/bin/sh\n"), ("bin/x", "file", 0o4755, "x")]
        plain = self.read(archives.layer(things))
        for compress, style in ((True, "docker"), (False, "oci"), (True, "oci")):
            image = self.read(archives.layer(things, compress=compress), style=style)
            self.assertEqual((image.items, image.passwd, image.config), (plain.items, plain.passwd, plain.config), (compress, style))

    def test_an_archive_that_is_not_an_image_says_what_is_wrong_with_it(self):
        """A broken archive ends in the error of the reader.

        A file that is no tar, a tar with no manifest, a missing layer and a broken one each end in the error of the reader.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            layers.read - Read an image saved with docker save (or podman save, or an OCI layout) from its file.
            tarfile.open - opens a tar archive
            archives.add - Put a file in an archive.
            json.dumps - writes JSON text
            archives.layer - Make the bytes of one layer.
            archives.save - Write an image as an archive.
            gzip.compress
            self.assertRaises
        """
        path = self.dir / "x.tar"
        with self.assertRaisesRegex(layers.ImageError, "cannot be read as an image"):
            layers.read(self.dir / "missing.tar")
        path.write_bytes(b"this is not a tar file at all" * 40)
        with self.assertRaisesRegex(layers.ImageError, "cannot be read as an image"):
            layers.read(path)
        with tarfile.open(path, "w") as tar:
            archives.add(tar, "hello.txt", b"hi")
        with self.assertRaisesRegex(layers.ImageError, "neither manifest.json nor index.json"):
            layers.read(path)
        with tarfile.open(path, "w") as tar:
            archives.add(tar, "manifest.json", json.dumps([{"Config": "c.json", "Layers": ["l/layer.tar"]}]).encode())
        with self.assertRaisesRegex(layers.ImageError, "holds no file c.json"):
            layers.read(path)
        with tarfile.open(path, "w") as tar:
            archives.add(tar, "manifest.json", json.dumps([{"Config": "c.json", "Layers": ["l/layer.tar"]}]).encode())
            archives.add(tar, "c.json", b"{}")
        with self.assertRaisesRegex(layers.ImageError, "the layer l/layer.tar is not in the archive"):
            layers.read(path)
        with tarfile.open(path, "w") as tar:
            archives.add(tar, "manifest.json", json.dumps([{"Config": "c.json", "Layers": ["l/layer.tar"]}]).encode())
            archives.add(tar, "c.json", b"{not json")
            archives.add(tar, "l/layer.tar", archives.layer([]))
        with self.assertRaisesRegex(layers.ImageError, "JSONDecodeError"):
            layers.read(path)
        archives.save(path, [b"neither a tar nor a gzip file" * 30])
        with self.assertRaisesRegex(layers.ImageError, "layer0/layer.tar cannot be read"):
            layers.read(path)
        archives.save(path, [gzip.compress(archives.layer([("a", "file", 0o644, "x" * 5000)]))[:60]])
        with self.assertRaises(layers.ImageError):
            layers.read(path)


class GlobTests(unittest.TestCase):
    """The patterns of the rules are written like the lines of a .gitignore file."""

    def first(self, patterns: List[str], path: str, folder: bool = False):
        """Ask which of the patterns a path matches.

        Inputs:
            patterns: the patterns.
            path: the path.
            folder: whether the path is a folder.
        Returns:
            The pattern, or None.
        Calls:
            globs.Matcher - A list of patterns, compiled once, that says which of them a path matches.
        """
        return globs.Matcher(patterns).first(path, folder)

    def test_a_name_matches_anywhere_and_a_path_with_a_slash_starts_at_the_top(self):
        """*.pem matches in any folder, and docs/*.md only in docs at the top, and * stops at a slash.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.first - Ask which of the patterns a path matches.
            self.assertIsNone
        """
        self.assertEqual(self.first(["*.pem"], "etc/pki/tls/cert.pem"), "*.pem")
        self.assertEqual(self.first(["*.pem"], "cert.pem"), "*.pem")
        self.assertIsNone(self.first(["*.pem"], "cert.pem.txt"))
        self.assertEqual(self.first(["docs/*.md"], "docs/a.md"), "docs/*.md")
        self.assertIsNone(self.first(["docs/*.md"], "x/docs/a.md"))
        self.assertIsNone(self.first(["docs/*.md"], "docs/sub/a.md"))
        self.assertEqual(self.first(["home/*/.ssh/"], "home/me/.ssh/id_rsa"), "home/*/.ssh/")
        self.assertIsNone(self.first(["home/*/.ssh/"], "home/me/x/.ssh/id_rsa"))

    def test_two_stars_stand_for_any_folders_and_none_too(self):
        """**/ in front of a path matches it at the top and below any number of folders; ? is one character.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.first - Ask which of the patterns a path matches.
            self.assertIsNone
        """
        for path in (".docker/config.json", "root/.docker/config.json", "a/b/c/.docker/config.json"):
            self.assertEqual(self.first(["**/.docker/config.json"], path), "**/.docker/config.json", path)
        self.assertIsNone(self.first(["**/.docker/config.json"], "root/x.docker/config.json"))
        self.assertEqual(self.first(["a/**/z"], "a/z"), "a/**/z")
        self.assertEqual(self.first(["a/**/z"], "a/b/c/z"), "a/**/z")
        self.assertEqual(self.first(["id_?sa"], "x/id_rsa"), "id_?sa")
        self.assertIsNone(self.first(["id_?sa"], "x/id_rrsa"))

    def test_a_slash_at_the_end_means_a_folder_and_what_is_inside_a_match_matches(self):
        """A pattern with a / at its end matches a folder and what is inside it.

        dist/ matches a folder and everything in it, and not a file of that name; a matching file or folder covers what is in it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.first - Ask which of the patterns a path matches.
            self.assertIsNone
        """
        self.assertEqual(self.first([".git/"], "opt/app/.git", folder=True), ".git/")
        self.assertEqual(self.first([".git/"], "opt/app/.git/config"), ".git/")
        self.assertIsNone(self.first([".git/"], "opt/app/.git"))
        self.assertIsNone(self.first([".git/"], "opt/app/.gitignore"))
        self.assertEqual(self.first(["id_rsa"], "home/me/id_rsa/inside"), "id_rsa")
        self.assertEqual(self.first(["/etc/shadow"], "etc/shadow"), "/etc/shadow")
        self.assertIsNone(self.first(["/etc/shadow"], "usr/etc/shadow"))

    def test_the_first_pattern_that_matches_is_the_one_named_and_an_empty_pattern_matches_nothing(self):
        """The first pattern that matches is the one named; a blank pattern matches nothing.

        The answer is the pattern as it was written, in the order of the list; a blank or a lone slash is ignored.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.first - Ask which of the patterns a path matches.
            self.assertIsNone
        """
        self.assertEqual(self.first(["*.key", "*.pem", "id_*"], "a/b.pem"), "*.pem")
        self.assertIsNone(self.first(["", "/", "//"], "anything"))
        self.assertIsNone(self.first([], "anything"))


if __name__ == "__main__":
    unittest.main()
