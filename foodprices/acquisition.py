"""Fetch the source files once, then run from the checked local snapshot."""
import gzip
import hashlib
import json
import logging
import shutil
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd

from .validation import validate_markets, validate_prices

log = logging.getLogger(__name__)

_HDX = "https://data.humdata.org/dataset"
_WFP = f"{_HDX}/ea251823-8694-47b4-82d0-7d27f00e8aba/resource"
SOURCES = {
    "prices": ("wfp_food_prices_phl.csv.gz",
               f"{_WFP}/9a842d72-0d7d-4922-ad0e-eb8106c1ab0e/download/wfp_food_prices_phl.csv"),
    "markets": ("wfp_markets_phl.csv",
                f"{_WFP}/a87d0698-ee0b-40c8-96c3-d1ec4616d7bf/download/wfp_markets_phl.csv"),
    "admin": ("phl_admin_boundaries.xlsx",
              f"{_HDX}/caf116df-f984-4deb-85ca-41b349d3f313/resource/"
              "159ffd3d-679f-431c-812f-b6d6f957045e/download/phl_admin_boundaries.xlsx"),
    "shapes": ("phl_adm1_simplified.geojson",
               "https://www.geoboundaries.org/data/snapshots/"
               "1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/"
               "gbOpen/PHL/ADM1/geoBoundaries-PHL-ADM1_simplified.geojson"),
}


def _check(key, path):
    """Refuse a download that is not the kind of file expected, e.g. a maintenance web page."""
    compression = "gzip" if path.suffix == ".gz" else None
    if key == "prices":
        validate_prices(pd.read_csv(path, compression=compression))
    elif key == "markets":
        validate_markets(pd.read_csv(path))
    elif key == "admin":
        if not zipfile.is_zipfile(path):
            raise ValueError(f"{path.name} is not an Excel workbook")
    elif "features" not in json.loads(path.read_text(encoding="utf-8")):
        raise ValueError(f"{path.name} is not a GeoJSON feature collection")


def sha256(path):
    """SHA-256 fingerprint of a file, as hex text."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _download(key, url, target):
    """Download beside the target and replace it only after the new file passes its check."""
    part = target.with_name("part-" + target.name)
    request = urllib.request.Request(url, headers={"User-Agent": "food-price-pipeline"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            body = response.read()
        if not body:
            raise ValueError(f"empty download for {target.name}")
        # mtime=0 keeps the gzip bytes, and so the checksum, stable for the same content
        part.write_bytes(gzip.compress(body, mtime=0) if target.suffix == ".gz" else body)
        _check(key, part)
        shutil.move(part, target)
    finally:
        part.unlink(missing_ok=True)


def acquire(raw_dir, refresh=False, only=None):
    """Return {key: path}. Cached files must match data/raw/manifest.json."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = raw_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    paths = {}
    for key in only or SOURCES:
        name, url = SOURCES[key]
        target = raw_dir / name
        if refresh or not target.exists():
            try:
                _download(key, url, target)
            except OSError as error:
                if not target.exists():
                    raise RuntimeError(f"cannot download {name} and no cached copy: {error}") from error
                log.warning("refresh of %s failed (%s); using the cached snapshot", name, error)
            else:
                manifest[name] = {"url": url, "sha256": sha256(target),
                                  "bytes": target.stat().st_size, "retrieved": date.today().isoformat()}
                manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
                log.info("downloaded %s", name)
        if manifest.get(name, {}).get("sha256") != sha256(target):
            raise ValueError(f"{name} does not match manifest.json; delete it or run with --refresh")
        log.info("checksum ok: %s", name)
        paths[key] = target
    return paths
