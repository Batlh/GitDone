"""Build a relocatable learner CPython from the pinned official source archive."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import urllib.request

VERSION = '3.14.10'
SOURCE_URL = f'https://www.python.org/ftp/python/{VERSION}/Python-{VERSION}.tgz'
SOURCE_SHA256 = '9e4996c19ae5a3df31f10c37723661f71d3455d73bd005f79df7098e5cc13192'
GLIBC = {'libc.so.6', 'libm.so.6', 'libpthread.so.0', 'libdl.so.2', 'librt.so.1',
         'libresolv.so.2', 'libutil.so.1', 'ld-linux-x86-64.so.2'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def is_elf(path):
    if not path.is_file():
        return False
    with path.open('rb') as stream:
        return stream.read(4) == b'\x7fELF'


def command(args, **kw):
    subprocess.run([str(x) for x in args], check=True, **kw)


def system_licenses(sources, bundle):
    packages = {}
    for source in sorted({str(Path(x).resolve()) for x in sources}):
        if not (source.startswith('/usr/lib/') or source.startswith('/lib/')):
            continue
        result = subprocess.run(['/usr/bin/dpkg-query', '-S', source], text=True, capture_output=True)
        if result.returncode:
            # usrmerge may retain the /lib path in the dpkg database.
            alternate = source.removeprefix('/usr')
            result = subprocess.run(['/usr/bin/dpkg-query', '-S', alternate], text=True, capture_output=True)
        if result.returncode:
            raise ValueError('System library has no package provenance: ' + source)
        owner = result.stdout.splitlines()[0].rsplit(': ', 1)[0]
        if owner not in packages:
            version = subprocess.check_output(['/usr/bin/dpkg-query', '-W', '-f=${Version}', owner], text=True)
            copyright = Path('/usr/share/doc') / owner.split(':')[0] / 'copyright'
            if not copyright.is_file():
                raise ValueError('Missing system-library copyright: ' + owner)
            target = bundle / 'licenses/system' / owner.replace(':', '_') / 'copyright'
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(copyright, target)
            packages[owner] = {'version': version, 'copyright_sha256': sha(target), 'source_files': []}
        packages[owner]['source_files'].append({'path': source, 'sha256': sha(source)})
    common = bundle / 'licenses/system/common-licenses'
    if not common.exists():
        shutil.copytree('/usr/share/common-licenses', common)
    return packages


def build_runtime(work, bundle):
    archive = work / 'Python.tgz'
    urllib.request.urlretrieve(SOURCE_URL, archive)
    if sha(archive) != SOURCE_SHA256:
        raise ValueError('Official CPython source hash mismatch')
    with tarfile.open(archive) as source:
        source.extractall(work, filter='data')
    source = work / ('Python-' + VERSION)
    runtime = bundle / '_internal/runtime'
    runtime.parent.mkdir(parents=True, exist_ok=True)
    # Tcl/Tk needs a separate data/runtime qualification. The Qt app does not use it.
    (source / 'Modules/Setup.local').write_text('*disabled*\n_tkinter\n')
    env = os.environ.copy()
    for key in ('PYTHONHOME', 'PYTHONPATH', 'LD_LIBRARY_PATH'):
        env.pop(key, None)
    env['CFLAGS'] = '-O2 -g0'
    options = ['--prefix=' + str(runtime), '--enable-shared', '--disable-test-modules',
               '--with-ensurepip=no', '--with-system-expat']
    command([source / 'configure', *options], cwd=source, env=env)
    command(['/usr/bin/make', '-j2'], cwd=source, env=env)
    command(['/usr/bin/make', 'install'], cwd=source, env=env)
    # Development-only headers and static archives are not part of the learner runtime.
    for path in [runtime / 'include', *runtime.glob('lib/python3.14/config-*')]:
        if path.exists():
            if not path.resolve().is_relative_to(runtime.resolve()):
                raise ValueError('Development path escapes runtime')
            shutil.rmtree(path)
    for path in runtime.rglob('__pycache__'):
        shutil.rmtree(path)
    # Keep only usable interpreter entrypoints; configure/pydoc/IDLE scripts
    # contain an absolute build-prefix shebang or need omitted development data.
    for path in (runtime / 'bin').iterdir():
        if path.name not in {'python3.14', 'python3'}:
            path.unlink()
    for path in runtime.glob('lib/*.a'):
        path.unlink()
    if (runtime / 'lib/pkgconfig').exists():
        shutil.rmtree(runtime / 'lib/pkgconfig')
    library_dir = runtime / 'lib'
    resolver = dict(env, LD_LIBRARY_PATH=str(library_dir))
    native_sources = set()
    for binary in sorted(runtime.rglob('*')):
        if not is_elf(binary) or binary.is_symlink():
            continue
        listing = subprocess.check_output(['/usr/bin/ldd', str(binary)], env=resolver, text=True)
        if 'not found' in listing:
            raise ValueError('Unresolved CPython dependency: ' + listing)
        for name, location in re.findall(r'^\s*(\S+) => (/[^(\n]+) \(', listing, re.M):
            location = Path(location.strip()).resolve()
            if name in GLIBC or location.is_relative_to(runtime.resolve()):
                continue
            target = library_dir / name
            if target.exists() and sha(target) != sha(location):
                raise ValueError('Native dependency collision: ' + name)
            if not target.exists():
                shutil.copyfile(location, target)
            native_sources.add(location)
    # No absolute build-host RPATHs or reliance on the setup-python installation.
    for binary in sorted(runtime.rglob('*')):
        if not is_elf(binary) or binary.is_symlink():
            continue
        relative = os.path.relpath(library_dir, binary.parent)
        rpath = '$ORIGIN' + (('/' + relative) if relative != '.' else '')
        command(['/usr/bin/patchelf', '--set-rpath', rpath, binary])
    licenses = bundle / 'licenses/CPython-source'
    manifest = []
    for path in sorted(source.rglob('*')):
        if not path.is_file() or not path.name.lower().startswith(('license', 'copying', 'copyright', 'notice')):
            continue
        target = licenses / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        manifest.append({'path': path.relative_to(source).as_posix(), 'sha256': sha(path)})
    shutil.copyfile(source / 'LICENSE', runtime / 'LICENSE.txt')
    return {'version': VERSION, 'source_url': SOURCE_URL, 'source_sha256': SOURCE_SHA256,
            'configure_flags': [x if not x.startswith('--prefix=') else '--prefix=<bundle>/_internal/runtime' for x in options],
            'omitted_optional_modules': ['_tkinter'], 'source_licenses': manifest}, native_sources
