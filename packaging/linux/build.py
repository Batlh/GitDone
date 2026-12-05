"""Native Linux x86_64 portable build with offline relocated entrypoint gate."""
import argparse
from contextlib import nullcontext
import ast
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from runtime import VERSION, build_runtime, is_elf, sha, system_licenses

ROOT = Path(__file__).resolve().parents[2]


def pack(bundle, archive, epoch):
    with archive.open('wb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as compressed, tarfile.open(fileobj=compressed, mode='w') as target:
        for path in [bundle, *sorted(bundle.rglob('*'))]:
            if path.is_symlink() and not path.resolve().is_relative_to(bundle.resolve()):
                raise ValueError('Portable symlink escapes application folder')
            info = target.gettarinfo(str(path), path.relative_to(bundle.parent).as_posix())
            info.uid = info.gid = 0
            info.uname = info.gname = ''
            info.mtime = epoch
            with path.open('rb') if path.is_file() and not path.is_symlink() else nullcontext() as data:
                target.addfile(info, data if info.isfile() else None)


def unpack(archive, destination):
    with tarfile.open(archive) as source:
        for entry in source:
            parts = Path(entry.name).parts
            if not parts or parts[0] != 'gitdone' or '..' in parts or Path(entry.name).is_absolute():
                raise ValueError('Unsafe portable archive path')
        source.extractall(destination, filter='data')


def toc_sources(value):
    if isinstance(value, (tuple, list)):
        if len(value) == 3 and value[2] in ('BINARY', 'EXTENSION') and isinstance(value[1], str):
            yield value[1]
        else:
            for item in value:
                yield from toc_sources(item)


def payload_manifest(bundle):
    rows = []
    for path in sorted(bundle.rglob('*')):
        if path.name == 'payload-manifest.json':
            continue
        if path.is_symlink():
            if not path.resolve().is_relative_to(bundle.resolve()):
                raise ValueError('Payload symlink escapes bundle')
            rows.append({'path': path.relative_to(bundle).as_posix(), 'symlink': os.readlink(path)})
        elif path.is_file():
            rows.append({'path': path.relative_to(bundle).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha(path)})
    (bundle / 'payload-manifest.json').write_text(json.dumps(rows, indent=2) + '\n')


def offline_command(executable, arguments, profile, timeout=60):
    display = os.environ.get('DISPLAY', '')
    if not re.fullmatch(r':\d+(?:\.\d+)?', display):
        raise ValueError('Run native build under xvfb-run for real X11 entrypoint validation')
    environment = {'HOME': str(profile), 'PATH': '', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8', 'QT_QPA_PLATFORM': 'xcb',
                   'DISPLAY': display, 'XAUTHORITY': os.environ.get('XAUTHORITY', ''),
                   'QT_X11_NO_MITSHM': '1'}
    for key, name in (('XDG_CACHE_HOME','cache'), ('XDG_CONFIG_HOME','config'), ('XDG_DATA_HOME','data'), ('XDG_RUNTIME_DIR','run'), ('TMPDIR','tmp')):
        path = profile / name
        path.mkdir(mode=0o700, exist_ok=True)
        environment[key] = str(path)
    command = ['/usr/bin/sudo', '-n', '/usr/bin/unshare', '--net',
               '--setuid=' + str(os.getuid()), '--setgid=' + str(os.getgid()), '--',
               '/usr/bin/env', '-i', *[key + '=' + value for key, value in environment.items()],
               str(executable), *arguments]
    subprocess.run(command, cwd=profile, check=True, timeout=timeout)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, required=True)
    output = p.parse_args().output.resolve()
    if sys.platform != 'linux' or platform.machine() != 'x86_64' or sys.version_info[:3] != (3,14,10):
        raise SystemExit('Native Linux x86_64 CPython3.14.10 required')
    if platform.libc_ver() != ('glibc', '2.39'):
        raise SystemExit('Build baseline is Ubuntu24.04/glibc2.39')
    output.mkdir(parents=True, exist_ok=True)
    epoch = int(subprocess.check_output(['git', 'show', '-s', '--format=%ct', 'HEAD'], cwd=ROOT, text=True))
    with tempfile.TemporaryDirectory(prefix='gitdone-linux-build-', dir=output.parent) as temp:
        work = Path(temp)
        command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir',
                   '--windowed', '--name', 'gitdone', '--distpath', str(work/'dist'),
                   '--workpath', str(work/'build'), '--specpath', str(work),
                   '--collect-data', 'jsonschema_specifications', '--collect-data', 'jsonschema']
        for source, target in (('courses','courses'), ('assets','assets'), ('design/course-schema-v2.json','design')):
            command.extend(['--add-data', str(ROOT/source) + os.pathsep + target])
        command.append(str(ROOT/'main.py'))
        subprocess.run(command, cwd=ROOT, check=True)
        bundle = work/'dist/gitdone'
        runtime_info, native_sources = build_runtime(work, bundle)
        # Reuse the existing platform-independent distribution/license collector.
        spec = importlib.util.spec_from_file_location('desktop_license_collector', ROOT/'packaging/windows/build.py')
        shared = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(shared)
        versions = shared.licenses(bundle, qt_source_supplements=("PySide6-Essentials", "shiboken6"))
        toc = ast.literal_eval((work/'build/gitdone/Analysis-00.toc').read_text())
        native_sources.update(Path(source) for source in toc_sources(toc) if source.startswith(('/usr/lib/','/lib/')))
        packages = system_licenses(native_sources, bundle)
        for name in ('libc.so.6','ld-linux-x86-64.so.2'):
            if any(bundle.rglob(name)):
                raise ValueError('Do not bundle the host C runtime/loader')
        metadata = {'commit': os.environ.get('GITHUB_SHA','local'), 'platform': 'linux-x86_64',
                    'minimum_glibc': '2.39', 'build_distribution': 'Ubuntu24.04',
                    'distributions': versions, 'learner_runtime': runtime_info, 'system_packages': packages,
                    'patchelf': subprocess.check_output(['/usr/bin/patchelf','--version'],text=True).strip(),
                    'relocated_entrypoint_test': 'PENDING', 'offline_network_namespace': 'PENDING'}
        (bundle/'build-info.json').write_text(json.dumps(metadata,indent=2)+'\n')
        (bundle/'START.txt').write_text('GitDone Linux x86_64\n\nArchiv vollstaendig entpacken und gitdone/gitdone starten.\nLinux mit glibc2.39 oder neuer und Desktop-Grafikbibliotheken benoetigt.\nGebaut und getestet auf Ubuntu24.04 mit X11/Xvfb.\nPython3.14.10, Kurse und Lizenzen sind enthalten; Lernbetrieb offline.\nDer Ordner _internal gehoert zur Anwendung.\nFortschritt liegt im persoenlichen Ordner ~/GitDone.\nOptionales Tcl/Tk ist in dieser Lernlaufzeit nicht enthalten.\nQA-Testpaket; keine Release-Veroeffentlichung.\n',encoding='utf-8')
        payload_manifest(bundle)
        archive = output/'gitdone-linux-x86_64-portable.tar.gz'
        pack(bundle,archive,epoch)
        relocated = work/'Relocated application with spaces'
        relocated.mkdir()
        unpack(archive,relocated)
        # Hide the original configured prefix before validating the real archive.
        bundle.rename(work/'original-bundle-not-at-configured-prefix')
        final = relocated/'gitdone'
        profile = work/'clean-home'
        profile.mkdir()
        runtime = final/'_internal/runtime/bin/python3.14'
        probe = "import sys,pathlib,importlib,importlib.util,socket,os; root=pathlib.Path(sys.executable).resolve().parents[1]; assert sys.version_info[:3]==(3,14,10); assert pathlib.Path(sys.prefix).resolve()==root; assert all(pathlib.Path(p).resolve().is_relative_to(root) for p in sys.path); modules=[importlib.import_module(n) for n in ('ssl','sqlite3','ctypes','bz2','lzma','zlib','decimal','compression.zstd','readline','curses')]; assert all(pathlib.Path(m.__file__).resolve().is_relative_to(root) for m in modules); assert importlib.util.find_spec('_tkinter') is None; assert not any('/opt/hostedtoolcache/Python/' in p for p in sys.path); assert not any('/opt/hostedtoolcache/Python/' in line for line in pathlib.Path('/proc/self/maps').read_text().splitlines() if 'libpython' in line); assert [name for _,name in socket.if_nameindex()]==['lo']; s=socket.socket();s.settimeout(.5); assert s.connect_ex(('198.51.100.1',443))!=0; print('PASS relocated bundled CPython, required stdlib, clean paths and isolated network')"
        offline_command(runtime,['-I','-B','-X','utf8','-c',probe],profile)
        selftest_report = profile/'selftest.json'
        offline_command(final/'gitdone',['--self-test','--self-test-report',str(selftest_report)],profile)
        details = json.loads(selftest_report.read_text(encoding='utf-8'))
        if any(details.get(key) != 'PASS' for key in ('status','stop_before_timeout','next_task_grading')):
            raise ValueError('Live stop / next-task gate failed')
        metadata['desktop_selftest'] = details
        metadata['relocated_entrypoint_test'] = 'PASS'
        metadata['offline_network_namespace'] = 'PASS'
        metadata['graphical_entrypoint'] = 'X11/xcb under Xvfb; normal app reference-solution grading'
        (final/'build-info.json').write_text(json.dumps(metadata,indent=2)+'\n')
        for path in (final/'_internal/runtime').rglob('__pycache__'):
            shutil.rmtree(path)
        payload_manifest(final)
        pack(final,archive,epoch)
        digest = sha(archive)
        (output/'SHA256SUMS.txt').write_text(digest+'  '+archive.name+'\n',encoding='ascii')
        (output/'linux-build-review.json').write_text(json.dumps({'commit':metadata['commit'],'archive':archive.name,'sha256':digest,'bytes':archive.stat().st_size,'runtime_source_sha256':runtime_info['source_sha256'],'relocated_entrypoint_test':'PASS','offline_network_namespace':'PASS','desktop_selftest':details,'target':'linux-x86_64-glibc2.39','other_distributions':'UNVERIFIED'},indent=2)+'\n')
        print('PASS actual relocated archive, independent bundled Python, offline GUI course grading; SHA256',digest)

if __name__ == '__main__':
    main()
