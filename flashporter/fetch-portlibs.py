"""Fetches the 3DS libraries from the official devkitPro devkitARM container.

The container image is public on Docker Hub. Only /opt/devkitpro/portlibs and
/opt/devkitpro/libctru are extracted: they are ARM static libraries and headers,
so they work with the Windows devkitARM compiler. The container's Linux
executables are not extracted.
"""
import json
import tarfile
import urllib.request
from pathlib import Path

STAGE = Path(r'C:\Users\furka\Documents\GitHub\forge.store\flashporter\cache\dkp')
REPO = 'devkitpro/devkitarm'
PREFIXES = ('opt/devkitpro/portlibs/', 'opt/devkitpro/libctru/')


def token():
    url = f'https://auth.docker.io/token?service=registry.docker.io&scope=repository:{REPO}:pull'
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)['token']


def manifest():
    headers = {'Authorization': f'Bearer {token()}',
               'Accept': 'application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json'}
    request = urllib.request.Request(f'https://registry-1.docker.io/v2/{REPO}/manifests/latest', headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        index = json.load(response)
    digest = next(m['digest'] for m in index['manifests']
                  if m['platform']['architecture'] == 'amd64' and m['platform']['os'] == 'linux')
    headers['Accept'] = 'application/vnd.oci.image.manifest.v1+json'
    request = urllib.request.Request(f'https://registry-1.docker.io/v2/{REPO}/manifests/{digest}', headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def main():
    image = manifest()
    STAGE.mkdir(parents=True, exist_ok=True)
    files = symlinks = 0
    for number, layer in enumerate(image['layers'], 1):
        print(f"layer {number}/{len(image['layers'])} {layer['size'] / 1048576:.1f} MB", flush=True)
        headers = {'Authorization': f'Bearer {token()}'}
        request = urllib.request.Request(
            f"https://registry-1.docker.io/v2/{REPO}/blobs/{layer['digest']}", headers=headers)
        with urllib.request.urlopen(request, timeout=120) as response:
            with tarfile.open(fileobj=response, mode='r|gz') as archive:
                for member in archive:
                    if not member.name.startswith(PREFIXES):
                        continue
                    relative = member.name[len('opt/devkitpro/'):]
                    target = STAGE / relative
                    if member.isdir():
                        target.mkdir(parents=True, exist_ok=True)
                    elif member.isfile():
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with archive.extractfile(member) as source:
                            target.write_bytes(source.read())
                        files += 1
                    elif member.issym() or member.islnk():
                        symlinks += 1
        print(f'  extracted so far: {files} files, {symlinks} links skipped', flush=True)
    print(f'done: {files} files in {STAGE}')


if __name__ == '__main__':
    main()
