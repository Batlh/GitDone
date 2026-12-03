"""Stage reviewed tracked files and flattened worker paths for the real app."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile

p=argparse.ArgumentParser()
p.add_argument('--repo',type=Path,required=True)
p.add_argument('--dest',type=Path,required=True)
p.add_argument('--manifest',type=Path,required=True)
a=p.parse_args()
repo=a.repo.resolve();dest=a.dest.resolve()
head=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
if dest.exists() and any(dest.iterdir()):raise SystemExit('Nonempty staging directory')
dest.mkdir(parents=True,exist_ok=True)
paths=['main.py','studio.py','course.py','learning_studio','courses','design','assets','LICENSE','NOTICE','THIRD_PARTY_NOTICES.md','packaging/qt','android-worker/android_worker','android-worker/service_entry.py']
subprocess.run(['git','-C',str(repo),'diff','--exit-code','HEAD','--',*paths,'android-native'],check=True,capture_output=True)
archive=subprocess.check_output(['git','-c','core.autocrlf=false','-C',str(repo),'archive','--format=tar',head,'--',*paths,'android-native'])
records=[]
native_records=[]
native_root=dest.parent/"native"
native_root.mkdir(exist_ok=True)
with tarfile.open(fileobj=io.BytesIO(archive)) as source:
 for entry in source:
  if entry.isdir():continue
  if not entry.isfile():raise ValueError('Only regular tracked payload files are supported')
  is_native=entry.name.startswith('android-native/')
  destination=native_root if is_native else dest
  name=entry.name.removeprefix('android-native/') if is_native else entry.name.removeprefix('android-worker/')
  target=(destination/name).resolve()
  if not target.is_relative_to(destination) or target.suffix in {'.db','.sqlite','.pyc'}:raise ValueError('Unsafe payload entry')
  data=source.extractfile(entry).read()
  target.parent.mkdir(parents=True,exist_ok=True)
  if target.exists():raise ValueError('Duplicate payload path')
  target.write_bytes(data)
  (native_records if is_native else records).append({'source':entry.name,'staged':name,'sha256':hashlib.sha256(data).hexdigest()})
for name in ['main.py','service_entry.py','android_worker/service.py','courses/python/manifest.json','design/course-schema-v2.json']:
 assert (dest/name).is_file(),name
a.manifest.write_text(json.dumps({'commit':head,'files':records,'native_files':native_records},indent=2)+'\n')
print('Staged',len(records),'tracked files from',head)
