"""Copy the Monaco editor into assets/monaco, so browsers never need a CDN.

    python scripts/vendor_monaco.py

Downloads the pinned monaco-editor package from npm, checks it against the
hash below and keeps only what a Python editor loads: the editor itself, its
background worker and Python highlighting. To upgrade, change VERSION and
INTEGRITY (`npm view monaco-editor@X dist.integrity`), run this, and let the
browser tests confirm the editor still works without the internet.
"""

import base64
import hashlib
import io
import posixpath
import re
import shutil
import tarfile
import urllib.request
from pathlib import Path

VERSION = "0.55.1"  # what @monaco-editor/loader 1.7.0 would fetch from its CDN
INTEGRITY = "sha512-jz4x+TJNFHwHtwuV9vA9rMujcZRb0CEilTEwG2rRSpe/A7Jdkuj8xPKttCgOh+v/lkHy7HsZ64oj+q3xoAFl9A=="
URL = f"https://registry.npmjs.org/monaco-editor/-/monaco-editor-{VERSION}.tgz"
TARGET = Path(__file__).parent.parent / "assets" / "monaco"

VS = "package/min/vs/"
ENTRY_POINTS = [
    "loader.js",
    "nls.messages-loader.js",  # an AMD plugin, so not in the plain dependency list
    "editor/editor.main.js",
    "editor/editor.main.css",
]
LOADED_ON_DEMAND = [r"python-[\w-]+\.js", r"assets/editor\.worker-[\w-]+\.js"]


def static_dependencies(name: str, source: str) -> list[str]:
    """Files an AMD module lists in ``define("id", ["./a", "../b"], ...)``."""
    match = re.search(r"\bdefine\((?:\"[^\"]*\",\s*)?\[([^\]]*)\]", source)
    if not match or name == "loader.js":
        return []
    return [
        posixpath.normpath(posixpath.join(posixpath.dirname(name), dep)) + ".js"
        for dep in re.findall(r"[\"'](\.[^\"']+)[\"']", match.group(1))
    ]


def main() -> None:
    with urllib.request.urlopen(URL, timeout=60) as response:
        data = response.read()
    actual = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    if actual != INTEGRITY:
        raise SystemExit(f"monaco-editor {VERSION} does not match INTEGRITY: {actual}")

    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        files = {
            m.name: tar.extractfile(m).read()
            for m in tar.getmembers()
            if m.isfile() and (m.name.startswith(VS) or m.name.count("/") == 1)
        }
    vs = {name[len(VS):]: body for name, body in files.items() if name.startswith(VS)}

    queue = list(ENTRY_POINTS)
    for pattern in LOADED_ON_DEMAND:
        found = [name for name in vs if re.fullmatch(pattern, name)]
        if len(found) != 1:
            raise SystemExit(f"Expected one file matching {pattern}, found {found}")
        queue += found
    keep: dict[str, bytes] = {}
    while queue:
        name = queue.pop()
        if name not in keep:
            keep[name] = vs[name]
            if name.endswith(".js"):
                queue += static_dependencies(name, vs[name].decode("utf-8"))

    if TARGET.exists():
        shutil.rmtree(TARGET)
    for name, body in keep.items():
        path = TARGET / "vs" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    for name in ("LICENSE", "ThirdPartyNotices.txt"):
        (TARGET / name).write_bytes(files[f"package/{name}"])
    (TARGET / "VERSION").write_bytes(f"monaco-editor {VERSION}\n".encode())
    total = sum(map(len, keep.values()))
    print(f"monaco-editor {VERSION}: {len(keep)} files, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
