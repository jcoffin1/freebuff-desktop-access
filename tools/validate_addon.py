"""Validate the Freebuff Desktop Access source tree and built package."""

from pathlib import Path
import py_compile
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "manifest.ini"
REQUIRED = (
	"name", "summary", "description", "author", "url", "docFileName", "version",
	"minimumNVDAVersion", "lastTestedNVDAVersion",
)
SOURCE_DIRS = ("appModules", "globalPlugins", "tests", "tools")

failures = []


def checkSource():
	for folder in SOURCE_DIRS:
		for path in (ROOT / folder).rglob("*.py"):
			try:
				py_compile.compile(str(path), doraise=True)
			except py_compile.PyCompileError as error:
				failures.append(f"compile: {path.relative_to(ROOT)}: {error}")
	for document in (ROOT / "readme.md", ROOT / "doc" / "en" / "readme.md", ROOT / "changelog.md"):
		if not document.is_file() or not document.read_text(encoding="utf-8").strip():
			failures.append(f"missing or empty document: {document.relative_to(ROOT)}")


def checkManifest():
	text = MANIFEST.read_text(encoding="utf-8")
	values = dict(re.findall(r"^(\w+)\s*=\s*(.+)$", text, re.MULTILINE))
	for name in REQUIRED:
		if not values.get(name):
			failures.append(f"manifest.ini missing {name}")
	if values.get("name") != "freebuffDesktopAccess":
		failures.append("manifest name must be freebuffDesktopAccess")
	if not re.search(r"^version\s*=\s*\d{4}\.\d+\.\d+$", text, re.MULTILINE):
		failures.append("manifest version must use YYYY.release.patch")
	return values


def checkPackage(version):
	package = ROOT / "outputs" / f"freebuff-desktop-access-{version}.nvda-addon"
	if not package.is_file():
		return None
	with zipfile.ZipFile(package) as archive:
		names = archive.namelist()
		if "manifest.ini" not in names:
			failures.append("package has no root manifest.ini")
		if not any(name.startswith("globalPlugins/freebuffDesktopAccess/") for name in names):
			failures.append("package has no global plugin")
		if "appModules/freebuff.py" not in names:
			failures.append("package has no Freebuff app module")
		if any("__pycache__" in name or name.endswith(".pyc") for name in names):
			failures.append("package contains Python cache files")
		bad = archive.testzip()
		if bad is not None:
			failures.append(f"package corrupt member: {bad}")
	return package


def main():
	checkSource()
	values = checkManifest()
	package = checkPackage(values.get("version", ""))
	if failures:
		for failure in failures:
			print(f"FAIL {failure}")
		return 1
	print(f"OK source and manifest for {values.get('summary', '')} {values.get('version', '')}")
	if package is None:
		print("No package built yet; run build-addon.ps1 to check package contents.")
	else:
		print(f"OK package {package.relative_to(ROOT)}")
	return 0


if __name__ == "__main__":
	sys.exit(main())
