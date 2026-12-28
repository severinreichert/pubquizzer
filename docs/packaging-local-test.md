# Testing the packaged Pubquizzer binaries locally (Linux / CachyOS)

Step-by-step guide to build the PyInstaller bundles from a checkout, verify
them, and try the first launch on a CachyOS (Arch-based) machine. Everything
below runs on the build machine itself, so the glibc/Qt combination is
always consistent - no compatibility surprises.

The packaged binaries are **windowed** (`console=False`, decision D35): they
have no terminal attached. The `info`/`types` CLI stays available via
`python -m pubquizzer` from the source checkout.

## 0. Prerequisites

```bash
# on CachyOS, python and git are normally present; ensure them with:
sudo pacman -S --needed python git
python --version        # must be 3.11 or newer (D1)
```

A desktop session (X11 or Wayland) is needed for the GUI itself; the
`--version` smoke tests work headless too.

## 1. Set up the environment

```bash
git clone https://github.com/severinreichert/pubquizzer && cd pubquizzer
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[ui,packaging]"
```

This installs PySide6 (UI) and PyInstaller (packaging extra) into the venv.

## 2. Sanity-check the source install

```bash
python -m pubquizzer --version      # e.g. "Pubquizzer 0.1.0"
python -m pubquizzer types          # lists the question types with scorers
pytest                              # full suite, expect all passing
```

If `pytest` complains about Qt, run it headless:
`QT_QPA_PLATFORM=offscreen pytest`.

## 3. Build the onedir bundle (recommended for local use)

```bash
pyinstaller packaging/pubquizzer.spec --distpath dist/onedir --workpath build
```

Takes about a minute. The result is a folder:

```
dist/onedir/pubquizzer/
  pubquizzer          <- the executable
  _internal/          <- bundled Python, Qt and libraries
```

Smoke test (this is exactly what CI runs before a release):

```bash
./dist/onedir/pubquizzer/pubquizzer --version    # expect "Pubquizzer 0.1.0"
```

## 4. First launch (onedir)

```bash
./dist/onedir/pubquizzer/pubquizzer
```

What to expect on a fresh machine:

1. The main window opens on the **library page** (picker) with the pastel
   shell styling from step 6.
2. With no library configured yet it shows *"No library folder selected.
   Choose a folder with 'Library folder…'."* - open the settings/library
   dialog and pick a folder, e.g. `~/pubquiz-library` (create it first).
3. Settings are stored as JSON in `~/.config/pubquizzer/settings.json`
   (honours `XDG_CONFIG_HOME`); delete that file to reset.
4. To see content quickly, copy the bundled example into your library:

   ```bash
   cp -r examples/beispiel-quiz.pubquiz.json examples/assets ~/pubquiz-library/
   ```

   (or use the picker's import action with the example file - import copies
   the JSON *and* the referenced `assets/` folder).
5. From the picker you can double-click a quiz for the read-only detail
   view, use **"Edit…"** for the creator, **"New quiz"** for a fresh template,
   and **"Start quiz…"** to name teams and run the scorer/presenter.

## 5. Build and test the onefile bundle

```bash
PUBQUIZZER_ONEFILE=1 pyinstaller packaging/pubquizzer.spec \
    --distpath dist/onefile --workpath build-onefile
```

Onefile produces a **bare executable file**, not a folder:

```
dist/onefile/pubquizzer          <- single file, no _internal/
./dist/onefile/pubquizzer --version
./dist/onefile/pubquizzer        # first start is slower: it unpacks to /tmp
```

Both layouts ship per release (decision D35); onedir starts faster, onefile
is the portable single file.

## 6. Optional: reproduce the CI AppImage build locally

The release workflow builds an AppImage with linuxdeploy on Linux. You can
run the same steps by hand (this is the fixed version of the CI step - see
`.github/workflows/packaging.yml`):

```bash
mkdir -p AppDir/usr/bin
cp -r dist/onedir/pubquizzer/. AppDir/usr/bin/
cp packaging/linux/pubquizzer.desktop AppDir/

wget https://github.com/linuxdeploy/linuxdeploy/releases/download/continuous/linuxdeploy-x86_64.AppImage
wget https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
chmod +x linuxdeploy-x86_64.AppImage appimagetool-x86_64.AppImage

# CachyOS/Arch ship FUSE 3 only, so use extract-and-run (no libfuse2 needed):
export APPIMAGE_EXTRACT_AND_RUN=1
export LDAI_OUTPUT="pubquizzer-local-x86_64.AppImage"   # deterministic name
PATH="$PWD:$PATH" ./linuxdeploy-x86_64.AppImage --appdir AppDir --output appimage

./pubquizzer-local-x86_64.AppImage --version
./pubquizzer-local-x86_64.AppImage          # first launch like step 4
```

If you prefer running AppImages normally on CachyOS, install FUSE 2 once:
`sudo pacman -S libfuse2` - then `APPIMAGE_EXTRACT_AND_RUN` is not needed.
`AppDir/` and `*.AppImage` are gitignored.

## 7. Clean up

```bash
rm -rf dist build build-onefile AppDir *.AppImage    # all gitignored
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `qt.qpa.plugin: Could not load the Qt platform plugin "xcb"` | Install the X11 client libraries: `sudo pacman -S --needed libxkbcommon-x11 mesa` (CachyOS desktops usually have them already). |
| `Fontconfig error: Cannot load default config file` (warning only) | `sudo pacman -S --needed fontconfig` and re-login; harmless if the GUI renders. |
| AppImage refuses to start with a `libfuse.so.2` error | Run it with `APPIMAGE_EXTRACT_AND_RUN=1` or install `libfuse2` (see step 6). |
| Onefile start feels sluggish | Expected: it unpacks to a temp dir on every start. Use the onedir bundle for daily use. |
| Windowed binary seems to "do nothing" in a terminal | By design (D35): no console output. Check it with `--version`, and use `python -m pubquizzer info/types` from source for CLI output. |
| Build fails after pulling changes | Deactivate and re-create the venv (`rm -rf .venv`, redo step 1); also delete `build/` and `build-onefile/`. |
