#!/usr/bin/env python3
"""Unpack T3 Code's bundled server code from app.asar so it can be searched.

  extract_server.py "/opt/T3 Code (Beta)/resources/app.asar" OUT_DIR
"""
import json
import os
import struct
import sys

archive, out = sys.argv[1:3]
with open(archive, "rb") as f:
    sizes = struct.unpack("<4I", f.read(16))
    header = json.loads(f.read(sizes[3]))
    base = 8 + sizes[1]

    def walk(folder, prefix):
        for name, entry in folder["files"].items():
            path = f"{prefix}/{name}"
            if "files" in entry:
                walk(entry, path)
            elif (path.startswith("/apps/server/dist/") and "/client/" not in path
                  and path.endswith((".mjs", ".js")) and ".." not in path and not entry.get("unpacked")):
                f.seek(base + int(entry["offset"]))
                os.makedirs(os.path.dirname(out + path), exist_ok=True)
                with open(out + path, "wb") as target:
                    target.write(f.read(entry["size"]))

    walk(header, "")
print(f"{out}/apps/server/dist")
