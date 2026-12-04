"""Measure APK and nested runtime contents; not Android Settings accounting."""
import hashlib
import tarfile

def measure(archive, apk):
    nested = {}
    for name in ('assets/private.tar', 'lib/arm64-v8a/libpybundle.so'):
        with archive.open(name) as raw, tarfile.open(fileobj=raw, mode='r|*') as tar:
            rows = [(m.name, m.size) for m in tar if m.isfile()]
        nested[name] = {'regular_file_bytes': sum(size for _, size in rows), 'files': len(rows)}
    native = [m for m in archive.infolist() if m.filename.startswith('lib/')
              and m.filename.endswith('.so') and not m.filename.endswith('/libpybundle.so')]
    result = {'apk_bytes': apk.stat().st_size, 'apk_sha256': hashlib.sha256(apk.read_bytes()).hexdigest(),
              'zip_uncompressed_bytes': sum(m.file_size for m in archive.infolist()),
              'native_libraries': len(native), 'native_file_bytes': sum(m.file_size for m in native),
              'native_zip_compressed_bytes': sum(m.compress_size for m in native),
              'python_bundle_zip_compressed_bytes': archive.getinfo('lib/arm64-v8a/libpybundle.so').compress_size,
              'nested': nested, 'device_storage_accounting': 'UNVERIFIED'}
    # extractNativeLibs=true extracts libpybundle.so as well. Despite its .so
    # suffix it is a compressed Python archive, which remains alongside the
    # unpacked Python files. Count both real storage copies.
    result['extracted_python_bundle_archive_bytes'] = archive.getinfo('lib/arm64-v8a/libpybundle.so').file_size
    result['modeled_installed_app_bytes'] = result['apk_bytes'] + result['native_file_bytes'] + result['extracted_python_bundle_archive_bytes']
    result['modeled_installed_data_bytes'] = sum(x['regular_file_bytes'] for x in nested.values())
    result['modeled_installed_payload_bytes'] = result['modeled_installed_app_bytes'] + result['modeled_installed_data_bytes']
    result['model_assumption'] = 'extractNativeLibs=true; compressed Python bundle remains extracted beside unpacked files'
    result['model_excludes'] = ['filesystem allocation', 'ART/dex optimization', 'caches', 'additional runtime copies']
    return result
