#!/usr/bin/env python3
"""deskmate 가 받아 쓸 음성 번들 하나를 굽는다.

sherpa-onnx 배포본과 음성 모델에서 **말하는 데 필요한 것만** 남긴다. 둘 다 그대로
쓰면 143MB인데, 대부분은 쓰지 않는 것이다 — 음성 인식·VAD 실행 파일, 그리고 전
세계 언어의 발음 사전 18MB.

  python tools/build-bundle.py --platform osx-arm64 --out dist

남기는 것:
  bin/          말하는 실행 파일 하나
  lib/          그 실행 파일이 실제로 링크하는 라이브러리만
  espeak-ng-data/  이 음성이 쓰는 언어 사전과 공용 표만
  *.onnx, tokens.txt, *.onnx.json
  licenses/     담긴 것들의 라이선스 전문과 고지(NOTICE.md)
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

SHERPA_VERSION = "v1.13.8"
SHERPA_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
MODEL_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models"

# 플랫폼마다 배포본 이름과 라이브러리 확장자가 다르다.
#
# sha256 은 받은 원본의 해시다. 여기 담기는 실행 파일은 deskmate 사용자 PC 에서
# 돌아가므로, 업스트림 자산이 바뀌면 조용히 다시 굽지 않고 멈춘다. sherpa-onnx 쪽은
# 업스트림 릴리스가 공개한 digest 와 대조했다. 버전을 올리면 같이 고친다.
PLATFORMS = {
    "osx-arm64": {
        "asset": f"sherpa-onnx-{SHERPA_VERSION}-osx-arm64-shared.tar.bz2",
        "sha256": "b10e5c7e2c30ea03de9c442655d14860d9edc475c6251d58a8f5f06e913a1d56",
        "exe": "sherpa-onnx-offline-tts",
        "libs": ["libonnxruntime.dylib"],
    },
    "osx-x64": {
        "asset": f"sherpa-onnx-{SHERPA_VERSION}-osx-x64-shared.tar.bz2",
        "sha256": "54aad64acee9d2d596535a6080d6f22602a720af5460e1d50461b1e1b06bee40",
        "exe": "sherpa-onnx-offline-tts",
        "libs": ["libonnxruntime.dylib"],
    },
    "linux-x64": {
        "asset": f"sherpa-onnx-{SHERPA_VERSION}-linux-x64-shared.tar.bz2",
        "sha256": "c0bdb7907d3a74bba1d55d22bf4d9fa75586cf1530614ebe88a27b9118e015c4",
        "exe": "sherpa-onnx-offline-tts",
        "libs": ["libonnxruntime.so"],
    },
    "win-x64": {
        "asset": f"sherpa-onnx-{SHERPA_VERSION}-win-x64-shared-MD-Release.tar.bz2",
        "sha256": "3e971a04b2e0ba4dfa53d381a006367ce8c9f5f09b4ae00043e9845c2baded22",
        "exe": "sherpa-onnx-offline-tts.exe",
        "libs": ["onnxruntime.dll", "sherpa-onnx-c-api.dll", "sherpa-onnx-cxx-api.dll"],
    },
}

# 음성. 언어마다 한 줄.
VOICES = {
    "ko": {
        "archive": "vits-mimic3-ko_KO-kss_low.tar.bz2",
        # 업스트림이 해시를 공개하지 않는 자산이라 직접 받아 계산한 값이다.
        "sha256": "f015d1d15a52ed00d6fe22757c5ef4a74283c53daf829c838fa5c22616ed789c",
        "model": "ko_KO-kss_low.onnx",
        # espeak 가 이 언어에 쓰는 사전. 나머지 언어 사전은 버린다.
        "dicts": ["ko_dict"],
    },
}

# 담긴 것들의 라이선스. 업스트림 아카이브에는 라이선스 파일이 없어서 이 저장소에 둔다.
# 버전을 올리거나 음성을 더하면 NOTICE.md 와 전문도 같이 고친다.
LICENSES = Path(__file__).resolve().parent.parent / "licenses"

# 어떤 언어를 쓰든 있어야 하는 공용 표. 이게 빠지면 실행은 되고 소리가 안 나온다.
ESPEAK_COMMON = ["phontab", "phondata", "phonindex", "intonations"]


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(url: str, into: Path, sha256: str) -> Path:
    """받아 두고 해시를 맞춘다. 캐시에 있는 것도 맞춰 보고 쓴다."""
    into.parent.mkdir(parents=True, exist_ok=True)
    if into.exists():
        if digest(into) == sha256:
            print(f"  이미 받아 둠: {into.name}")
            return into
        # 받다 끊긴 파일이 남은 것이다. 지우지 않으면 같은 오류가 계속 난다.
        print(f"  받아 둔 것이 해시와 달라 다시 받는다: {into.name}")
        into.unlink()
    print(f"  받는 중: {url}")
    # 다 받고 해시까지 맞은 뒤에야 제 이름을 준다. 중간에 끊겨도 캐시가 더러워지지 않는다.
    part = into.with_name(into.name + ".part")
    try:
        urllib.request.urlretrieve(url, part)
        got = digest(part)
        if got != sha256:
            raise SystemExit(f"해시가 다르다: {url}\n  기대 {sha256}\n  실제 {got}")
        part.replace(into)
    finally:
        part.unlink(missing_ok=True)
    return into


def unpack(archive: Path, into: Path) -> Path:
    into.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as tar:
        tar.extractall(into, filter="data")
    # 압축 파일은 폴더 하나를 품고 있다.
    roots = [p for p in into.iterdir() if p.is_dir()]
    return roots[0] if len(roots) == 1 else into


def copy_espeak(source: Path, target: Path, dicts: list[str]) -> None:
    """이 음성이 쓰는 것만 옮긴다. 전 언어를 옮기면 18MB가 된다."""
    target.mkdir(parents=True, exist_ok=True)
    for name in ESPEAK_COMMON + dicts:
        found = source / name
        if not found.exists():
            raise SystemExit(f"espeak 데이터에 {name} 이 없다: {source}")
        shutil.copy2(found, target / name)
    # `lang/` 은 언어 이름을 푸는 표라 통째로 둔다. 작다.
    if (source / "lang").is_dir():
        shutil.copytree(source / "lang", target / "lang", dirs_exist_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--platform", required=True, choices=sorted(PLATFORMS))
    ap.add_argument("--voice", default="ko", choices=sorted(VOICES))
    ap.add_argument("--out", default="dist")
    ap.add_argument("--cache", default=".cache")
    args = ap.parse_args()

    # 풀어 놓는 곳은 캐시 밖에 둔다. 캐시(CI 에서는 actions/cache)에는 받은 원본만 남긴다.
    with tempfile.TemporaryDirectory(prefix="deskmate-voice-") as tmp:
        bake(args, Path(tmp))


def bake(args: argparse.Namespace, work: Path) -> None:
    plat = PLATFORMS[args.platform]
    voice = VOICES[args.voice]
    cache = Path(args.cache)
    out = Path(args.out)

    print(f"[{args.platform} / {args.voice}]")
    sherpa = unpack(
        fetch(
            f"{SHERPA_URL}/{SHERPA_VERSION}/{plat['asset']}",
            cache / plat["asset"],
            plat["sha256"],
        ),
        work / "sherpa",
    )
    model = unpack(
        fetch(f"{MODEL_URL}/{voice['archive']}", cache / voice["archive"], voice["sha256"]),
        work / "model",
    )

    stage = work / "bundle"
    (stage / "bin").mkdir(parents=True)
    (stage / "lib").mkdir(parents=True)

    exe = sherpa / "bin" / plat["exe"]
    if not exe.exists():
        raise SystemExit(f"실행 파일이 없다: {exe}")
    shutil.copy2(exe, stage / "bin" / plat["exe"])

    for lib in plat["libs"]:
        found = next(sherpa.rglob(lib), None)
        if found is None:
            raise SystemExit(f"라이브러리가 없다: {lib}")
        shutil.copy2(found, stage / "lib" / lib)

    copy_espeak(model / "espeak-ng-data", stage / "espeak-ng-data", voice["dicts"])
    for name in (voice["model"], voice["model"] + ".json", "tokens.txt"):
        shutil.copy2(model / name, stage / name)

    if not (LICENSES / "NOTICE.md").is_file():
        raise SystemExit(f"라이선스 고지가 없다: {LICENSES / 'NOTICE.md'}")
    # 숨김 파일(.DS_Store 같은 것)이 섞이면 같은 입력에서 다른 zip 이 나온다.
    shutil.copytree(LICENSES, stage / "licenses", ignore=shutil.ignore_patterns(".*"))

    # 앱이 무엇을 부르면 되는지 적어 둔다. 파일 이름을 앱에 박아 두지 않게 한다.
    (stage / "voice.json").write_text(
        json.dumps(
            {
                "version": 1,
                "platform": args.platform,
                "voice": args.voice,
                "engine": "sherpa-onnx",
                "engineVersion": SHERPA_VERSION,
                "exe": f"bin/{plat['exe']}",
                "libDir": "lib",
                "model": voice["model"],
                "tokens": "tokens.txt",
                "dataDir": "espeak-ng-data",
                "licenses": "licenses",
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    out.mkdir(parents=True, exist_ok=True)
    name = f"voice-{args.voice}-{args.platform}.zip"
    archive = out / name
    # zip 으로 묶는다. 받는 쪽(deskmate)이 이미 zip 을 풀 줄 알고, 그 코드에는
    # 경로 탈출과 압축 폭탄 검사가 붙어 있다. 형식을 맞추면 그것을 그대로 쓴다.
    #
    # 재현 가능하게: 시각을 고정하고 실행 권한만 남긴다. 같은 입력이면 같은 해시다.
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(p for p in stage.rglob("*") if p.is_file()):
            rel = str(path.relative_to(stage))
            info = zipfile.ZipInfo(rel, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            # 실행 파일은 권한을 잃으면 안 된다. 나머지는 평범한 파일로.
            executable = rel.startswith("bin/")
            info.external_attr = (0o755 if executable else 0o644) << 16
            zf.writestr(info, path.read_bytes())

    sha = digest(archive)
    size = archive.stat().st_size
    print(f"  -> {name}  {size / 1048576:.1f}MB  sha256:{sha[:16]}…")
    (out / f"{name}.sha256").write_text(f"{sha}  {name}\n", encoding="utf-8")
    return


if __name__ == "__main__":
    sys.exit(main())
