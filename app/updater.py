"""Finds and installs new versions from the public GitHub repo.

A version is a Git tag such as v1.2.0. Only code is replaced: data/ is never touched.
"""
import io
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from .http_client import SourceError

API = "https://api.github.com"
SITE = "https://github.com"
KEEP = {"data", ".venv", ".runtime", ".git"}  # never replaced, even if a download contains them
NEEDED = ("VERSION", "app/server.py", "config/config.json", "web/index.html", "Start Vinyl Deals.command")
MAX_UNPACKED = 50_000_000
BACKUPS_KEPT = 3


class UpdateError(ValueError):
    """A message that is safe to show to the user."""


def parse_version(text):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", str(text).strip())
    return tuple(int(part) for part in match.groups()) if match else None


class Updater:
    def __init__(self, root, data_dir, repository, version, http):
        self.root, self.data_dir = Path(root), Path(data_dir)
        self.repository, self.version, self.http = repository, version, http
        self.work = self.root / ".runtime"
        self.latest = None  # newer version number, or None

    def check(self):
        """Returns the newest version number if it is newer than this one."""
        try:
            tags = self.http.get_json("{}/repos/{}/tags?per_page=100".format(API, self.repository))
            versions = [v for v in (parse_version(tag["name"]) for tag in tags) if v]
        except (SourceError, KeyError, TypeError):
            raise UpdateError("Could not check for a new version. Try again later.")
        newest = max(versions, default=None)
        newer = newest and newest > parse_version(self.version)
        self.latest = "{}.{}.{}".format(*newest) if newer else None
        return self.latest

    def install(self):
        if (self.root / ".git").exists():
            raise UpdateError("This is the developer's copy. Update it with Git instead.")
        if not self.latest:
            raise UpdateError("You already have the newest version.")
        staged = self.download(self.latest)
        backup = self.back_up_data()
        self.try_out(staged, backup)
        self.swap(staged)

    def fresh_folder(self, name):
        folder = self.work / name
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        return folder

    def download(self, version):
        """Unpacks the new version beside the app and checks that it is complete."""
        url = "{}/{}/archive/refs/tags/v{}.zip".format(SITE, self.repository, version)
        try:
            body, _ = self.http.get(url)
            archive = zipfile.ZipFile(io.BytesIO(body))
        except (SourceError, zipfile.BadZipFile):
            raise UpdateError("The new version could not be downloaded. Nothing was changed.")
        folder = self.fresh_folder("new-version")
        files = [item for item in archive.infolist() if not item.is_dir()]
        if sum(item.file_size for item in files) > MAX_UNPACKED:
            raise UpdateError("The new version looks wrong, so it was not installed.")
        for item in files:
            parts = item.filename.split("/")[1:]  # GitHub puts everything in one folder
            mode = item.external_attr >> 16
            if not parts or any(part in ("", ".", "..") or "\\" in part for part in parts) or mode & 0o170000 == 0o120000:
                raise UpdateError("The new version looks wrong, so it was not installed.")
            if parts[0] in KEEP:
                continue
            target = folder.joinpath(*parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(item))
            target.chmod(0o755 if target.suffix == ".command" or mode & 0o100 else 0o644)
        complete = all((folder / name).is_file() for name in NEEDED)
        if not complete or parse_version((folder / "VERSION").read_text()) != parse_version(version):
            raise UpdateError("The new version is incomplete, so it was not installed.")
        return folder

    def back_up_data(self):
        folder = self.work / "backups"
        name = "data-{}-{}".format(self.version, datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
        self.data_dir.mkdir(parents=True, exist_ok=True)
        shutil.copytree(self.data_dir, folder / name, ignore=shutil.ignore_patterns("cache"))
        for old in sorted(folder.glob("data-*"), key=lambda p: p.stat().st_ctime)[:-BACKUPS_KEPT]:
            shutil.rmtree(old)
        return folder / name

    def try_out(self, staged, backup):
        """Starts the new version against a copy of the data, before anything is replaced."""
        trial = self.fresh_folder("trial-data")
        shutil.copytree(backup, trial / "data")
        try:
            result = subprocess.run(
                [sys.executable, "-B", "-m", "app.server", "--check", str(trial / "data")],
                cwd=str(staged), capture_output=True, text=True, timeout=60,
            )
        except (subprocess.TimeoutExpired, OSError):
            result = None
        shutil.rmtree(trial)
        if result is None or result.returncode:
            print(result.stderr if result else "")
            raise UpdateError("The new version did not start correctly, so this one was kept.")

    def swap(self, staged):
        previous = self.fresh_folder("previous-version")
        done = []
        try:
            for new in sorted(staged.iterdir()):
                current = self.root / new.name
                had_one = current.exists()
                if had_one:
                    current.rename(previous / new.name)
                done.append((current, had_one))
                new.rename(current)
        except OSError:
            for current, had_one in reversed(done):
                if current.exists():
                    current.rename(staged / current.name)
                if had_one:
                    (previous / current.name).rename(current)
            raise UpdateError("The update could not be installed, so this version was kept.")
