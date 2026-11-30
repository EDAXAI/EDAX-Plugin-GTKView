# EDAX GTKWave Plugin

This repository packages [GTKWave](https://github.com/gtkwave/gtkwave) as an EDAX third-party plugin. The upstream project is pinned as a Git submodule at `thirdparty/gtkwave`.

The release workflow builds the upstream source for Windows x86-64, Linux x86-64/ARM64, and macOS ARM64. Release archives contain the EDAX manifest, launcher, GTKWave executable, and the platform runtime files collected by CI. Users install a built GitHub Release from EDAX Plugin Store; they do not compile GTKWave or install GTK themselves.

GTKWave is distributed under GPL-2.0. The upstream source and license are included in the submodule and release notices. See `THIRD_PARTY_NOTICES.md`.

## Install and use

The manifest currently lists PCBX (`pcb`) as the supported product. `run.py` dispatches to the PCBX source module under `src/pcbx/`, which calls the public `edax.pcb` Python API directly.

- PCBX: calls `application.schematic.export_vcd(path, history_index=...)`. Supply `ipc_port`; `history_index` selects the project's simulation history entry and defaults to `-1` (the latest entry).

GTKWave opens the generated VCD using the platform-specific executable bundled with the plugin. Users do not need to install GTK or GTKWave separately.

AnalogX and DigitalX integration will be added when their simulation history and public Python APIs are available.

## Build

Initialize the submodule, install GTKWave's documented build prerequisites for your platform, then run `meson setup build`, `meson compile -C build`, and `meson test -C build` in `thirdparty/gtkwave`.

Release builds and platform packages are produced by GitHub Actions when a `v*` tag is pushed.
