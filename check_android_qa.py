"""Regression gates for separate QA identity and fail-closed signing."""
import base64
import configparser
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
def load(name):
    spec = importlib.util.spec_from_file_location('qa_' + name, ROOT / 'packaging/android/qa' / (name + '.py'))
    module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module
config = load('configure')
signer = load('sign')

class QASigningTests(unittest.TestCase):
    def test_separate_id_keeps_previous_qa_and_production_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'spec'
            p.write_text('[app]\npackage.domain=io.github.batlh\npackage.name=gitdoneslimqa\np4a.bootstrap=qt\n')
            config.configure(p, 100001)
            cfg = configparser.RawConfigParser();cfg.read(p)
            self.assertEqual(cfg['app']['package.name'], 'gitdoneqa')
            self.assertEqual(cfg['app']['android.numeric_version'], '100001')
            self.assertNotEqual(config.PACKAGE, 'io.github.batlh.gitdoneslimqa')
            self.assertNotEqual(config.PACKAGE, 'io.github.batlh.GitDone')
    def test_other_identity_and_invalid_versions_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'spec';p.write_text('[app]\npackage.domain=io.github.batlh\npackage.name=GitDone\np4a.bootstrap=qt\n')
            for code in (1,0,2100000001):
                with self.assertRaises(ValueError):config.configure(p,code)
    def test_missing_secrets_fail(self):
        with self.assertRaises(ValueError):signer.secret_material({})
    def test_invalid_material_and_alias_fail(self):
        env={key:'test' for key in signer.SECRET_NAMES};env['GITDONE_QA_KEY_ALIAS']='gitdone-qa'
        for value in ('!invalid!',base64.b64encode(b'tiny').decode()):
            env['GITDONE_QA_KEYSTORE_B64']=value
            with self.assertRaises(ValueError):signer.secret_material(env)
        env['GITDONE_QA_KEY_ALIAS']='release'
        with self.assertRaises(ValueError):signer.secret_material(env)
    def test_badging_identity_is_exact(self):
        self.assertEqual(signer.badging_identity("package: name='io.github.batlh.gitdoneqa' versionCode='100001'"),('io.github.batlh.gitdoneqa',100001))
        with self.assertRaises(ValueError):signer.badging_identity('bad')
    def test_old_qa_cannot_be_signed_or_create_output(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(signer,'tool',return_value="package: name='io.github.batlh.gitdoneslimqa' versionCode='100001'\napplication-debuggable"):
            output=Path(folder)/'signed'
            with patch.object(signer,'secret_material',side_effect=AssertionError('Secrets read for wrong app')):
                with self.assertRaises(ValueError):signer.sign(Path('old.apk'),output,[],[],[],100001)
            self.assertFalse(output.exists())
    def test_missing_debug_flag_fails_before_secrets(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(signer,'tool',return_value="package: name='io.github.batlh.gitdoneqa' versionCode='100001'"):
            with patch.object(signer,'secret_material',side_effect=AssertionError('Secrets read for non-QA app')):
                with self.assertRaises(ValueError):signer.sign(Path('old.apk'),Path(folder)/'signed',[],[],[],100001)

if __name__ == '__main__':unittest.main()
