import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from helpers import load

checker = load("check-bundle")

SPEC = {
    "voice": "ko",
    "platform": "linux-x64",
    "exe": "bin/sherpa-onnx-offline-tts",
    "libDir": "lib",
    "model": "ko_KO-kss_low.onnx",
    "tokens": "tokens.txt",
    "dataDir": "espeak-ng-data",
    "licenses": "licenses",
}
FILES = [
    "lib/libonnxruntime.so",
    "ko_KO-kss_low.onnx",
    "tokens.txt",
    "espeak-ng-data/phontab",
    "licenses/NOTICE.md",
]


class CheckBundleTest(unittest.TestCase):
    def bundle(self, *, skip: str = "", exe_mode: int = 0o755, spec: dict | None = None) -> Path:
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, tmp)
        path = tmp / "voice-ko-linux-x64.zip"
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("voice.json", json.dumps(spec or SPEC))
            info = zipfile.ZipInfo("bin/sherpa-onnx-offline-tts")
            info.external_attr = exe_mode << 16
            if skip != info.filename:
                zf.writestr(info, b"exe")
            for name in FILES:
                if name != skip:
                    zf.writestr(name, b"x")
        return path

    def test_good(self):
        self.assertEqual(checker.check(self.bundle()), [])

    def test_missing_pieces(self):
        for name in FILES + ["bin/sherpa-onnx-offline-tts"]:
            with self.subTest(name=name):
                self.assertNotEqual(checker.check(self.bundle(skip=name)), [])

    def test_exe_without_permission(self):
        self.assertNotEqual(checker.check(self.bundle(exe_mode=0o644)), [])

    def test_unknown_platform(self):
        spec = {**SPEC, "platform": "linux-arm64"}
        path = self.bundle(spec=spec)
        renamed = path.with_name("voice-ko-linux-arm64.zip")
        path.rename(renamed)
        self.assertNotEqual(checker.check(renamed), [])

    def test_too_many_entries(self):
        path = self.bundle()
        with zipfile.ZipFile(path, "a") as zf:
            for i in range(checker.MAX_ENTRIES):
                zf.writestr(f"espeak-ng-data/extra{i}", b"")
        self.assertNotEqual(checker.check(path), [])

    def test_name_mismatch(self):
        self.assertNotEqual(checker.check(self.bundle(spec={**SPEC, "platform": "win-x64"})), [])


if __name__ == "__main__":
    unittest.main()
