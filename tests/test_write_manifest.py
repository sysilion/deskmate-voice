import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from helpers import load, run_main

manifest = load("write-manifest")


def bundle(into: Path, voice: str, platform: str) -> None:
    with zipfile.ZipFile(into / f"voice-{voice}-{platform}.zip", "w") as zf:
        zf.writestr("voice.json", json.dumps({"voice": voice, "platform": platform}))


class WriteManifestTest(unittest.TestCase):
    def write(self, *pairs: tuple[str, str]) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for voice, platform in pairs:
                bundle(out, voice, platform)
            run_main(manifest, "--dir", tmp, "--tag", "v9")
            return json.loads((out / "manifest.json").read_text(encoding="utf-8"))

    def test_simple_voice(self):
        got = self.write(("ko", "osx-arm64"))
        self.assertEqual(
            [(b["voice"], b["platform"]) for b in got["bundles"]], [("ko", "osx-arm64")]
        )
        self.assertEqual(
            got["bundles"][0]["url"],
            "https://github.com/sysilion/deskmate-voice/releases/download/v9/voice-ko-osx-arm64.zip",
        )

    def test_voice_with_hyphen(self):
        # 첫 하이픈에서 자르면 voice=en, platform=us-osx-arm64 가 된다.
        got = self.write(("en-us", "osx-arm64"), ("en-us", "win-x64"))
        self.assertEqual(
            [(b["voice"], b["platform"]) for b in got["bundles"]],
            [("en-us", "osx-arm64"), ("en-us", "win-x64")],
        )

    def test_name_must_match_voice_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with zipfile.ZipFile(out / "voice-ko-osx-arm64.zip", "w") as zf:
                zf.writestr("voice.json", json.dumps({"voice": "ko", "platform": "win-x64"}))
            with self.assertRaises(SystemExit):
                run_main(manifest, "--dir", tmp, "--tag", "v9")


if __name__ == "__main__":
    unittest.main()
