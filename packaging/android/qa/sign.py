"""Sign only the separate reviewed QA app; private data is never logged."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

PIN = Path(__file__).with_name("certificate.json")
SECRET_NAMES = ("GITDONE_QA_KEYSTORE_B64", "GITDONE_QA_STORE_PASSWORD",
                "GITDONE_QA_KEY_ALIAS", "GITDONE_QA_KEY_PASSWORD")


def secret_material(environment):
    if any(not environment.get(key) for key in SECRET_NAMES):
        raise ValueError("Required QA signing secrets are missing")
    if environment["GITDONE_QA_KEY_ALIAS"] != "gitdone-qa":
        raise ValueError("Unexpected QA alias")
    try:
        data = base64.b64decode(environment["GITDONE_QA_KEYSTORE_B64"], validate=True)
    except ValueError:
        raise ValueError("Invalid QA keystore encoding") from None
    if not 1000 <= len(data) <= 32768:
        raise ValueError("Unexpected QA keystore size")
    return data


def tool(command, arguments, env=None):
    if env is None:
        env = {key: value for key, value in os.environ.items() if key not in SECRET_NAMES}
    result = subprocess.run([*command, *map(str, arguments)], env=env,
                            capture_output=True, timeout=90)
    if result.returncode:
        raise RuntimeError("QA signing tool failed; private output omitted")
    return result.stdout.decode("utf-8", errors="strict")


def badging_identity(text):
    match = re.search(r"^package: name='([^']+)' versionCode='([0-9]+)'", text, re.M)
    if match is None:
        raise ValueError("Missing APK identity")
    return match.group(1), int(match.group(2))


def payload_hashes(path):
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("APK CRC mismatch")
        if len(set(archive.namelist())) != len(archive.namelist()):
            raise ValueError("Duplicate APK entries")
        return {name: hashlib.sha256(archive.read(name)).hexdigest()
                for name in archive.namelist()
                if not re.fullmatch(r"META-INF/(?:MANIFEST[.]MF|[^/]+[.](?:SF|RSA|DSA|EC))", name, re.I)}


def sign(input_apk, output, apksigner, aapt, zipalign, version_code):
    pin = json.loads(PIN.read_text(encoding="utf-8"))
    before = tool(aapt, ["dump", "badging", input_apk])
    if badging_identity(before) != (pin["new_package_id"], version_code):
        raise ValueError("Only the separate stable QA identity/version may be signed")
    if "application-debuggable" not in before:
        raise ValueError("Only a debuggable QA candidate may be signed")
    material = secret_material(os.environ)
    env = {key: value for key, value in os.environ.items()
           if key not in ("GITDONE_QA_KEYSTORE_B64", "GITDONE_QA_KEY_ALIAS")}
    output.mkdir(parents=True, exist_ok=True)
    final = output / "GitDone-QA-arm64-v8a.apk"
    if final.exists():
        raise ValueError("Refusing to overwrite an existing signed QA candidate")
    try:
        with tempfile.TemporaryDirectory(prefix="gitdone-qa-key-") as folder:
            os.chmod(folder, 0o700)
            store = Path(folder) / "qa.p12"
            with store.open("xb") as stream:
                os.chmod(store, 0o600)
                stream.write(material)
            tool(apksigner, ["sign", "--ks", store, "--ks-key-alias", "gitdone-qa",
                            "--ks-pass", "env:GITDONE_QA_STORE_PASSWORD",
                            "--key-pass", "env:GITDONE_QA_KEY_PASSWORD",
                            "--v1-signing-enabled", "false", "--v2-signing-enabled", "true",
                            "--v3-signing-enabled", "false", "--v4-signing-enabled", "false",
                            "--out", final, input_apk], env=env)
        verify = tool(apksigner, ["verify", "--verbose", "--print-certs", final])
        certificates = re.findall(r"certificate SHA-256 digest:\s*([0-9a-f]{64})", verify)
        if not certificates or set(certificates) != {pin["certificate_sha256"]} or "Number of signers: 1" not in verify:
            raise ValueError("QA certificate pin mismatch")
        if "Verified using v2 scheme (APK Signature Scheme v2): true" not in verify:
            raise ValueError("QA V2 signature missing")
        if badging_identity(tool(aapt, ["dump", "badging", final])) != (pin["new_package_id"], version_code):
            raise ValueError("Signed QA identity mismatch")
        tool(zipalign, ["-c", "-P", "16", "4", final])
        if payload_hashes(input_apk) != payload_hashes(final):
            raise ValueError("Signing changed the APK payload")
        digest = hashlib.sha256(final.read_bytes()).hexdigest()
        report = {"result": "PASS", "package_id": pin["new_package_id"],
                  "version_code": version_code, "certificate_sha256": pin["certificate_sha256"],
                  "apk_sha256": digest, "bytes": final.stat().st_size,
                  "payload_preserved": "PASS", "zipalign": "PASS",
                  "device_runtime": "UNVERIFIED", "production_key": False}
        (output / "qa-signing-review.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        (output / "SHA256SUMS.txt").write_text(digest + "  " + final.name + "\n", encoding="ascii")
        return report
    except Exception:
        if final.exists():
            final.unlink()
        raise


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--apksigner", type=Path, required=True)
    p.add_argument("--aapt", type=Path, required=True)
    p.add_argument("--zipalign", type=Path, required=True)
    p.add_argument("--java", type=Path)
    p.add_argument("--version-code", type=int, required=True)
    a = p.parse_args()
    signer = [str(a.java), "-jar", str(a.apksigner)] if a.java else [str(a.apksigner)]
    try:
        result = sign(a.input, a.output, signer, [str(a.aapt)], [str(a.zipalign)], a.version_code)
    except Exception:
        raise SystemExit("QA signing failed; no artifact approved; private output omitted") from None
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
