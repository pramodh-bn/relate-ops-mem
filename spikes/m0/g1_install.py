"""G1: record interpreter, package, import and a trivial persistent round trip."""
import json, platform, sys
from importlib import metadata

import relate

info = {
    "python": sys.version, "executable": sys.executable, "platform": platform.platform(),
    "package": "relate-db", "dist_version": metadata.version("relate-db"),
    "import_name": "relate", "relate.__version__": relate.__version__, "module_file": relate.__file__,
}
db = relate.connect(":memory:")
info["smoke_query"] = db.execute("RETURN 1 + 2 AS sum").single()["sum"]
db.close()
print(json.dumps(info, indent=2))
assert info["dist_version"] == info["relate.__version__"] == "1.5.0" and info["smoke_query"] == 3
print("G1 OK")
