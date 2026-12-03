#!/usr/bin/env python3
"""Create, inspect, verify, and extract PixelCore .pkg archives."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys
import zipfile

FORMAT_NAME = "PixelCore Package"
FORMAT_VERSION = 1
MANIFEST_PATH = "META/manifest.json"

IGNORED_DIRS = {
    ".git", "__pycache__", ".cache", ".venv", "venv", "node_modules",
    "CMakeFiles", "Testing",
}
IGNORED_DIR_PREFIXES = ("build-", "cmake-build-")
IGNORED_SUFFIXES = {
    ".o", ".obj", ".a", ".lib", ".so", ".dylib", ".dll", ".exe",
    ".pdb", ".ilk", ".pyc", ".pyo", ".tmp", ".swp",
}
# Game images are not source code and should not accidentally be redistributed.
IGNORED_GAME_EXTENSIONS = {
    ".nes", ".sfc", ".smc", ".z64", ".n64", ".v64",
    ".gb", ".gbc", ".gba", ".nds", ".iso", ".cue", ".chd",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def should_skip(relative_path: Path) -> bool:
    if any(part in IGNORED_DIRS for part in relative_path.parts[:-1]):
        return True
    if any(
        part.startswith(prefix)
        for part in relative_path.parts[:-1]
        for prefix in IGNORED_DIR_PREFIXES
    ):
        return True
    name = relative_path.name
    suffix = relative_path.suffix.lower()
    if name in {"CMakeCache.txt", "cmake_install.cmake", "compile_commands.json"}:
        return True
    if suffix in IGNORED_SUFFIXES or suffix in IGNORED_GAME_EXTENSIONS:
        return True
    if name.endswith("~") or name.startswith(".DS_Store"):
        return True
    return False


def collect_files(sources: list[Path], output: Path) -> list[tuple[str, Path]]:
    collected: list[tuple[str, Path]] = []
    seen: set[str] = set()
    output_resolved = output.resolve()
    sidecar_resolved = Path(str(output) + ".sha256").resolve()

    for source in sources:
        if not source.exists() or not source.is_dir():
            raise ValueError(f"Source directory does not exist: {source}")

        root_name = source.name
        for path in sorted(source.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            relative = path.relative_to(source)
            if should_skip(relative):
                continue
            if path.resolve() in {output_resolved, sidecar_resolved}:
                continue

            archive_name = (PurePosixPath(root_name) / PurePosixPath(*relative.parts)).as_posix()
            if archive_name == MANIFEST_PATH or archive_name.startswith("META/"):
                raise ValueError(
                    f"Source contains reserved package metadata path: {archive_name}"
                )
            if archive_name in seen:
                raise ValueError(f"Two source folders would create the same path: {archive_name}")
            seen.add(archive_name)
            collected.append((archive_name, path))

    return sorted(collected, key=lambda item: item[0])


def write_zip_entry(archive: zipfile.ZipFile, name: str, data: bytes) -> None:
    info = zipfile.ZipInfo(name)
    info.date_time = (1980, 1, 1, 0, 0, 0)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data)


def create_package(output: Path, sources: list[Path]) -> None:
    files = collect_files(sources, output)
    manifest_files = []

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w") as archive:
        for archive_name, source_path in files:
            data = source_path.read_bytes()
            write_zip_entry(archive, archive_name, data)
            manifest_files.append({
                "path": archive_name,
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            })

        manifest = {
            "format": FORMAT_NAME,
            "format_version": FORMAT_VERSION,
            "hash_algorithm": "SHA-256",
            "file_count": len(manifest_files),
            "files": manifest_files,
        }
        manifest_bytes = (
            json.dumps(manifest, indent=2, sort_keys=True) + "\n"
        ).encode("utf-8")
        write_zip_entry(archive, MANIFEST_PATH, manifest_bytes)

    digest = sha256_file(output)
    sidecar = Path(str(output) + ".sha256")
    sidecar.write_text(f"{digest}  {output.name}\n", encoding="utf-8")
    print(f"Created: {output}")
    print(f"Files:   {len(manifest_files)}")
    print(f"SHA-256: {digest}")
    print(f"Hash:    {sidecar}")


def load_manifest(archive: zipfile.ZipFile) -> dict:
    try:
        manifest = json.loads(archive.read(MANIFEST_PATH).decode("utf-8"))
    except KeyError as exc:
        raise ValueError("Package is missing META/manifest.json") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Package manifest is not valid UTF-8 JSON") from exc

    if manifest.get("format") != FORMAT_NAME:
        raise ValueError("This is not a recognized PixelCore package")
    if manifest.get("format_version") != FORMAT_VERSION:
        raise ValueError(
            f"Unsupported package format version: {manifest.get('format_version')}"
        )
    if manifest.get("hash_algorithm") != "SHA-256":
        raise ValueError("Unsupported manifest hash algorithm")
    if not isinstance(manifest.get("files"), list):
        raise ValueError("Package manifest has no valid file list")
    return manifest


def verify_package(package: Path) -> bool:
    sidecar = Path(str(package) + ".sha256")
    if sidecar.exists():
        expected = sidecar.read_text(encoding="utf-8").strip().split()[0]
        actual = sha256_file(package)
        if expected.lower() != actual.lower():
            raise ValueError("Package SHA-256 does not match its .sha256 file")
        print("External SHA-256: OK")
    else:
        print("External SHA-256: no sidecar file found (skipped)")

    with zipfile.ZipFile(package, "r") as archive:
        bad_entry = archive.testzip()
        if bad_entry:
            raise ValueError(f"ZIP integrity check failed at: {bad_entry}")

        manifest = load_manifest(archive)
        checked = 0
        for entry in manifest["files"]:
            name = entry.get("path")
            if not isinstance(name, str):
                raise ValueError("Manifest contains an invalid file path")
            try:
                data = archive.read(name)
            except KeyError as exc:
                raise ValueError(f"Package is missing listed file: {name}") from exc

            actual_hash = hashlib.sha256(data).hexdigest()
            if actual_hash != entry.get("sha256"):
                raise ValueError(f"SHA-256 mismatch: {name}")
            if len(data) != entry.get("size"):
                raise ValueError(f"File size mismatch: {name}")
            checked += 1

        print(f"Internal manifest: OK ({checked} files checked)")
    print(f"Verified: {package}")
    return True


def list_package(package: Path) -> None:
    with zipfile.ZipFile(package, "r") as archive:
        manifest = load_manifest(archive)
        for entry in manifest["files"]:
            print(f'{entry["path"]}  ({entry["size"]} bytes)')
        print(f'\n{manifest["file_count"]} files total')


def safe_extract(package: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()

    with zipfile.ZipFile(package, "r") as archive:
        manifest = load_manifest(archive)
        for entry in manifest["files"]:
            name = entry.get("path")
            if not isinstance(name, str):
                raise ValueError("Manifest contains an invalid file path")
            relative = PurePosixPath(name)
            if relative.is_absolute() or ".." in relative.parts or "\\" in name:
                raise ValueError(f"Unsafe path in package manifest: {name}")

            target = (root / Path(*relative.parts)).resolve()
            if os.path.commonpath((str(root), str(target))) != str(root):
                raise ValueError(f"Extraction path escapes destination: {name}")

            data = archive.read(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)

    print(f"Extracted {len(manifest['files'])} files to: {destination}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create and verify PixelCore .pkg archives."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_parser = subparsers.add_parser("create", help="Create a .pkg archive")
    create_parser.add_argument("output", type=Path, help="Output .pkg file")
    create_parser.add_argument("sources", nargs="+", type=Path, help="Project folders")

    verify_parser = subparsers.add_parser("verify", help="Verify package hashes")
    verify_parser.add_argument("package", type=Path)

    list_parser = subparsers.add_parser("list", help="List package contents")
    list_parser.add_argument("package", type=Path)

    extract_parser = subparsers.add_parser("extract", help="Safely extract a package")
    extract_parser.add_argument("package", type=Path)
    extract_parser.add_argument("destination", type=Path)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.command == "create":
            create_package(args.output, args.sources)
        elif args.command == "verify":
            verify_package(args.package)
        elif args.command == "list":
            list_package(args.package)
        elif args.command == "extract":
            verify_package(args.package)
            safe_extract(args.package, args.destination)
        return 0
    except (OSError, ValueError, zipfile.BadZipFile, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
