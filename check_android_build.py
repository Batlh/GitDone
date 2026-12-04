"""Host checks of staging/configuration and wheel rejection, not an Android build."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parent
TOOLS=ROOT/'packaging/android/app'
spec=importlib.util.spec_from_file_location('coredeps_build',TOOLS/'recipes/gitdone_coredeps/build_coredeps.py')
helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)

class PackagingTests(unittest.TestCase):
 def test_stage_exact_root_entry_worker_and_native_source(self):
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp);dest=root/'app';manifest=root/'payload.json'
   subprocess.run([sys.executable,str(TOOLS/'stage.py'),'--repo',str(ROOT),'--dest',str(dest),'--manifest',str(manifest)],check=True,capture_output=True)
   data=json.loads(manifest.read_text())
   self.assertEqual((dest/'main.py').read_bytes(),subprocess.check_output(['git','-C',str(ROOT),'show','HEAD:main.py']))
   self.assertTrue((dest/'android_worker/service.py').is_file())
   self.assertTrue((root/'native/bridge.c').is_file())
   self.assertEqual(len(data['native_files']),4)
   self.assertFalse(any(x['staged'].startswith('android-worker/') for x in data['files']))
   self.assertFalse((dest/'android-native').exists())
 def test_generated_config_preserves_qt_recipes_and_disables_extra_service(self):
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp);recipes=root/'deployment/recipes';recipes.mkdir(parents=True)
   (root/'buildozer.spec').write_text('[app]\np4a.bootstrap = qt\np4a.commit = 58d21141f17c889bf8585f5665921d72028f8831\np4a.local_recipes = '+str(recipes)+'\nrequirements = python3,shiboken6,PySide6\n')
   subprocess.run([sys.executable,str(TOOLS/'configure.py'),'--repo',str(ROOT),'--bridge',str(root/'libgitdonebridge.so'),'--java',str(root/'native/java'),'--cxx-runtime',str(root/'libc++_shared.so')],cwd=root,check=True,capture_output=True)
   import configparser
   cfg=configparser.RawConfigParser();cfg.read(root/'buildozer.spec');app=cfg['app']
   self.assertEqual(app['package.domain']+'.'+app['package.name'],'io.github.batlh.gitdoneintegrationqa')
   self.assertIn('json',app['source.include_exts'].split(','))
   self.assertIn('gitdone_coredeps',app['requirements'].split(','))
   self.assertEqual(len(app['android.add_libs_arm64_v8a'].split(',')),2)
   self.assertNotIn('services',app)
   self.assertTrue((recipes/'gitdone_coredeps/wheel-pins.json').is_file())
 def test_wheel_cannot_escape_destination(self):
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp);wheel=root/'bad.whl';dest=root/'dest';dest.mkdir()
   with zipfile.ZipFile(wheel,'w') as archive:archive.writestr('../outside','bad')
   with self.assertRaises(AssertionError):helper.checked_extract(wheel,dest)
   self.assertFalse((root/'outside').exists())
 def test_only_documented_target_extension_name_is_mapped(self):
  self.assertEqual(helper.bundle_member('rpds/rpds.cpython-314-aarch64-linux-android.so'),'_python_bundle/site-packages/rpds/rpds.so')
  self.assertEqual(helper.bundle_member('jsonschema/__init__.py'),'_python_bundle/site-packages/jsonschema/__init__.py')
 def test_rpds_host_wheel_is_never_accepted(self):
  with self.assertRaises(AssertionError):
   helper.verify_android_extension(Path('rpds_py-2026.9.1-cp314-cp314-manylinux_2_28_x86_64.whl'),'unused',Path('.'))

class RuntimeTests(unittest.TestCase):
 def test_old_runtime_cannot_pass_observed_loader_regression(self):
  sys.path.insert(0,str(TOOLS))
  from elf_runtime import check_cpp_interfaces,MISSING_SYMBOL
  with self.assertRaisesRegex(ValueError,'__hash_memory'):
   check_cpp_interfaces({'runtime':(set(),set()),'shiboken':(set(),{MISSING_SYMBOL})},'runtime')
  check_cpp_interfaces({'runtime':({MISSING_SYMBOL},set()),'shiboken':(set(),{MISSING_SYMBOL})},'runtime')
 def test_unresolved_cpp_import_fails(self):
  sys.path.insert(0,str(TOOLS))
  from elf_runtime import check_cpp_interfaces,MISSING_SYMBOL
  with self.assertRaisesRegex(ValueError,r'Unresolved C\+\+ imports'):
   check_cpp_interfaces({'runtime':({MISSING_SYMBOL},set()),'consumer':(set(),{'_ZNSt6__ndk1_missing'})},'runtime')
 def test_truncated_elf_fails(self):
  sys.path.insert(0,str(TOOLS))
  from elf_runtime import elf_interface
  with self.assertRaises(ValueError):elf_interface(b'\x7fELF')

class SlimTests(unittest.TestCase):
 def setUp(self):
  sys.path.insert(0,str(TOOLS))
 def test_transitive_closure_handles_cycle_and_platform_dependencies(self):
  from slim_qt import dependency_closure
  providers={'ui':'ui','base':'base','unused':'unused'}
  deps={'ui':['base','libc.so'],'base':['ui'],'unused':[]}
  self.assertEqual(dependency_closure(['ui'],providers,deps,{'libc.so'}),{'ui','base'})
 def test_missing_native_provider_is_rejected(self):
  from slim_qt import dependency_closure
  with self.assertRaisesRegex(ValueError,'Unresolved native dependency'):
   dependency_closure(['ui'],{'ui':'ui'},{'ui':['missing']},set())
 def test_new_app_module_requires_allowlist_review(self):
  from slim_qt import check_app_imports
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp)
   (root/'app.py').write_text('from PySide6.QtCore import Qt\nfrom PySide6.QtGui import QIcon\nfrom PySide6.QtWidgets import QWidget\n')
   self.assertEqual(check_app_imports(root),['Core','Gui','Widgets'])
   (root/'extra.py').write_text('from PySide6 import QtMultimedia\n')
   with self.assertRaisesRegex(ValueError,'allowlist'):check_app_imports(root)
 def test_pruning_preserves_licenses_and_rejects_modified_members(self):
  from slim_qt import prune_installed,sha
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp);site=root/'site';native=root/'native';site.mkdir();native.mkdir()
   (site/'LICENSE').write_bytes(b'license');(site/'unused.so').write_bytes(b'old')
   plan={'retained_members':{'LICENSE':{'sha256':sha(b'license')}},'removed_members':{'unused.so':{'sha256':sha(b'old')}},'native_closure':{}}
   (site/'unused.so').write_bytes(b'changed')
   with self.assertRaisesRegex(ValueError,'changed'):prune_installed(plan,site,native)
   self.assertTrue((site/'unused.so').exists())
   (site/'unused.so').write_bytes(b'old');prune_installed(plan,site,native)
   self.assertEqual((site/'LICENSE').read_bytes(),b'license');self.assertFalse((site/'unused.so').exists())
 def test_elf_dependency_parser_rejects_truncated_file(self):
  from slim_qt import needed
  with self.assertRaises(ValueError):needed(b'\x7fELF')
 def test_size_model_counts_extracted_archive_and_unpacked_contents(self):
  import io,tarfile
  from apk_size import measure
  with tempfile.TemporaryDirectory() as temp:
   path=Path(temp)/'app.apk';stream=io.BytesIO()
   with tarfile.open(fileobj=stream,mode='w:gz') as tar:
    info=tarfile.TarInfo('file.py');info.size=3;tar.addfile(info,io.BytesIO(b'abc'))
   bundle=stream.getvalue()
   with zipfile.ZipFile(path,'w') as archive:
    archive.writestr('lib/arm64-v8a/libpybundle.so',bundle)
    archive.writestr('assets/private.tar',bundle)
    archive.writestr('lib/arm64-v8a/libexample.so',b'1234')
   with zipfile.ZipFile(path) as archive:report=measure(archive,path)
   self.assertEqual(report['modeled_installed_app_bytes'],path.stat().st_size+4+len(bundle))
   self.assertEqual(report['modeled_installed_data_bytes'],6)
   self.assertEqual(report['modeled_installed_payload_bytes'],path.stat().st_size+4+len(bundle)+6)
 def test_final_bundle_cannot_silently_drop_retained_members(self):
  import io,tarfile
  from slim_qt import verify_subset,sha
  with tempfile.TemporaryDirectory() as temp:
   path=Path(temp)/'app.apk';stream=io.BytesIO()
   with tarfile.open(fileobj=stream,mode='w:gz'):pass
   with zipfile.ZipFile(path,'w') as archive:archive.writestr('lib/arm64-v8a/libpybundle.so',stream.getvalue())
   plan={'retained_members':{'PySide6/__init__.py':{'sha256':sha(b'original')}},'removed_members':{},'native_closure':{}}
   with zipfile.ZipFile(path) as archive:
    with self.assertRaisesRegex(ValueError,'incomplete'):verify_subset(archive,plan)

if __name__=='__main__':unittest.main()
