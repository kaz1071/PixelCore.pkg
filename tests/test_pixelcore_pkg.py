import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import pixelcore_pkg


class PixelCorePackageTests(unittest.TestCase):
    def test_create_verify_and_extract_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            nes = root / "NES"
            (nes / "core").mkdir(parents=True)
            (nes / "core" / "cpu.cpp").write_text("int main() {}\n", encoding="utf-8")
            (nes / "build").mkdir()
            (nes / "build" / "ignored.o").write_bytes(b"object")
            (nes / "Super Mario.nes").write_bytes(b"game rom")

            package = root / "PixelCore.pkg"
            pixelcore_pkg.create_package(package, [nes])

            self.assertTrue(Path(str(package) + ".sha256").exists())
            with zipfile.ZipFile(package) as archive:
                names = set(archive.namelist())
                self.assertIn("NES/core/cpu.cpp", names)
                self.assertIn(pixelcore_pkg.MANIFEST_PATH, names)
                self.assertNotIn("NES/build/ignored.o", names)
                self.assertNotIn("NES/Super Mario.nes", names)
                manifest = json.loads(archive.read(pixelcore_pkg.MANIFEST_PATH))
                self.assertEqual(manifest["file_count"], 1)

            self.assertTrue(pixelcore_pkg.verify_package(package))
            destination = root / "extracted"
            pixelcore_pkg.safe_extract(package, destination)
            self.assertEqual(
                (destination / "NES/core/cpu.cpp").read_text(encoding="utf-8"),
                "int main() {}\n",
            )

    def test_rejects_tampered_package_contents(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "SNES"
            source.mkdir()
            (source / "memory.cpp").write_text("original", encoding="utf-8")
            package = root / "tampered.pkg"
            pixelcore_pkg.create_package(package, [source])

            rewritten = root / "rewritten.pkg"
            with zipfile.ZipFile(package, "r") as original:
                with zipfile.ZipFile(rewritten, "w") as changed:
                    for item in original.infolist():
                        data = original.read(item.filename)
                        if item.filename == "SNES/memory.cpp":
                            data = b"modified"
                        changed.writestr(item.filename, data)

            Path(str(package) + ".sha256").unlink()
            rewritten.replace(package)
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                pixelcore_pkg.verify_package(package)


if __name__ == "__main__":
    unittest.main()
