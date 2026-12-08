"""Import every dependency and report success or the exact error (no -c quoting)."""
import importlib
import importlib.metadata as md
import sys

MODULES = ["relate", "pytest", "hypothesis", "jsonschema", "attrs", "referencing", "rpds", "opsmem"]
failed = 0
for name in MODULES:
    try:
        mod = importlib.import_module(name)
        print(f"IMPORT {name}: OK file={getattr(mod, '__file__', None)}")
    except ModuleNotFoundError as exc:
        print(f"IMPORT {name}: NOT_INSTALLED ({exc})")
    except BaseException as exc:  # ImportError, DLL load failed, Application Control block
        failed += 1
        print(f"IMPORT {name}: FAILED {type(exc).__name__}: {exc}")
for dist in ["relate-db", "pytest", "hypothesis", "jsonschema", "attrs", "referencing", "rpds-py", "opsmem"]:
    try:
        print(f"VERSION {dist}: {md.version(dist)}")
    except md.PackageNotFoundError:
        print(f"VERSION {dist}: not installed")
try:
    import hypothesis
    print(f"hypothesis.__version__: {hypothesis.__version__}")
    print(f"hypothesis 6.155.7 expected: {hypothesis.__version__ == '6.155.7'}")
except ModuleNotFoundError:
    pass
import opsmem
print(f"opsmem.__file__: {opsmem.__file__}")
print(f"PYTHONPATH env empty: {not __import__('os').environ.get('PYTHONPATH')}")
print(f"failed_imports: {failed}")
sys.exit(1 if failed else 0)
