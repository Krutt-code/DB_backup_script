"""
PyInstaller hook for `fake_http_header`.

`playwright_stealth` depends on `fake_http_header` and loads resources via
`importlib.resources` from the `fake_http_header.data` subpackage.

Without this hook PyInstaller may miss that subpackage/data, resulting in:
    ModuleNotFoundError: No module named 'fake_http_header.data'
"""

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

# Include all submodules (e.g. fake_http_header.data) and any packaged resources.
hiddenimports = collect_submodules("fake_http_header")
datas = collect_data_files("fake_http_header")
