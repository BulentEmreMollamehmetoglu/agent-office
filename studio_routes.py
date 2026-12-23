"""Fixed local module allowlist. No runtime CDN, file browsing or package endpoint."""
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import FileResponse


def mount_studio(app):
    base = Path(__file__).resolve().parent
    three = base / "node_modules" / "three"
    files = {
        "studio.js": base / "studio.js",
        "office.css": base / "office.css",
        "three.module.min.js": three / "build/three.module.min.js",
        "three.core.min.js": three / "build/three.core.min.js",
        "controls/OrbitControls.js": three / "examples/jsm/controls/OrbitControls.js",
        "geometries/RoundedBoxGeometry.js": three / "examples/jsm/geometries/RoundedBoxGeometry.js",
    }

    @app.get("/studio/{module:path}")
    async def resource(module: str):
        file = files.get(module)
        if file is None or not file.is_file():
            raise HTTPException(404,"Studio module unavailable.")
        return FileResponse(file, media_type="text/css" if module.endswith(".css") else "text/javascript")
