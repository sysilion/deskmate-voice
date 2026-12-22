import hashlib
import tempfile
import unittest
from pathlib import Path

from helpers import load

build = load("build-bundle")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class FetchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, self.tmp)
        self.source = self.tmp / "upstream.tar.bz2"
        self.data = b"upstream archive" * 1000
        self.source.write_bytes(self.data)
        self.url = self.source.as_uri()
        self.into = self.tmp / "cache" / "upstream.tar.bz2"

    def test_downloads_and_checks(self):
        build.fetch(self.url, self.into, sha256(self.data))
        self.assertEqual(self.into.read_bytes(), self.data)
        self.assertEqual(list(self.into.parent.iterdir()), [self.into])

    def test_rejects_wrong_hash_and_leaves_nothing(self):
        with self.assertRaises(SystemExit):
            build.fetch(self.url, self.into, "0" * 64)
        self.assertEqual(list(self.into.parent.iterdir()), [])

    def test_replaces_truncated_cache(self):
        # 받다 끊긴 파일이 남아 있어도 다시 받아야 한다.
        self.into.parent.mkdir(parents=True)
        self.into.write_bytes(self.data[:100])
        build.fetch(self.url, self.into, sha256(self.data))
        self.assertEqual(self.into.read_bytes(), self.data)

    def test_reuses_good_cache_without_network(self):
        self.into.parent.mkdir(parents=True)
        self.into.write_bytes(self.data)
        build.fetch((self.tmp / "gone").as_uri(), self.into, sha256(self.data))
        self.assertEqual(self.into.read_bytes(), self.data)

    def test_every_upstream_is_pinned(self):
        for name, plat in build.PLATFORMS.items():
            self.assertRegex(plat.get("sha256", ""), r"^[0-9a-f]{64}$", name)
        for name, voice in build.VOICES.items():
            self.assertRegex(voice.get("sha256", ""), r"^[0-9a-f]{64}$", name)


if __name__ == "__main__":
    unittest.main()
