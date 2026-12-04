"""Opt-in Qt Widgets subset from pinned official wheels; no runtime code execution."""
import argparse
import ast
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import struct
import xml.etree.ElementTree as ET
import zipfile

PYSIDE_SHA256 = 'c6bc0410f327d26508e5ed906ae73b5d0bd665824237a79e7e83eff9da20dae5'
SHIBOKEN_SHA256 = '4ebb902c62b73b24785f250b307130061b33af685c461a9c087f170af1c29fce'
ROOTS = ('Core', 'Gui', 'Widgets')
# Android uses its native IME. These optional desktop/headless/PDF plugins are
# outside this Widgets app's capabilities and must be retested on-device.
PLUGIN_EXCLUDES = {
    'libplugins_platforminputcontexts_qtvirtualkeyboardplugin_arm64-v8a.so': 'Use Android native input method; no Qt VirtualKeyboard/QML UI',
    'libplugins_platforms_qminimal_arm64-v8a.so': 'Headless/desktop platform, not the Android activity',
    'libplugins_platforms_qoffscreen_arm64-v8a.so': 'Host self-tests use host Qt, not this Android package',
    'libplugins_imageformats_qpdf_arm64-v8a.so': 'No PDF image rendering in course or application assets',
}
# Libraries supplied by the existing target CPython/NDK build or Android platform.
EXTERNAL = {'libc++_shared.so', 'libpython3.14.so', 'libc.so', 'libm.so', 'libdl.so',
            'liblog.so', 'libandroid.so', 'libz.so', 'libEGL.so', 'libGLESv2.so',
            'libGLESv3.so', 'libOpenSLES.so', 'libjnigraphics.so', 'libvulkan.so'}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def needed(data):
    """Read DT_NEEDED from bounded ELF64/AArch64 sections, without loading a .so."""
    def span(offset, length):
        if offset < 0 or length < 0 or offset + length > len(data):
            raise ValueError('Truncated ELF')
        return data[offset:offset + length]
    if len(data) < 64 or data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', data, 18)[0] != 183:
        raise ValueError('Expected ELF64 little-endian AArch64')
    offset = struct.unpack_from('<Q', data, 40)[0]
    size, count = struct.unpack_from('<HH', data, 58)
    if size < 64 or not count:
        raise ValueError('Missing ELF sections')
    span(offset, size * count)
    rows = [struct.unpack_from('<IIQQQQIIQQ', data, offset + i * size) for i in range(count)]
    result = []
    for row in rows:
        if row[1] != 6:
            continue
        if row[6] >= len(rows) or row[9] != 16 or row[5] % 16:
            raise ValueError('Invalid ELF dynamic section')
        strings_row = rows[row[6]]
        strings = span(strings_row[4], strings_row[5])
        span(row[4], row[5])
        for position in range(row[4], row[4] + row[5], 16):
            tag, value = struct.unpack_from('<qQ', data, position)
            if tag == 0:
                break
            if tag == 1:
                end = strings.find(b'\0', value)
                if end < value:
                    raise ValueError('Invalid DT_NEEDED name')
                result.append(strings[value:end].decode('ascii'))
    return sorted(set(result))

def dependency_closure(roots, providers, dependencies, external):
    selected = set()
    pending = list(roots)
    while pending:
        name = pending.pop()
        if name in selected:
            continue
        if name not in providers:
            raise ValueError('Missing bundled native provider: ' + name)
        selected.add(name)
        for dep in dependencies[name]:
            if dep in providers:
                pending.append(dep)
            elif dep not in external:
                raise ValueError('Unresolved native dependency: ' + name + ' -> ' + dep)
    return selected

def check_app_imports(app):
    modules = set()
    for path in sorted(Path(app).rglob('*.py')):
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8-sig'))):
            names = [node.module] if isinstance(node, ast.ImportFrom) else ([a.name for a in node.names] if isinstance(node, ast.Import) else [])
            for name in names:
                if name and name.startswith('PySide6.Qt'):
                    modules.add(name.split('.')[1][2:])
                if isinstance(node, ast.ImportFrom) and node.module == 'PySide6':
                    modules.update(a.name[2:] for a in node.names if a.name.startswith('Qt'))
    if modules != set(ROOTS):
        raise ValueError('Review Qt module allowlist for application imports: ' + repr(sorted(modules)))
    return sorted(modules)

def make_plan(pyside, shiboken):
    for path, digest in ((pyside, PYSIDE_SHA256), (shiboken, SHIBOKEN_SHA256)):
        if sha(Path(path).read_bytes()) != digest:
            raise ValueError('Unexpected official Qt wheel hash')
    files = {}; providers = {}; dependencies = {}
    with zipfile.ZipFile(pyside) as qt, zipfile.ZipFile(shiboken) as sb:
        for label, archive in (('pyside', qt), ('shiboken', sb)):
            for item in archive.infolist():
                if item.is_dir():
                    continue
                path = PurePosixPath(item.filename)
                if path.is_absolute() or '..' in path.parts or '\\' in item.filename:
                    raise ValueError('Unsafe wheel path')
                data = archive.read(item)
                files[item.filename] = {'sha256': sha(data), 'bytes': len(data), 'wheel': label}
                if item.filename.endswith('.so'):
                    name = path.name
                    if name in providers:
                        raise ValueError('Ambiguous native provider: ' + name)
                    providers[name] = item.filename
                    dependencies[name] = needed(data)
        roots = {f'Qt{m}.abi3.so' for m in ROOTS} | {'libpyside6.abi3.so', 'libshiboken6.abi3.so'}
        metadata_plugins = set()
        for module in ROOTS:
            name = f'PySide6/Qt/lib/Qt6{module}_arm64-v8a-android-dependencies.xml'
            xml = ET.fromstring(qt.read(name))
            for node in xml.iter():
                path = node.get('file', '').removeprefix('./')
                if path.startswith('plugins/'):
                    prefix = 'PySide6/Qt/' + path
                    if path.endswith('.so'):
                        if prefix not in files:
                            raise ValueError('Missing metadata plugin: ' + prefix)
                        metadata_plugins.add(prefix)
                    else:
                        metadata_plugins.update(n for n in files if n.startswith(prefix + '/') and n.endswith('.so'))
        metadata_plugins = {n for n in metadata_plugins if PurePosixPath(n).name not in PLUGIN_EXCLUDES}
        roots.update(PurePosixPath(n).name for n in metadata_plugins)
        selected = dependency_closure(roots, providers, dependencies, EXTERNAL)
        if any(n.startswith(('libQt6Qml', 'libQt6Quick')) for n in selected):
            raise ValueError('Qt Quick/QML resources need a separate audited plan')
        keep_native = {providers[n] for n in selected}
        retained = {}; removed = {}
        for name, row in files.items():
            if row['wheel'] != 'pyside':
                continue
            keep = True
            if name.endswith('.so'):
                keep = name in keep_native
            elif name.startswith('PySide6/Qt/qml/'):
                keep = False
            elif name.startswith('PySide6/Qt/translations/'):
                keep = PurePosixPath(name).name.startswith('qtbase_')
            (retained if keep else removed)[name] = row
    return {'schema': 1, 'candidate': 'widgets-module-subset-v1',
            'wheel_sha256': {'pyside': PYSIDE_SHA256, 'shiboken': SHIBOKEN_SHA256},
            'qt_roots': list(ROOTS), 'metadata_plugins': sorted(metadata_plugins),
            'excluded_plugins': PLUGIN_EXCLUDES,
            'native_closure': {n: {'wheel_member': providers[n], 'needed': dependencies[n],
                                    'sha256': files[providers[n]]['sha256'], 'bytes': files[providers[n]]['bytes']} for n in sorted(selected)},
            'external_dependencies': sorted({d for n in selected for d in dependencies[n] if d not in selected}),
            'retained_members': retained, 'removed_members': removed,
            'retained_pyside_bytes': sum(x['bytes'] for x in retained.values()),
            'removed_pyside_bytes': sum(x['bytes'] for x in removed.values()),
            'deduplication': False, 'device_runtime': 'UNVERIFIED'}

def prune_installed(plan, destination, native):
    """Used by the build recipe before byte-compilation/stripping; only wheel-owned paths."""
    destination, native = Path(destination).resolve(), Path(native).resolve()
    for name, row in plan['retained_members'].items():
        path = destination / name
        if not path.is_file() or sha(path.read_bytes()) != row['sha256']:
            raise ValueError('Retained wheel member changed or absent: ' + name)
    # Each selected PySide library is also supplied in Android nativeLibraryDir.
    # Preserve the original Python/Qt layout in this first candidate; no deduplication.
    for name, info in plan['native_closure'].items():
        member = info['wheel_member']
        if member in plan['retained_members']:
            shutil.copyfile(destination / member, native / name)
    for name, row in plan['removed_members'].items():
        path = destination / name
        if not path.is_relative_to(destination) or not path.is_file() or sha(path.read_bytes()) != row['sha256']:
            raise ValueError('Removed wheel member changed or unsafe: ' + name)
        path.unlink()
        # The generated upstream recipe copied all Qt/lib entries before pruning.
        copy = native / PurePosixPath(name).name
        if name.endswith('.so') and copy.is_file():
            if sha(copy.read_bytes()) != row['sha256']:
                raise ValueError('Unexpected native collision: ' + name)
            copy.unlink()
    for name in plan['retained_members']:
        if not (destination / name).is_file():
            raise ValueError('Retained file lost: ' + name)


def verify_subset(archive, plan):
    import tarfile
    expected = {'_python_bundle/site-packages/' + name: row['sha256']
                for name, row in plan['retained_members'].items()}
    forbidden = {'_python_bundle/site-packages/' + name for name in plan['removed_members']}
    actual = {}
    with archive.open('lib/arm64-v8a/libpybundle.so') as raw, tarfile.open(fileobj=raw, mode='r|*') as tar:
        for item in tar:
            if not item.isfile():
                continue
            if item.name in forbidden:
                raise ValueError('Excluded Qt member present in APK: ' + item.name)
            if item.name in expected:
                actual[item.name] = sha(tar.extractfile(item).read())
    if actual != expected:
        raise ValueError('Final Qt subset is incomplete or modified: ' + repr(sorted(set(expected) - set(actual))))
    selected = plan['native_closure']
    for name, row in selected.items():
        path = 'lib/arm64-v8a/' + name
        if path not in archive.namelist():
            raise ValueError('Native Qt dependency missing in final APK: ' + name)
        if sha(archive.read(path)) != row['sha256']:
            raise ValueError('Native Qt dependency differs from pinned wheel: ' + name)
    for name in plan['removed_members']:
        if name.endswith('.so') and 'lib/arm64-v8a/' + PurePosixPath(name).name in archive.namelist():
            raise ValueError('Excluded Qt native copy present: ' + name)
    return len(actual)

def configure(recipes, pyside, shiboken, app, report, spec):
    import configparser
    import shlex
    check_app_imports(app)
    plan = make_plan(pyside, shiboken)
    cfg = configparser.RawConfigParser()
    cfg.read(spec)
    settings = cfg['app']
    if settings['package.name'] != 'gitdoneintegrationqa' or settings['p4a.bootstrap'] != 'qt':
        raise ValueError('Slim candidate requires the configured integrated QA app')
    arguments = shlex.split(settings['p4a.extra_args'])
    updated = []
    for arg in arguments:
        if arg.startswith('--qt-libs='):
            if set(arg.split('=', 1)[1].split(',')) != set(ROOTS):
                raise ValueError('Unexpected Qt startup modules')
        if arg.startswith('--load-local-libs='):
            values = arg.split('=', 1)[1].split(',')
            kept = []
            for name in values:
                if not name:
                    continue
                binary = 'lib' + name + '_arm64-v8a.so'
                if binary in PLUGIN_EXCLUDES:
                    continue
                if binary not in plan['native_closure']:
                    raise ValueError('Unexpected startup library: ' + binary)
                kept.append(name)
            arg = '--load-local-libs=' + ','.join(kept)
        updated.append(arg)
    settings['p4a.extra_args'] = ' '.join(updated)
    settings['package.name'] = 'gitdoneslimqa'
    settings['title'] = 'GitDone Slim QA'
    with Path(spec).open('w') as stream:
        cfg.write(stream)
    recipe = Path(recipes) / 'PySide6' / '__init__.py'
    text = recipe.read_text()
    if text.count('recipe = PySideRecipe()') != 1 or 'class PySideRecipe(PythonRecipe):' not in text:
        raise ValueError('Unexpected generated Qt recipe')
    # Upstream copyright/license header is preserved unchanged.
    text += '\n# GitDone opt-in subset; original upstream recipe above remains unchanged.\nimport importlib.util as _importlib\n_s = _importlib.spec_from_file_location("gitdone_slim_qt", Path(__file__).with_name("slim_qt.py"))\n_slim = _importlib.module_from_spec(_s)\n_s.loader.exec_module(_slim)\n\nclass GitDoneSlimPySideRecipe(PySideRecipe):\n    def build_arch(self, arch):\n        super().build_arch(arch)\n        import json\n        plan = json.loads(Path(__file__).with_name("slim-plan.json").read_text())\n        _slim.prune_installed(plan, self.ctx.get_python_install_dir(arch.arch), self.ctx.get_libs_dir(arch.arch))\n\nrecipe = GitDoneSlimPySideRecipe()\n'
    recipe.write_text(text)
    shutil.copyfile(Path(__file__), recipe.with_name('slim_qt.py'))
    data = json.dumps(plan, indent=2, sort_keys=True) + '\n'
    recipe.with_name('slim-plan.json').write_text(data)
    Path(report).write_text(data)
    print('Qt subset native libraries:', len(plan['native_closure']))
    print('Retained PySide bytes:', plan['retained_pyside_bytes'], 'removed:', plan['removed_pyside_bytes'])

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for key in ('recipes', 'pyside', 'shiboken', 'app', 'report', 'spec'):
        p.add_argument('--' + key, type=Path, required=True)
    a = p.parse_args()
    configure(a.recipes, a.pyside, a.shiboken, a.app, a.report, a.spec)
