# SPDX-License-Identifier: GPL-3.0-only
"""Resolve pinned IDF registry inputs before running CMake. No serial access."""
import argparse
import json
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace
from idf_component_tools.sources.web_service import WebServiceSource, validate_hash_eq_hashdir

ROOT = Path(__file__).resolve().parents[1] / "firmware"


def resolve(aec):
    folder = ROOT / "components"
    source = WebServiceSource(registry_url="https://components.espressif.com")
    packages = json.loads((ROOT / "registry.json").read_text())
    if not aec:
        for name in ("espressif__dl_fft", "espressif__esp-sr"):
            packages.pop(name)
        if (folder / "elias_aec").exists():
            raise SystemExit("AEC already configured. Use a fresh checkout for the base build.")
    for name, pin in packages.items():
        target = folder / ("elias_aec" if name == "espressif__esp-sr" else name)
        if target.exists():
            raise SystemExit(f"{target} exists. Use a fresh checkout for a clean setup.")
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".resolve-") as tmp:
        stage = Path(tmp)
        for name, pin in packages.items():
            pkg = SimpleNamespace(name=name.replace("__", "/"), version=pin["version"],
                                  component_hash=pin["sha256"])
            print("Checking", pkg.name, pkg.version, flush=True)
            path = Path(source.component_cache_path(pkg))
            if not path.is_dir():
                path = stage / ("download-" + name)
                source.download(pkg, str(path))
            validate_hash_eq_hashdir(str(path), pkg.component_hash)
            if name == "espressif__esp-sr":
                dst = stage / "elias_aec"
                shutil.copytree(ROOT/"aec", dst)
                for sub, files in {"include": ["esp_aec.h", "esp_aec_nlp.h"],
                                   "lib": ["libdl_lib.a", "libesp_audio_processor.a"]}.items():
                    (dst/sub).mkdir()
                    for f in files:
                        shutil.copy2(path/sub/"esp32s3"/f, dst/sub/f)
                shutil.copy2(path/"LICENSE", dst/"LICENSE")
            else:
                dst = stage/name
                shutil.copytree(path, dst, ignore=shutil.ignore_patterns(".component_hash", "CHECKSUMS.json"))
                overlay = ROOT/"overrides"/name
                if overlay.exists():
                    for f in overlay.rglob("*"):
                        if f.is_file() and f.name != "LICENSE":
                            dest = dst / f.relative_to(overlay)
                            if not dest.is_file():
                                raise RuntimeError(f"Missing override target {dest.name}")
                            shutil.copyfile(f, dest)
        for name in packages:
            key = "elias_aec" if name == "espressif__esp-sr" else name
            (stage/key).rename(folder/key)
    print("Dependencies prepared. AEC:", aec)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--aec", action="store_true", help="Use Espressif ESP-SR for a local ESP32-S3 build")
    resolve(parser.parse_args().aec)
