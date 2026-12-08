"""Build the Freebuff Desktop Access .nvda-addon package."""

from pathlib import Path
import hashlib
import re
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "manifest.ini"
STAGE = ROOT / "work" / "package"
OUTPUTS = ROOT / "outputs"

PACKAGE_NAME = "freebuff-desktop-access"
PACKAGE_ITEMS = (
	"manifest.ini",
	"readme.md",
	"changelog.md",
	"LICENSE.txt",
	"appModules",
	"globalPlugins",
	"doc",
)


def manifestValue(name):
	text = MANIFEST.read_text(encoding="utf-8")
	match = re.search(rf"^{re.escape(name)}\s*=\s*(.+)$", text, re.MULTILINE)
	if not match:
		raise SystemExit(f"manifest.ini has no {name} value")
	return match.group(1).strip().strip('"')


def ignore(directory, names):
	ignored = []
	for name in names:
		if name in ("__pycache__", ".pytest_cache") or name.endswith((".pyc", ".pyo")):
			ignored.append(name)
	return ignored


def main():
	version = manifestValue("version")
	name = manifestValue("name")
	STAGE.mkdir(parents=True, exist_ok=True)
	package = STAGE / name
	if package.exists():
		shutil.rmtree(package)
	package.mkdir(parents=True)
	for item in PACKAGE_ITEMS:
		source = ROOT / item
		destination = package / item
		if source.is_dir():
			shutil.copytree(source, destination, ignore=ignore)
		elif source.is_file():
			shutil.copy2(source, destination)
		else:
			raise SystemExit(f"missing package item: {item}")
	OUTPUTS.mkdir(exist_ok=True)
	output = OUTPUTS / f"{PACKAGE_NAME}-{version}.nvda-addon"
	if output.exists():
		output.unlink()
	with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
		for path in sorted(package.rglob("*")):
			if path.is_file():
				archive.write(path, path.relative_to(package).as_posix())
	digest = hashlib.sha256(output.read_bytes()).hexdigest()
	digestFile = OUTPUTS / f"{PACKAGE_NAME}-{version}.sha256"
	digestFile.write_text(f"{digest}  {output.name}\n", encoding="utf-8")
	print(f"Built {output}")
	print(f"SHA-256 {digest}")
	print(f"Wrote {digestFile}")


if __name__ == "__main__":
	main()
