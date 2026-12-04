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

if __name__=='__main__':unittest.main()
