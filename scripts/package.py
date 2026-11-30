#!/usr/bin/env python3
"""Create a self-contained EDAX plugin archive from a GTKWave install tree."""

import argparse
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import tarfile
import zipfile


ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(command: list[str]) -> str:
    return subprocess.run(command, check=True, text=True, capture_output=True).stdout


def copy_runtime_library(source: pathlib.Path, destination: pathlib.Path) -> pathlib.Path:
    target = destination / source.name
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    return target


def copy_gtk_runtime_data(prefix: pathlib.Path, package: pathlib.Path) -> None:
    for relative in (
        "share/glib-2.0/schemas",
        "share/gtk-3.0",
        "share/gtk-4.0",
        "share/gdk-pixbuf-2.0",
        "share/icons",
        "share/themes",
        "lib/gtk-3.0",
        "lib/gtk-4.0",
        "lib/gdk-pixbuf-2.0",
        "lib/gio/modules",
    ):
        source = prefix / relative
        if source.is_dir():
            shutil.copytree(source, package / relative, dirs_exist_ok=True, symlinks=True)


def installed_file(install_root: pathlib.Path, relative_path: str) -> pathlib.Path:
    expected = install_root / relative_path
    if expected.is_file():
        return expected
    matches = list(install_root.rglob(pathlib.Path(relative_path).name))
    if len(matches) == 1 and matches[0].is_file():
        return matches[0]
    raise FileNotFoundError(f"Could not find {relative_path} under {install_root}")


def windows_dependencies(binary: pathlib.Path, destination: pathlib.Path) -> None:
    prefix = pathlib.Path(os.environ.get("MSYSTEM_PREFIX", "/ucrt64"))
    queue = [binary]
    visited: set[pathlib.Path] = set()
    while queue:
        current = queue.pop()
        if current in visited:
            continue
        visited.add(current)
        output = run(["ldd", str(current)])
        for match in re.finditer(r"=>\s+(/[A-Za-z0-9_./+-]+\.dll)", output, re.IGNORECASE):
            source = prefix.parent / match.group(1).lstrip("/")
            if source.exists():
                copied = copy_runtime_library(source, destination)
                queue.append(copied)


def linux_dependencies(binary: pathlib.Path, destination: pathlib.Path) -> None:
    system_libraries = ("linux-vdso", "ld-linux", "libc.so", "libm.so", "libpthread.so", "libdl.so", "librt.so")
    queue = [binary]
    visited: set[pathlib.Path] = set()
    while queue:
        current = queue.pop()
        if current in visited:
            continue
        visited.add(current)
        output = run(["ldd", str(current)])
        for match in re.finditer(r"=>\s+(/[^\s]+)", output):
            source = pathlib.Path(match.group(1))
            if source.name.startswith(system_libraries) or not source.exists():
                continue
            copied = copy_runtime_library(source, destination)
            queue.append(copied)


def macos_dependencies(application: pathlib.Path, destination: pathlib.Path) -> None:
    queue = [
        path for path in application.rglob("*")
        if path.is_file() and (os.access(path, os.X_OK) or path.suffix in (".dylib", ".so"))
    ]
    copied: dict[str, pathlib.Path] = {}
    while queue:
        binary = queue.pop()
        try:
            output = run(["otool", "-L", str(binary)])
        except subprocess.CalledProcessError:
            continue
        for line in output.splitlines()[1:]:
            dependency = line.strip().split(" ", 1)[0]
            if not dependency.startswith("/") or dependency.startswith(("/System/", "/usr/lib/")):
                continue
            source = pathlib.Path(dependency)
            if not source.exists():
                continue
            target = copied.get(dependency)
            if target is None:
                target = copy_runtime_library(source, destination)
                copied[dependency] = target
                queue.append(target)
                subprocess.run(["install_name_tool", "-id", f"@rpath/{target.name}", str(target)], check=True)
            subprocess.run(
                ["install_name_tool", "-change", dependency, f"@rpath/{target.name}", str(binary)],
                check=True,
            )
    for binary in [
        path for path in application.rglob("*")
        if path.is_file() and (os.access(path, os.X_OK) or path.suffix in (".dylib", ".so"))
    ]:
        relative_library_path = os.path.relpath(destination, binary.parent)
        subprocess.run(
            ["install_name_tool", "-add_rpath", f"@executable_path/{relative_library_path}", str(binary)],
            check=False,
        )


def create_package(install_root: pathlib.Path, target: str, version: str, output: pathlib.Path) -> pathlib.Path:
    package = output / "EDAX-Plugin-GTKView"
    shutil.rmtree(package, ignore_errors=True)
    (package / "bin").mkdir(parents=True)
    (package / "lib").mkdir()
    (package / "licenses").mkdir()
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    manifest["version"] = version.removeprefix("v")
    (package / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    shutil.copy2(ROOT / "run.py", package / "run.py")
    shutil.copytree(ROOT / "src", package / "src")
    shutil.copy2(ROOT / "thirdparty" / "gtkwave" / "COPYING", package / "licenses" / "GTKWave-COPYING")
    shutil.copy2(ROOT / "THIRD_PARTY_NOTICES.md", package / "licenses" / "THIRD_PARTY_NOTICES.md")

    if target.startswith("windows-"):
        source = installed_file(install_root, "bin/gtkwave.exe")
        executable = package / "bin" / "gtkwave.exe"
        shutil.copy2(source, executable)
        windows_dependencies(executable, package / "bin")
        copy_gtk_runtime_data(pathlib.Path(os.environ.get("MSYSTEM_PREFIX", "/ucrt64")), package)
        for module in (package / "lib").rglob("*.dll"):
            windows_dependencies(module, package / "bin")
    elif target.startswith("linux-"):
        source = installed_file(install_root, "bin/gtkwave")
        executable = package / "bin" / "gtkwave"
        shutil.copy2(source, executable)
        executable.chmod(0o755)
        linux_dependencies(executable, package / "lib")
        copy_gtk_runtime_data(pathlib.Path("/usr"), package)
        architecture = "x86_64-linux-gnu" if platform.machine() in ("x86_64", "AMD64") else "aarch64-linux-gnu"
        for relative in (f"lib/{architecture}/gtk-3.0", f"lib/{architecture}/gtk-4.0", f"lib/{architecture}/gdk-pixbuf-2.0", f"lib/{architecture}/gio/modules"):
            source = pathlib.Path("/usr") / relative
            if source.is_dir():
                shutil.copytree(source, package / relative, dirs_exist_ok=True, symlinks=False)
                for module in (package / relative).rglob("*.so*"):
                    linux_dependencies(module, package / "lib")
        share = install_root / "share"
        if share.exists():
            shutil.copytree(share, package / "share", dirs_exist_ok=True)
    elif target.startswith("macos-"):
        app = install_root / "GTKWave.app"
        if not app.is_dir():
            raise FileNotFoundError(f"macOS bundle missing: {app}")
        shutil.copytree(app, package / "bin" / "GTKWave.app", symlinks=False)
        macos_dependencies(package / "bin" / "GTKWave.app", package / "lib")
        homebrew_prefix = pathlib.Path("/opt/homebrew") if platform.machine() == "arm64" else pathlib.Path("/usr/local")
        copy_gtk_runtime_data(homebrew_prefix, package)
    else:
        raise ValueError(f"Unsupported target: {target}")

    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"gtkwave-{version.removeprefix('v')}-{target}"
    if target.startswith("windows-") or target.startswith("macos-"):
        archive = pathlib.Path(f"{archive}.zip")
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
            for path in package.rglob("*"):
                if path.is_file():
                    bundle.write(path, path.relative_to(package))
    else:
        archive = pathlib.Path(f"{archive}.tar.gz")
        with tarfile.open(archive, "w:gz") as bundle:
            for path in package.rglob("*"):
                if path.is_file():
                    bundle.add(path, arcname=path.relative_to(package))
    return archive


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--install-root", required=True, type=pathlib.Path)
    parser.add_argument("--target", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    args = parser.parse_args()
    print(create_package(args.install_root, args.target, args.version, args.output))


if __name__ == "__main__":
    main()
