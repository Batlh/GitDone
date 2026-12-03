"""Candidate build helper for pinned GitDone Android core dependencies.
Run from p4a recipe after target CPython has built; never resolve target deps with host pip.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile


ROOT = Path(__file__).resolve().parent
RPDS_SOURCE = "https://files.pythonhosted.org/packages/42/68/3bd46b8a5e01d3c2ebdf9c5e9497912e3fe0cde02bac21a7130ca866e403/rpds_py-2026.9.1.tar.gz"
RPDS_SHA = "4793ef7f78268b124b73fa933440f01d258bbae01de9fa53e9080c9ab0425a12"


def bundle_member(name):
    # The pinned p4a reduce_object_file_names renames this tagged target extension.
    if name == "rpds/rpds.cpython-314-aarch64-linux-android.so":
        name = "rpds/rpds.so"
    return "_python_bundle/site-packages/" + name


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download_verified(url, path, sha):
    if not path.exists():
        with urllib.request.urlopen(url, timeout=120) as response:
            content = response.read()
        assert hashlib.sha256(content).hexdigest() == sha, path
        path.write_bytes(content)
    assert digest(path) == sha, path


def checked_extract(wheel, dest):
    with zipfile.ZipFile(wheel) as archive:
        assert archive.testzip() is None
        for member in archive.infolist():
            name = PurePosixPath(member.filename)
            assert not name.is_absolute() and ".." not in name.parts
            path = dest.joinpath(*name.parts)
            assert path.resolve().is_relative_to(dest.resolve())
            if member.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                data = archive.read(member)
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.exists():
                    assert path.read_bytes() == data, path
                else:
                    path.write_bytes(data)


def verify_android_extension(wheel, readelf, work):
    assert wheel.name == "rpds_py-2026.9.1-cp314-cp314-android_28_arm64_v8a.whl", wheel
    with zipfile.ZipFile(wheel) as archive:
        extension = [n for n in archive.namelist() if n.endswith(".so")]
        assert extension == ["rpds/rpds.cpython-314-aarch64-linux-android.so"], extension
        so = work / "rpds-cross-check.so"
        so.write_bytes(archive.read(extension[0]))
    hdr = subprocess.check_output([readelf, "-h", str(so)], text=True)
    program = subprocess.check_output([readelf, "-lW", str(so)], text=True)
    dynamic = subprocess.check_output([readelf, "-d", str(so)], text=True)
    symbols = subprocess.check_output([readelf, "-Ws", str(so)], text=True)
    assert "AArch64" in hdr and "ELF64" in hdr
    loads = [line.split() for line in program.splitlines() if line.strip().startswith("LOAD ")]
    assert loads and all(int(line[-1], 16) >= 16384 and int(line[1], 16) % int(line[-1], 16) == int(line[2], 16) % int(line[-1], 16) for line in loads)
    needed = set(re.findall(r"Shared library: \[([^]]+)\]", dynamic))
    assert "libpython3.14.so" in needed and needed <= {"libpython3.14.so", "libdl.so", "libc.so", "libm.so", "liblog.so"}, needed
    assert "PyInit_rpds" in symbols
    return {"elf_sha256":digest(so), "load_segments":len(loads), "needed":sorted(needed)}


def collect_crate_licenses(src, dest, env):
    metadata = json.loads(subprocess.check_output(["cargo", "metadata", "--locked", "--filter-platform", "aarch64-linux-android", "--format-version", "1"], cwd=src, env=env))
    target = dest / "gitdone_dependency_licenses/rust"
    target.mkdir(parents=True, exist_ok=True)
    records = []
    for pkg in metadata["packages"]:
        base = Path(pkg["manifest_path"]).parent
        name = f"{pkg['name']}-{pkg['version']}"
        folder = target / name
        folder.mkdir(exist_ok=True)
        files = []
        for path in sorted(base.iterdir()):
            if not path.is_file() or not path.name.upper().startswith(("LICENSE", "COPYING", "COPYRIGHT", "NOTICE")):
                continue
            shutil.copyfile(path, folder / path.name)
            files.append({"name":path.name, "sha256":digest(path)})
        records.append({"name":name, "license":pkg.get("license"), "source":pkg.get("source"), "files":files})
    (target / "manifest.json").write_text(json.dumps(records, indent=2)+"\n")
    assert all(item["files"] for item in records), "a resolved crate has no license file"
    # Exact installed Rust toolchain license texts; conservative set, no claim every
    # text applies to the linked standard library. Production license review remains.
    sysroot = Path(subprocess.check_output(["rustc", "--print", "sysroot"], text=True, env=env).strip())
    toolchain_source = sysroot / "share/doc/rust/licenses"
    toolchain_target = target / "rust-toolchain-1.100.1"
    toolchain_target.mkdir(exist_ok=True)
    toolchain_files = []
    for path in sorted(toolchain_source.glob("*.txt")):
        shutil.copyfile(path, toolchain_target / path.name)
        toolchain_files.append({"name":path.name, "sha256":digest(path)})
    assert toolchain_files, "Rust toolchain license texts missing"
    (toolchain_target / "manifest.json").write_text(json.dumps(toolchain_files, indent=2)+"\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--target-python-root", type=Path, required=True)
    parser.add_argument("--host-python", type=Path, required=True)
    parser.add_argument("--ndk", type=Path, required=True)
    parser.add_argument("--maturin", type=Path, required=True)
    args = parser.parse_args()
    work = args.work.resolve()
    dest = args.destination.resolve()
    work.mkdir(parents=True, exist_ok=True)
    dest.mkdir(parents=True, exist_ok=True)
    wheels = work / "wheelhouse"
    wheels.mkdir(exist_ok=True)
    assert subprocess.check_output([str(args.host_python), "--version"], text=True).strip() == "Python 3.14.10"
    assert subprocess.check_output(["rustc", "--version"], text=True).startswith("rustc 1.100.1 ")
    assert subprocess.check_output([str(args.maturin), "--version"], text=True).strip() == "maturin 1.16.0"
    ndk_bin = args.ndk.resolve() / "toolchains/llvm/prebuilt/linux-x86_64/bin"
    target_lib = args.target_python_root.resolve() / "lib"
    assert (target_lib / "libpython3.14.so").is_file()
    assert (target_lib / "python3.14/build-details.json").is_file()
    pins = json.loads((ROOT / "wheel-pins.json").read_text())
    dependency_members = {}
    wheel_records = []
    for record in pins:
        if record["package"] == "rpds-py":
            continue
        path = wheels / record["filename"]
        assert path.name.endswith("-py3-none-any.whl")
        download_verified(record["source"], path, record["sha256"])
        with zipfile.ZipFile(path) as z:
            assert not any(n.endswith(".so") for n in z.namelist())
        checked_extract(path, dest)
        with zipfile.ZipFile(path) as archive:
            dependency_members.update({bundle_member(name):hashlib.sha256(archive.read(name)).hexdigest() for name in archive.namelist() if not name.endswith("/")})
        wheel_records.append({"file":path.name,"sha256":digest(path)})
    tar = work / "rpds_py-2026.9.1.tar.gz"
    download_verified(RPDS_SOURCE, tar, RPDS_SHA)
    source = work / "rpds_py-2026.9.1"
    if not source.exists():
        with tarfile.open(tar, "r:gz") as archive:
            archive.extractall(work, filter="data")
    env = os.environ.copy()
    env.update({
        "ANDROID_NDK_HOME":str(args.ndk.resolve()),
        "ANDROID_NDK_ROOT":str(args.ndk.resolve()),
        "ANDROID_API_LEVEL":"28",
        "CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER":str(ndk_bin/"aarch64-linux-android28-clang"),
        "CC_aarch64_linux_android":str(ndk_bin/"aarch64-linux-android28-clang"),
        "CXX_aarch64_linux_android":str(ndk_bin/"aarch64-linux-android28-clang++"),
        "AR_aarch64_linux_android":str(ndk_bin/"llvm-ar"),
        "PYO3_CROSS":"1",
        "PYO3_CROSS_PYTHON_VERSION":"3.14",
        "PYO3_CROSS_LIB_DIR":str(target_lib),
        "RUSTFLAGS":"-C link-arg=-Wl,-z,max-page-size=16384",
    })
    subprocess.run([str(args.maturin), "build", "--release", "--locked", "--target", "aarch64-linux-android",
                    "--interpreter", str(args.host_python.resolve()), "--out", str(wheels)],
                   cwd=source, env=env, check=True)
    [native] = list(wheels.glob("rpds_py-*.whl"))
    proof = verify_android_extension(native, str(ndk_bin/"llvm-readelf"), work)
    checked_extract(native, dest)
    with zipfile.ZipFile(native) as archive:
        dependency_members.update({bundle_member(name):hashlib.sha256(archive.read(name)).hexdigest() for name in archive.namelist() if not name.endswith("/")})
    wheel_records.append({"file":native.name,"sha256":digest(native)})
    collect_crate_licenses(source, dest, env)
    proof.update({"wheel":native.name, "wheel_sha256":digest(native), "rpds_source_sha256":RPDS_SHA})
    license_members = {"_python_bundle/site-packages/"+path.relative_to(dest).as_posix():digest(path) for path in (dest/"gitdone_dependency_licenses").rglob("*") if path.is_file()}
    report = {"native_member_renames":{"rpds/rpds.cpython-314-aarch64-linux-android.so":"rpds/rpds.so"},"dep_members":dependency_members,"license_members":license_members,"wheels":wheel_records,"rpds":proof}
    Path(os.environ["GITDONE_COREDEPS_REPORT"]).write_text(json.dumps(report,indent=2)+"\n")
    (work/"rpds-build-proof.json").write_text(json.dumps(proof, indent=2)+"\n")
    print("GitDone core dependency build and staging PASS", proof)


if __name__ == "__main__":
    main()
