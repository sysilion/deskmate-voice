#!/usr/bin/env python3
"""구운 번들이 앱이 기대하는 모양인지 본다.

앱은 번들 안의 voice.json 이 가리키는 파일을 그대로 부른다. 하나라도 빠지면 받기는
되고 말은 못 한다. 릴리스에 올리기 전에, 그리고 PR 마다 한 번씩 확인한다.

  python tools/check-bundle.py --dir dist
"""

import argparse
import json
import sys
import zipfile
from pathlib import Path

# deskmate 가 받을 때 거르는 기준. 앱 쪽(voicepack.rs, characters.rs)과 맞춘다.
PLATFORMS = {"osx-arm64", "osx-x64", "linux-x64", "win-x64"}
MAX_BYTES = 512 * 1024 * 1024
MAX_ENTRIES = 2000


def check(path: Path) -> list[str]:
    """문제를 모아 돌려준다. 비어 있으면 괜찮은 것이다."""
    problems = []
    if path.stat().st_size > MAX_BYTES:
        problems.append(f"앱이 받는 상한({MAX_BYTES} 바이트)보다 크다")
    with zipfile.ZipFile(path) as zf:
        infos = {i.filename: i for i in zf.infolist()}
        if "voice.json" not in infos:
            return problems + ["voice.json 이 없다"]
        spec = json.loads(zf.read("voice.json"))
    if len(infos) > MAX_ENTRIES:
        problems.append(f"항목이 {len(infos)}개로 앱의 상한({MAX_ENTRIES})을 넘는다")
    if spec.get("platform") not in PLATFORMS:
        problems.append(f"앱이 모르는 플랫폼이다: {spec.get('platform')}")

    if path.name != f"voice-{spec.get('voice')}-{spec.get('platform')}.zip":
        problems.append(f"voice.json 의 음성·플랫폼이 파일 이름과 다르다: {spec.get('voice')}/{spec.get('platform')}")

    def has_file(rel: str) -> bool:
        return rel in infos

    def has_dir(rel: str) -> bool:
        return any(name.startswith(rel.rstrip("/") + "/") for name in infos)

    for key in ("exe", "model", "tokens"):
        if not has_file(spec.get(key, "")):
            problems.append(f"{key} 가 가리키는 파일이 없다: {spec.get(key)}")
    for key in ("libDir", "dataDir", "licenses"):
        if not has_dir(spec.get(key, "")):
            problems.append(f"{key} 가 가리키는 폴더가 비었다: {spec.get(key)}")

    exe = infos.get(spec.get("exe", ""))
    if exe is not None and (exe.external_attr >> 16) & 0o111 == 0:
        problems.append(f"실행 권한이 없다: {exe.filename}")
    if not has_file(f"{spec.get('licenses')}/NOTICE.md"):
        problems.append("라이선스 고지(NOTICE.md)가 없다")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", default="dist")
    args = ap.parse_args()

    bundles = sorted(Path(args.dir).glob("voice-*.zip"))
    if not bundles:
        print(f"{args.dir} 에 번들이 없다")
        return 1
    failed = False
    for path in bundles:
        problems = check(path)
        print(f"{path.name}: {'괜찮다' if not problems else '문제 있음'}")
        for problem in problems:
            print(f"  - {problem}")
        failed |= bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
