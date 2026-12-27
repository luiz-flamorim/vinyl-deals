import io
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from app import config
from app.http_client import SourceError
from app.updater import UpdateError, Updater, parse_version

CODE = ("app", "config", "web", "VERSION", "Start Vinyl Deals.command")


def release(version, changes=None, skip=()):
    """A zip like GitHub's, made from this code with a new version number."""
    files = {}
    for name in CODE:
        path = config.ROOT / name
        for file in [path] if path.is_file() else path.rglob("*"):
            if file.is_file() and "__pycache__" not in file.parts:
                files[str(file.relative_to(config.ROOT))] = file.read_bytes()
    files["VERSION"] = version.encode()
    files.update(changes or {})
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, body in files.items():
            if name not in skip:
                archive.writestr("vinyl-deals-{}/{}".format(version, name), body)
    return buffer.getvalue()


class FakeGitHub:
    def __init__(self, body, *tags):
        self.body, self.tags = body, tags

    def get_json(self, url):
        return [{"name": tag} for tag in self.tags]

    def get(self, url):
        return self.body, {}


class Updates(unittest.TestCase):
    def setUp(self):
        (config.ROOT / ".runtime").mkdir(exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=config.ROOT / ".runtime")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in CODE:
            source = config.ROOT / name
            (shutil.copytree if source.is_dir() else shutil.copy)(source, self.root / name)
        (self.root / "VERSION").write_text("1.1.0")
        (self.root / "data").mkdir()
        (self.root / "data" / "settings.json").write_text('{"postcode": "SW1A 1AA"}')

    def updater(self, body, *tags):
        updater = Updater(self.root, self.root / "data", "a/b", "1.1.0", FakeGitHub(body, *(tags or ("v1.2.0",))))
        updater.check()
        return updater

    def unchanged(self):
        self.assertEqual((self.root / "VERSION").read_text(), "1.1.0")
        self.assertTrue((self.root / "app" / "server.py").exists())
        self.assertTrue((self.root / "data" / "settings.json").exists())

    def test_versions_compare_as_numbers(self):
        self.assertGreater(parse_version("v1.10.0"), parse_version("1.9.9"))
        self.assertIsNone(parse_version("v2-beta"))
        self.assertEqual(self.updater(b"", "v1.9.0", "v1.10.0", "test").latest, "1.10.0")
        self.assertIsNone(self.updater(b"", "v1.1.0", "v1.0.0").latest)

    def test_offline_check(self):
        updater = self.updater(b"")
        with mock.patch.object(updater.http, "get_json", side_effect=SourceError("x")):
            self.assertRaises(UpdateError, updater.check)

    def test_install_replaces_code_and_keeps_data(self):
        body = release("1.2.0", {"web/new.txt": b"new", "data/settings.json": b"{}"})
        self.updater(body).install()
        self.assertEqual((self.root / "VERSION").read_text(), "1.2.0")
        self.assertTrue((self.root / "web" / "new.txt").exists())
        self.assertIn("SW1A 1AA", (self.root / "data" / "settings.json").read_text())
        backup, = (self.root / ".runtime" / "backups").iterdir()
        self.assertIn("SW1A 1AA", (backup / "settings.json").read_text())
        self.assertTrue((self.root / "Start Vinyl Deals.command").stat().st_mode & 0o100)

    def test_bad_releases_change_nothing(self):
        bad = {
            "not a zip": b"hello",
            "incomplete": release("1.2.0", skip=("app/server.py",)),
            "wrong version": release("1.3.0"),
            "escapes": release("1.2.0", {"../../evil.txt": b"x"}),
            "does not start": release("1.2.0", {"app/orchestrator.py": b"import nothing_here"}),
        }
        for name, body in bad.items():
            with self.subTest(name), mock.patch("builtins.print"):
                self.assertRaises(UpdateError, self.updater(body).install)
                self.unchanged()

    def test_failed_swap_is_undone(self):
        updater = self.updater(release("1.2.0"))
        real, calls = Path.rename, []

        def rename(path, target):
            calls.append(path)
            if len(calls) == 6:
                raise OSError("disk full")
            return real(path, target)

        with mock.patch.object(Path, "rename", rename):
            self.assertRaises(UpdateError, updater.install)
        self.unchanged()
        self.assertTrue((self.root / "config" / "config.json").exists())

    def test_developer_copy_is_refused(self):
        (self.root / ".git").mkdir()
        self.assertRaises(UpdateError, self.updater(release("1.2.0")).install)
        self.unchanged()


if __name__ == "__main__":
    unittest.main()
