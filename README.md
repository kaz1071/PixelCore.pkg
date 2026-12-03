# PixelCore.pkg

**One package for the PixelCore projects.**

PixelCore.pkg is the collection and packaging tool for the PixelCore emulator projects. It is designed to bundle source code, assets, documentation, and build files into one portable `.pkg` archive.

## Projects

The package layout is:

```text
PixelCore.pkg
├── NES/
├── SNES/
├── N64/
└── META/
    └── manifest.json
```

Add more project folders as PixelCore grows. The packager accepts any number of source directories.

## Create a package

Python 3 is required. No third-party Python packages are needed.

From the repository root, run:

```bash
python tools/pixelcore_pkg.py create PixelCore.pkg NES SNES N64
```

Replace the folder names with the locations of the project folders on your computer. The command creates:

- `PixelCore.pkg` — a ZIP-compatible archive containing the project files and an internal manifest.
- `PixelCore.pkg.sha256` — a SHA-256 checksum file for verifying the complete package.

The packager skips common build/cache folders, Git metadata, and common game ROM file extensions. It does not modify or delete your source folders.

## Verify a package

```bash
python tools/pixelcore_pkg.py verify PixelCore.pkg
```

Verification checks both the external SHA-256 checksum (when the sidecar file is present) and every file hash recorded in the internal manifest.

## List or extract

```bash
python tools/pixelcore_pkg.py list PixelCore.pkg
python tools/pixelcore_pkg.py extract PixelCore.pkg ./PixelCore-extracted
``

## Package format

A `.pkg` file is currently a ZIP archive with a PixelCore manifest at `META/manifest.json`. This keeps the format portable and easy to inspect while giving PixelCore its own package extension and integrity metadata.

## Important

- Do not include copyrighted game ROMs, BIOS files, or other files you are not authorized to redistribute.
- SHA-256 verifies file integrity; it does not encrypt the package or prove who created it.
- Build output is intentionally excluded. Users should build each emulator from its included source and documented dependencies.

## License

See [LICENSE](LICENSE).
