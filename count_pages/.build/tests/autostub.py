"""
Permissive auto-stubs for qt/calibre, so the plugin's GUI modules can be
imported and exercised outside calibre.

Any module under qt/PyQt5/calibre/six/lxml/html5_parser resolves to a fake whose
attributes are fresh subclassable classes. That is enough to import action.py,
config.py and jobs.py for real, which is the only way to catch mistakes that
compile fine but blow up against calibre's actual API.
"""
from __future__ import unicode_literals, division, absolute_import, print_function

import sys, types, builtins


class Fake(object):
    """Can be subclassed, instantiated, called, indexed and attribute-poked."""
    def __init__(self, *a, **kw): pass
    def __call__(self, *a, **kw): return Fake()
    def __getattr__(self, name):
        if name.startswith('__'):
            raise AttributeError(name)
        setattr(self, name, Fake())
        return getattr(self, name)
    def __getitem__(self, k): return Fake()
    def __setitem__(self, k, v): pass
    def __iter__(self): return iter(())
    def __bool__(self): return True
    def get(self, k, default=None): return default


class FakeModule(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith('__'):
            raise AttributeError(name)
        value = type(str(name), (Fake,), {})
        setattr(self, name, value)
        return value


STUB_ROOTS = ('qt', 'PyQt5', 'calibre', 'six', 'lxml', 'html5_parser')


class _Finder(object):
    def find_module(self, fullname, path=None):
        root = fullname.split('.')[0]
        if root in STUB_ROOTS and not fullname.startswith('calibre_plugins'):
            return self
        return None

    def load_module(self, fullname):
        if fullname in sys.modules:
            return sys.modules[fullname]
        module = FakeModule(fullname)
        module.__path__ = []
        module.__loader__ = self
        sys.modules[fullname] = module
        return module


def install():
    sys.meta_path.append(_Finder())
    # calibre injects these as builtins for plugins.
    builtins._ = lambda s: s
    builtins.load_translations = lambda: None
    # A handful of stubbed names are compared as data rather than used as classes.
    import calibre.constants
    calibre.constants.numeric_version = (7, 6, 0)
    import qt.core
    qt.core.QToolButton.MenuButtonPopup = 2
