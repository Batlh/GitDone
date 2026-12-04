"""Configure the Qt-generated Buildozer spec for the integrated QA app."""
import argparse
import configparser
from pathlib import Path
import shutil

p=argparse.ArgumentParser()
p.add_argument('--repo',type=Path,required=True)
p.add_argument('--java',type=Path,required=True)
p.add_argument('--cxx-runtime',type=Path,required=True)
p.add_argument('--bridge',type=Path,required=True)
a=p.parse_args()
cfg=configparser.RawConfigParser()
cfg.read('buildozer.spec')
app=cfg['app']
assert app['p4a.bootstrap']=='qt'
assert app['p4a.commit']=='58d21141f17c889bf8585f5665921d72028f8831'
assert app['requirements']=='python3,shiboken6,PySide6'
recipes=Path(app['p4a.local_recipes']).resolve()
assert recipes.is_relative_to(Path.cwd().resolve())
shutil.copytree(a.repo/'packaging/android/app/recipes/gitdone_coredeps',recipes/'gitdone_coredeps')
app.update({'title':'GitDone Integration QA','package.name':'gitdoneintegrationqa','package.domain':'io.github.batlh',
 'requirements':'python3,shiboken6,PySide6,gitdone_coredeps','source.include_exts':'py,json,png,jpg,ico,svg,txt,md,xml,qml,js',
 'source.exclude_dirs':'deployment,.buildozer,bin,__pycache__','source.exclude_patterns':'*.sqlite,*.db,*.pyc',
 'android.add_src':str(a.java.resolve()),
 'android.add_libs_arm64_v8a':str(a.bridge.resolve())+','+str(a.cxx_runtime.resolve())})
assert 'services' not in app
with Path('buildozer.spec').open('w') as stream:cfg.write(stream)
