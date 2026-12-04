"""Fetch the Android ARM64 C++ runtime matched to the published Shiboken wheel."""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.request
import zipfile
from elf_runtime import elf_interface,MISSING_SYMBOL

URL='https://dl.google.com/android/repository/android-ndk-r30-windows.zip'
ARCHIVE_SHA256='b830098aaf18b67a42eb831c404e15e5f2990a474f054ac145b0bc957ac6d729'
RUNTIME_SHA256='7466ed097631a564ed6bff0b47768caa76bf03270d2047b5a65c03f497b824df'
MEMBER='android-ndk-r30/toolchains/llvm/prebuilt/windows-x86_64/sysroot/usr/lib/aarch64-linux-android/libc++_shared.so'

def main():
 p=argparse.ArgumentParser()
 for name in ['work','payload','report']:p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();a.work.mkdir(parents=True,exist_ok=True)
 archive=a.work/'ndk-r30-runtime-source.zip'
 urllib.request.urlretrieve(URL,archive)
 with archive.open('rb') as stream:
  if hashlib.file_digest(stream,'sha256').hexdigest()!=ARCHIVE_SHA256:raise ValueError('Runtime archive SHA mismatch')
 with zipfile.ZipFile(archive) as source:
  runtime=source.read(MEMBER)
  if hashlib.sha256(runtime).hexdigest()!=RUNTIME_SHA256:raise ValueError('Runtime member SHA mismatch')
  if MISSING_SYMBOL not in elf_interface(runtime)[0]:raise ValueError('Runtime ABI mismatch')
  notice=source.read('android-ndk-r30/NOTICE')
  properties=source.read('android-ndk-r30/source.properties')
  if b'30.0.16248370' not in properties:raise ValueError('Unexpected NDK runtime revision')
 target=a.work/'libc++_shared.so';target.write_bytes(runtime)
 provenance={'source':URL,'archive_sha256':ARCHIVE_SHA256,'member':MEMBER,'runtime_sha256':RUNTIME_SHA256,'ndk_revision':'30.0.16248370','purpose':'Android target shared runtime only; no host executables used'}
 outputs={'licenses/ndk-runtime-NOTICE.txt':notice,'licenses/ndk-runtime-source.txt':properties,'licenses/ndk-runtime-provenance.json':(json.dumps(provenance,indent=2)+'\n').encode()}
 generated={}
 for name,data in outputs.items():
  destination=a.payload/name
  if destination.exists():raise ValueError('Refusing to overwrite staged source')
  destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes(data);generated[name]=hashlib.sha256(data).hexdigest()
 a.report.write_text(json.dumps({**provenance,'generated_payload':generated},indent=2)+'\n')
 print('Matched Shiboken C++ runtime:',RUNTIME_SHA256)

if __name__=='__main__':main()
