"""Fetch the specific package members used by the OCR build, with pinned integrity."""

import argparse
import base64
import hashlib
import io
from pathlib import Path
import tarfile
from urllib.request import urlopen


PACKAGES = (
    (
        "tesseract.js", "6.0.1",
        "/sPvMvrCtgxnNRCjbTYbr7BRu0yfWDsMZQ2a/T5aN/L1t8wUQN6tTWv6p6FwzpoEBA0jrN2UD2SX4QQFRdoDbA==",
        ("dist/tesseract.min.js", "dist/worker.min.js", "LICENSE.md"),
    ),
    (
        "tesseract.js-core", "6.0.0",
        "1Qncm/9oKM7xgrQXZXNB+NRh19qiXGhxlrR8EwFbK5SaUbPZnS5OMtP/ghtqfd23hsr1ZvZbZjeuAGcMxd/ooA==",
        ("tesseract-core-simd-lstm.wasm.js", "tesseract-core-lstm.wasm.js", "LICENSE"),
    ),
    (
        "@tesseract.js-data/eng", "1.0.0",
        "mbTumm6KQPUHyzTPQaF3ObXYnx0SqqfV2nabqFVQBwD6Kl7PhGSLSzOlfFTWy0P3BjghaSKA2W9GB19Jk+ZcTg==",
        ("4.0.0_best_int/eng.traineddata.gz", "README.md"),
    ),
)


def fetch_package(output, name, version, digest, files):
    basename = name.rsplit("/", 1)[-1]
    url = f"https://registry.npmjs.org/{name}/-/{basename}-{version}.tgz"
    with urlopen(url, timeout=30) as response:
        content = response.read(32 * 1024 * 1024 + 1)
    if hashlib.sha512(content).digest() != base64.b64decode(digest):
        raise ValueError(f"Integrity mismatch for {name}@{version}")
    with tarfile.open(fileobj=io.BytesIO(content), mode="r:gz") as archive:
        for file in ("package.json", *files):
            member = archive.getmember(f"package/{file}")
            if not member.isfile():
                raise ValueError(f"Expected a regular package file: {name}/{file}")
            target = output / name / file
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.extractfile(member).read())
    print(f"Verified {name}@{version}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=False)
    for package in PACKAGES:
        fetch_package(output, *package)


if __name__ == "__main__":
    main()
