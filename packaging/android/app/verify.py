"""Check actual integrated APK against this run's staged source and dependency manifests."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
import zipfile
from elf_runtime import elf_interface,check_cpp_interfaces
from cxx_runtime import RUNTIME_SHA256

p=argparse.ArgumentParser()
for key in ('apk','out','app','bridge','dexdump','readelf'):p.add_argument('--'+key,type=Path,required=True)
p.add_argument('--slim-plan',type=Path)
a=p.parse_args();out=a.out
sha=lambda data:hashlib.sha256(data).hexdigest()
payload=json.loads((out/'apk-payload-manifest.json').read_text())
inputs=json.loads((out/'apk-coredeps-manifest.json').read_text())
cxx=json.loads((out/'apk-cxx-runtime.json').read_text())
expected={x['staged']:x['sha256'] for x in payload['files']}
# Buildozer 1.6.0 injects its own startup helper into .buildozer/android/app.
# Match the official sdist bytes; never accept an arbitrary extra executable file.
assert 'sitecustomize.py' not in expected
expected['sitecustomize.py']='1b807ba58df0b2ad79557e4ef08da39575d1e9db92fed0970060ea3c51b8ae3a'
assert not (set(expected)&set(cxx['generated_payload']))
expected.update(cxx['generated_payload'])
manifest=(out/'apk-manifest.xmltree.txt').read_text()
assert 'io.github.batlh.gitdone.GitDoneApplication' in manifest
assert re.search(r'android:extractNativeLibs.*0xffffffff$',manifest,re.M)
services=re.findall(r'(?ms)^\s+E: service\b.*?(?=^\s+E:|\Z)',manifest)
assert len(services)==1
assert 'io.github.batlh.gitdone.LearnerService' in services[0] and ':gitdone_worker' in services[0]
assert re.search(r'android:exported.*0x0$',services[0],re.M)
assert re.search(r'android:stopWithTask.*0xffffffff$',services[0],re.M)
with zipfile.ZipFile(a.apk) as archive:
 from apk_size import measure
 (out/'apk-size-review.json').write_text(json.dumps(measure(archive,a.apk),indent=2)+'\n')
 if a.slim_plan:
  from slim_qt import verify_subset
  subset=json.loads(a.slim_plan.read_text())
  assert subset['candidate']=='widgets-module-subset-v1' and not subset['deduplication']
  assert verify_subset(archive,subset)==len(subset['retained_members'])
 cpp_name='lib/arm64-v8a/libc++_shared.so'
 assert sha(archive.read(cpp_name))==RUNTIME_SHA256==cxx['runtime_sha256']
 interfaces={}
 for name in archive.namelist():
  if name.startswith('lib/arm64-v8a/') and name.endswith('.so') and name!='lib/arm64-v8a/libpybundle.so':
   interfaces[name]=elf_interface(archive.read(name))
 check_cpp_interfaces(interfaces,cpp_name)
 with archive.open('assets/private.tar') as raw,tarfile.open(fileobj=raw,mode='r|*') as tar:
  actual={m.name:sha(tar.extractfile(m).read()) for m in tar if m.isfile()}
 assert set(actual)==set(expected)|{'p4a_env_vars.txt'},(set(actual)-set(expected),set(expected)-set(actual))
 assert all(actual[name]==digest for name,digest in expected.items())
 assert {'main.py','service_entry.py','android_worker/service.py','learning_studio/android_controller.py'}<=set(actual)
 with archive.open('lib/arm64-v8a/libpybundle.so') as raw,tarfile.open(fileobj=raw,mode='r|*') as tar:
  deps={};licenses={};modules=set()
  for item in tar:
   if not item.isfile():continue
   if item.name in inputs['dep_members']:deps[item.name]=sha(tar.extractfile(item).read())
   elif item.name in inputs['license_members']:licenses[item.name]=sha(tar.extractfile(item).read())
   if '/modules/' in item.name:modules.add(item.name)
 assert deps==inputs['dep_members']
 assert licenses==inputs['license_members'] and licenses
 for native in ('_sqlite3','_ctypes'):
  assert any(f'/modules/{native}.cpython-314-aarch64-linux-android.so' in name for name in modules)
 bridge=out/'bridge-review.so';bridge.write_bytes(archive.read('lib/arm64-v8a/libgitdonebridge.so'))
 assert sha(bridge.read_bytes())==sha(a.bridge.read_bytes())
 main=out/'qt-main-review.so';main.write_bytes(archive.read('lib/arm64-v8a/libmain_arm64-v8a.so'))
 assert 'lib/arm64-v8a/libmain.so' not in archive.namelist()
 for binary,symbols in ((bridge,['JNI_OnLoad','Java_io_github_batlh_gitdone_WorkerBridge_nativeInitialize','gitdone_worker_api_version','gitdone_worker_start','gitdone_worker_state','gitdone_worker_stop','gitdone_worker_release']),
                        (main,['Java_org_kivy_android_PythonService_nativeStart'])):
  text=subprocess.check_output([str(a.readelf),'-Ws',str(binary)],text=True)
  for symbol in symbols:assert re.search(r'\b'+symbol+r'\b',text),symbol
 classes={}
 with tempfile.TemporaryDirectory() as temp:
  for name in archive.namelist():
   if not re.fullmatch(r'classes\d*\.dex',name):continue
   path=Path(temp)/name;path.write_bytes(archive.read(name))
   text=subprocess.check_output([str(a.dexdump),'-d',str(path)],text=True,errors='replace')
   for section in re.split(r'(?=^Class #\d+)',text,flags=re.M):
    match=re.search(r"Class descriptor\s*:\s*'([^']+)'",section)
    if match and (match[1].startswith('Lio/github/batlh/gitdone/') or match[1]=='Lorg/kivy/android/PythonUtil;'):
     classes[match[1]]=section
 for name in ('GitDoneApplication','WorkerBridge','LearnerService'):
  assert f'Lio/github/batlh/gitdone/{name};' in classes,name
 assert 'main_arm64-v8a' in classes['Lorg/kivy/android/PythonUtil;']
 assert 'gitdonebridge' in classes['Lio/github/batlh/gitdone/GitDoneApplication;']
 assert 'nativeInitialize' in classes['Lio/github/batlh/gitdone/WorkerBridge;']
 (out/'apk-dex-contract.txt').write_text('\n'.join(sorted(classes)))
report={'source_commit':payload['commit'],'tracked_payload_files':len(payload['files']),'payload_members':len(actual),'dependency_members':len(deps),'rust_license_members':len(licenses),'bridge_sha256':sha(bridge.read_bytes()),'cxx_runtime_sha256':cxx['runtime_sha256'],'cxx_symbol_gate':'PASS','static_gates':'PASS','device_runtime':'UNVERIFIED'}
(out/'apk-integrated-review.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
