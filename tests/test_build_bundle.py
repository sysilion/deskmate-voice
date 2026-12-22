import hashlib
import io
import json
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from helpers import load, run_main

build = load("build-bundle")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tar_bz2(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:bz2") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o755
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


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


class BuildTest(unittest.TestCase):
    """가짜 업스트림 아카이브로 번들 하나를 끝까지 굽는다. 네트워크는 쓰지 않는다."""

    def test_bundle(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, tmp)
        cache, out = tmp / "cache", tmp / "dist"
        cache.mkdir()

        plat = dict(build.PLATFORMS["linux-x64"])
        voice = dict(build.VOICES["ko"])
        sherpa = tar_bz2(
            {
                "sherpa/bin/sherpa-onnx-offline-tts": b"exe",
                "sherpa/bin/sherpa-onnx-vad": b"unused",
                "sherpa/lib/libonnxruntime.so": b"lib",
            }
        )
        espeak = {f"m/espeak-ng-data/{n}": n.encode() for n in build.ESPEAK_COMMON}
        model = tar_bz2(
            {
                **espeak,
                "m/espeak-ng-data/ko_dict": b"ko",
                "m/espeak-ng-data/en_dict": b"unused",
                "m/espeak-ng-data/lang/ko": b"lang",
                "m/ko_KO-kss_low.onnx": b"onnx",
                "m/ko_KO-kss_low.onnx.json": b"{}",
                "m/tokens.txt": b"tokens",
            }
        )
        (cache / plat["asset"]).write_bytes(sherpa)
        (cache / voice["archive"]).write_bytes(model)
        plat["sha256"], voice["sha256"] = sha256(sherpa), sha256(model)

        with mock.patch.dict(build.PLATFORMS, {"linux-x64": plat}), mock.patch.dict(
            build.VOICES, {"ko": voice}
        ):
            args = ("--platform", "linux-x64", "--voice", "ko", "--out", str(out), "--cache", str(cache))
            run_main(build, *args)
            first = (out / "voice-ko-linux-x64.zip").read_bytes()
            run_main(build, *args)
            second = (out / "voice-ko-linux-x64.zip").read_bytes()

        self.assertEqual(first, second, "같은 입력이면 같은 zip 이어야 한다")
        # 캐시에는 받은 원본만 남는다. 풀어 놓은 작업 폴더가 CI 캐시에 실리면 안 된다.
        self.assertEqual(sorted(p.name for p in cache.iterdir()), sorted([plat["asset"], voice["archive"]]))

        with zipfile.ZipFile(out / "voice-ko-linux-x64.zip") as zf:
            names = set(zf.namelist())
            spec = json.loads(zf.read("voice.json"))
        self.assertIn("bin/sherpa-onnx-offline-tts", names)
        self.assertNotIn("bin/sherpa-onnx-vad", names)
        self.assertNotIn("espeak-ng-data/en_dict", names)
        self.assertEqual(spec["exe"], "bin/sherpa-onnx-offline-tts")
        # 담는 것마다 라이선스가 다르다. 고지와 전문이 번들에 같이 가야 한다.
        self.assertIn("licenses/NOTICE.md", names)
        for path in build.LICENSES.iterdir():
            self.assertIn(f"licenses/{path.name}", names)
        self.assertEqual(spec["licenses"], "licenses")
        self.assertEqual(load("check-bundle").check(out / "voice-ko-linux-x64.zip"), [])


if __name__ == "__main__":
    unittest.main()
