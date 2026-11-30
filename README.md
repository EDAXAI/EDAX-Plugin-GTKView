# EDAX GTKWave Plugin

This repository packages [GTKWave](https://github.com/gtkwave/gtkwave) as an EDAX third-party plugin. The upstream project is pinned as a Git submodule at `thirdparty/gtkwave`.

The release workflow builds the upstream source for Windows x86-64, Linux x86-64/ARM64, and macOS ARM64. Release archives contain the EDAX manifest, launcher, GTKWave executable, and the platform runtime files collected by CI. Users install a built GitHub Release from EDAX Plugin Store; they do not compile GTKWave or install GTK themselves.

GTKWave is distributed under GPL-2.0. The upstream source and license are included in the submodule and release notices. See `THIRD_PARTY_NOTICES.md`.

## Install and use

1. Open **Plugin Store** in EDAX DigitalX and install **GTKWave**.
2. Run the plugin with `waveform_path` set to a VCD, FST, GHW, LXT, LXT2, or VZT file.

The plugin launcher is `run.py`; it starts the platform-specific bundled executable. The plugin uses EDAX's plugin process and request-file contract.

## Build

Initialize the submodule, install GTKWave's documented build prerequisites for your platform, then run `meson setup build`, `meson compile -C build`, and `meson test -C build` in `thirdparty/gtkwave`.

Release builds and platform packages are produced by GitHub Actions when a `v*` tag is pushed.
