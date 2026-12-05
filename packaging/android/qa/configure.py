"""Select only the reviewed stable QA identity, after the Slim policy."""
import argparse
import configparser
from pathlib import Path

PACKAGE = "io.github.batlh.gitdoneqa"


def configure(path, version_code):
    if not 1 <= version_code <= 2100000000:
        raise ValueError("Invalid QA version code")
    cfg = configparser.RawConfigParser()
    cfg.read(path)
    app = cfg["app"]
    if (app.get("package.domain") != "io.github.batlh"
            or app.get("package.name") != "gitdoneslimqa"
            or app.get("p4a.bootstrap") != "qt"):
        raise ValueError("Stable QA requires the reviewed Slim input")
    app["package.name"] = "gitdoneqa"
    app["title"] = "GitDone QA"
    app["android.numeric_version"] = str(version_code)
    with Path(path).open("w", encoding="utf-8") as stream:
        cfg.write(stream)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--spec", type=Path, required=True)
    p.add_argument("--version-code", type=int, required=True)
    a = p.parse_args()
    configure(a.spec, a.version_code)
