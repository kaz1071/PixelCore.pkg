# PixelCore.pkg

**One package for the PixelCore projects.**

PixelCore.pkg is the collection and packaging tool for the PixelCore emulator projects. It bundles source code, assets, documentation, and project files into one portable `.pkg` archive.

## Projects

The combined package contains:

- [PixelCore - NES](https://github.com/kaz1071/PixelCore---NES)
- [PixelCore - SNES](https://github.com/kaz1071/PixelCore---SNES)
- [PixelCore - N64](https://github.com/kaz1071/PixelCore---N64)

The archive layout is:

```text
PixelCore.pkg
├── NES/
├── SNES/
├── N64/
└── META/
    └── manifest.json
```

## Build the combined package on GitHub

1. Open the **Actions** tab in this repository.
2. Select **Build PixelCore.pkg**.
3. Choose **Run workflow**.
4. When it finishes, open the workflow run and download the **PixelCore-package** artifact.

The workflow shallow-clones the three emulator repositories, creates the archive, verifies its hashes, and uploads both `PixelCore.pkg` and `PixelCore.pkg.sha256`. It does not copy Git history or include common build folders and game ROM files.

## Build a package locally

Python 3 is required. No third-party Python packages are needed.

From the repository root, run:

```bash
python tools/pixelcore_pkg.py create PixelCore.pkg /path/to/NES /path/to/SNES /path/to/N64
```

The command creates:

- `PixelCore.pkg` — a ZIP-compatible archive containing the project files and an internal manifest.
- `PixelCore.pkg.sha256` — a SHA-256 checksum file for verifying the complete package.

The packager skips common build/cache folders, Git metadata, and common game ROM file extensions. It does not modify or delete your source folders.

## Verify, list, or extract

```bash
python tools/pixelcore_pkg.py verify PixelCore.pkg
python tools/pixelcore_pkg.py list PixelCore.pkg
python tools/pixelcore_pkg.py extract PixelCore.pkg ./PixelCore-extracted
``

Verification checks the external SHA-256 checksum (when the sidecar file is present) and every file hash recorded in the internal manifest.

## Package format

A `.pkg` file is currently a ZIP archive with a PixelCore manifest at `META/manifest.json`. This keeps the format portable and easy to inspect while giving PixelCore its own package extension and integrity metadata.

## Important

- Do not include copyrighted game ROMs, BIOS files, or other files you are not authorized to redistribute.
- SHA-256 verifies file integrity; it does not encrypt the package or prove who created it.
- Build output is intentionally excluded. Users should build each emulator from its included source and documented dependencies.

## License

See [LICENSE](LICENSE).
