"""Prints the artifact index of a Ham2K engine release.

The index lists each archive in a directory with its platform, backends and
SHA-256, in the shape the Dart binding's build hook reads from its pin
(bindings/dart/hook/build.dart): it picks the one archive whose platform is
the build's target and checks the download against its digest. Upstream's
release writes its index with tools/release/native_package_release.py, which
also signs, stamps and inventories every preset upstream ships; this release
builds only some of them and publishes the archives as CMake packed them.

Usage: python3 tools/halo/release_index.py <directory> <tag>
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import tarfile

PREFIX = "maplibre-native-c-"
SUFFIX = ".tar.gz"


def descriptor(archive: pathlib.Path) -> dict:
    root = archive.name.removesuffix(SUFFIX)
    with tarfile.open(archive, "r:gz") as source:
        member = source.extractfile(f"{root}/share/maplibre-native-c/artifact.json")
        if member is None:
            raise SystemExit(f"{archive.name} holds no artifact descriptor")
        return json.load(member)


def sha256(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def index(directory: pathlib.Path, tag: str) -> dict:
    archives = sorted(directory.glob(f"{PREFIX}*{SUFFIX}"))
    if not archives:
        raise SystemExit(f"{directory} holds no {PREFIX}*{SUFFIX} archives")
    release = None
    platforms: dict[str, dict] = {}
    artifacts = []
    for archive in archives:
        found = descriptor(archive)
        build = {"schemaVersion": found["schemaVersion"], "version": found["version"], "commit": found["commit"]}
        if release is None:
            release = build
        elif build != release:
            raise SystemExit(f"{archive.name} is from another build than the rest")
        platform = found["platform"]
        # The hook takes the one archive of its target's platform; a second
        # would leave it to choose.
        if platform["id"] in platforms:
            raise SystemExit(f"two archives are for {platform['id']}")
        platforms[platform["id"]] = platform
        artifacts.append(
            {
                "platform": platform["id"],
                "backends": found["backends"],
                "archive": archive.name,
                "sha256": sha256(archive),
            }
        )
    return {"tag": tag, **release, "platforms": [platforms[key] for key in sorted(platforms)], "artifacts": artifacts}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(json.dumps(index(pathlib.Path(sys.argv[1]), sys.argv[2]), indent=2))
