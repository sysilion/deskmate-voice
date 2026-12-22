#!/usr/bin/env python3
"""구운 번들들을 한 장의 목록으로 적는다.

앱은 이 파일 하나만 읽고 자기 플랫폼 것을 골라 받는다. 파일 이름과 주소를 앱에
박아 두면 번들 구성을 바꿀 때마다 앱을 새로 내야 한다.
"""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

REPO = "sysilion/deskmate-voice"


def describe(path: Path) -> tuple[str, str]:
    """번들 안의 voice.json 에서 음성과 플랫폼을 읽는다.

    파일 이름(voice-<음성>-<플랫폼>.zip)을 하이픈으로 자르면 `en-us` 같은 음성에서
    경계를 알 수 없다. 번들이 스스로 적어 둔 값을 믿고, 이름은 맞는지만 본다.
    """
    with zipfile.ZipFile(path) as zf:
        spec = json.loads(zf.read("voice.json"))
    voice, platform = spec["voice"], spec["platform"]
    if path.name != f"voice-{voice}-{platform}.zip":
        raise SystemExit(f"{path.name} 의 voice.json 은 {voice}/{platform} 이라고 한다")
    return voice, platform


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", default="dist")
    ap.add_argument("--tag", required=True)
    args = ap.parse_args()

    out = Path(args.dir)
    base = f"https://github.com/{REPO}/releases/download/{args.tag}"

    bundles = []
    for path in sorted(out.glob("voice-*.zip")):
        voice, platform = describe(path)
        bundles.append(
            {
                "voice": voice,
                "platform": platform,
                "file": path.name,
                "url": f"{base}/{path.name}",
                "size": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )

    manifest = {"version": 1, "tag": args.tag, "bundles": bundles}
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{len(bundles)}개 번들을 적었다")


if __name__ == "__main__":
    main()
