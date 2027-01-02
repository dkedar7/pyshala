"""The editor is served by PyShala: nothing in the page comes from a CDN."""

import re
from pathlib import Path

from pyshala.components.code_editor import MONACO_PATH, LocalMonacoEditor

ASSETS = Path(__file__).resolve().parent.parent / "assets"
VS = ASSETS / MONACO_PATH.strip("/")


def test_editor_loads_from_our_own_server():
    editor = LocalMonacoEditor.create()
    code = "\n".join(editor._get_all_custom_code())
    assert 'loader.config({ paths: { vs: "/monaco/vs" } })' in code
    assert "loader" in str(editor._get_all_imports())


def test_everything_the_python_editor_needs_is_shipped():
    main = (VS / "editor" / "editor.main.js").read_text(encoding="utf-8")
    for name in re.findall(r'"\.\./([\w./-]+)"', re.search(r"\[(.*?)\]", main).group(1)):
        assert (VS / f"{name}.js").is_file(), name
    worker = re.search(r"assets/editor\.worker-[\w-]+\.js", main).group(0)
    assert (VS / worker).is_file()
    languages = (VS / "basic-languages" / "monaco.contribution.js").read_text(encoding="utf-8")
    python = re.search(r"python-[\w-]+", languages).group(0)
    assert (VS / f"{python}.js").is_file()
    assert (VS / "editor" / "editor.main.css").is_file()
    assert (VS / "nls.messages-loader.js").is_file()


def test_monaco_licence_ships_with_it():
    assert "MIT" in (ASSETS / "monaco" / "LICENSE").read_text(encoding="utf-8")
    assert (ASSETS / "monaco" / "ThirdPartyNotices.txt").is_file()
