"""Check APK ZIP integrity, native ABI and 16 KiB ELF LOAD alignment."""
from pathlib import Path
import struct
import sys
import tarfile
import zipfile

apk = Path(sys.argv[1])
failed = []
checked = 0

def check_elf(entry, b):
    global checked
    if b[:6] != b"\x7fELF\x02\x01" or len(b) < 64:
        failed.append(f"{entry}: not a 64-bit little-endian ELF")
        return
    machine = struct.unpack_from("<H", b, 18)[0]
    phoff = struct.unpack_from("<Q", b, 32)[0]
    phentsize, phnum = struct.unpack_from("<HH", b, 54)
    if machine != 183 or phentsize < 56 or phoff + phentsize * phnum > len(b):
        failed.append(f"{entry}: unexpected/incomplete AArch64 ELF header")
        return
    load = []
    for i in range(phnum):
        offset = phoff+i*phentsize
        if struct.unpack_from("<I", b, offset)[0] == 1:
            fileoff,vaddr = struct.unpack_from("<QQ",b,offset+8)
            align = struct.unpack_from("<Q",b,offset+48)[0]
            load.append((fileoff,vaddr,align))
    status = bool(load) and all(a >= 16384 and f % a == v % a for f,v,a in load)
    checked += 1
    print(f"{entry}: LOAD alignment {','.join(hex(a) for _,_,a in load)} {'PASS' if status else 'FAIL'}")
    if not status:
        failed.append(f"{entry}: LOAD alignment below 16 KiB or incongruent")

with zipfile.ZipFile(apk) as z:
    damaged = z.testzip()
    if damaged:
        raise SystemExit(f"ZIP CRC failure: {damaged}")
    entries = [n for n in z.namelist() if n.startswith("lib/") and n.endswith(".so")]
    if not entries:
        raise SystemExit("No packaged native libraries")
    abis = {n.split("/")[1] for n in entries}
    if abis != {"arm64-v8a"}:
        raise SystemExit(f"Unexpected native ABIs: {sorted(abis)}")
    for entry in entries:
        if entry == "lib/arm64-v8a/libpybundle.so":
            # python-for-android intentionally stores its gzip TAR bundle in this
            # resource name; inspect its actual ELF payloads without extraction.
            with z.open(entry) as f, tarfile.open(fileobj=f,mode="r|gz") as t:
                for m in t:
                    if m.isfile() and m.name.endswith(".so"):
                        member = t.extractfile(m)
                        if member is None:
                            failed.append(f"{entry}/{m.name}: unreadable")
                        else:
                            check_elf(f"{entry}/{m.name}",member.read())
            print(f"{entry}: p4a gzip TAR resource verified")
        else:
            check_elf(entry,z.read(entry))
print(f"ELF libraries checked: {checked}; ABI: arm64-v8a; ZIP CRC: PASS")
if failed:
    print("\n".join(failed), file=sys.stderr)
    raise SystemExit(1)
