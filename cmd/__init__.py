"""
Пакет cmd точки входа приложения.
Для совместимости со стандартной библиотекой Python (pdb/cmd)
импортирует символы из стандартного модуля cmd.
"""
import importlib.util
import os
import sys

# Если сторонние библиотеки (например, pdb/pytest) пытаются импортировать 'cmd'
for _p in sys.path:
    if _p and os.path.abspath(_p) != os.path.abspath(os.path.dirname(os.path.dirname(__file__))):
        _candidate = os.path.join(_p, "cmd.py")
        if os.path.isfile(_candidate):
            try:
                _spec = importlib.util.spec_from_file_location("_stdlib_cmd", _candidate)
                if _spec and _spec.loader:
                    _mod = importlib.util.module_from_spec(_spec)
                    _spec.loader.exec_module(_mod)
                    for _attr in dir(_mod):
                        if not _attr.startswith("__"):
                            globals()[_attr] = getattr(_mod, _attr)
                    break
            except Exception:
                pass
