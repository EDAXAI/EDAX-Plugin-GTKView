#!/usr/bin/env python3
"""EDAX launcher for the bundled GTKWave executable."""

import json
import os
import pathlib
import subprocess
import sys


def main() -> int:
    if len(sys.argv) < 2:
        print("EDAX run directory was not provided.", file=sys.stderr)
        return 2

    run_directory = pathlib.Path(sys.argv[-1])
    request_path = run_directory / "request.json"
    try:
        request = json.loads(request_path.read_text(encoding="utf-8"))
        parameters = request.get("parameters", {})
        product = request["product"].lower()
        output_directory = run_directory / "output"
        output_directory.mkdir(parents=True, exist_ok=True)
        waveform_output = output_directory / "waveform.vcd"
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
        print(f"Invalid GTKWave request: {error}", file=sys.stderr)
        return 2

    product_sources = pathlib.Path(__file__).resolve().parent / "src"
    sys.path.insert(0, str(product_sources))
    try:
        if product in {"pcb", "pcbx"}:
            from pcbx.waveform import export
        else:
            raise ValueError(f"Unsupported EDAX product: {product}")
        waveform = pathlib.Path(export(request, str(waveform_output))).expanduser().resolve()
    except (ImportError, KeyError, TypeError, ValueError, OSError) as error:
        print(f"Cannot export waveform through the {product} Python API: {error}", file=sys.stderr)
        return 2

    if not waveform.is_file():
        print(f"Waveform file does not exist: {waveform}", file=sys.stderr)
        return 2

    plugin_home = pathlib.Path(__file__).resolve().parent
    if sys.platform == "darwin":
        executable = plugin_home / "bin" / "GTKWave.app" / "Contents" / "MacOS" / "gtkwave"
    elif os.name == "nt":
        executable = plugin_home / "bin" / "gtkwave.exe"
    else:
        executable = plugin_home / "bin" / "gtkwave"

    if not executable.is_file():
        print(f"Bundled GTKWave executable is missing: {executable}", file=sys.stderr)
        return 127

    environment = os.environ.copy()
    library_directory = plugin_home / "lib"
    environment["PATH"] = str(plugin_home / "bin") + os.pathsep + str(library_directory) + os.pathsep + environment.get("PATH", "")
    if sys.platform == "darwin":
        environment["DYLD_LIBRARY_PATH"] = str(library_directory) + os.pathsep + environment.get("DYLD_LIBRARY_PATH", "")
    else:
        environment["LD_LIBRARY_PATH"] = str(library_directory) + os.pathsep + environment.get("LD_LIBRARY_PATH", "")
    data_directory = plugin_home / "share"
    if data_directory.is_dir():
        environment["XDG_DATA_DIRS"] = str(data_directory) + os.pathsep + environment.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
    gtk_directory = plugin_home / "lib" / "gtk-3.0"
    pixbuf_directory = plugin_home / "lib" / "gdk-pixbuf-2.0"
    gio_directory = plugin_home / "lib" / "gio" / "modules"
    if gtk_directory.is_dir():
        environment["GTK_PATH"] = str(gtk_directory)
    if pixbuf_directory.is_dir():
        environment["GDK_PIXBUF_MODULEDIR"] = str(pixbuf_directory)
    if gio_directory.is_dir():
        environment["GIO_MODULE_DIR"] = str(gio_directory)

    try:
        result = subprocess.run([str(executable), str(waveform)], cwd=plugin_home, env=environment, check=False)
    except OSError as error:
        print(f"Cannot start GTKWave: {error}", file=sys.stderr)
        return 127

    (run_directory / "result.json").write_text(
        json.dumps({"exit_code": result.returncode, "waveform_path": str(waveform)}, indent=2),
        encoding="utf-8",
    )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
