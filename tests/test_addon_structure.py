"""Static checks on the add-on package, scripts, gestures and documents."""

from pathlib import Path
import ast
import re
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
APP_MODULE = ROOT / "appModules" / "freebuff.py"
PLUGIN = ROOT / "globalPlugins" / "freebuffDesktopAccess" / "__init__.py"
MANIFEST = ROOT / "manifest.ini"


def manifestValues():
	return dict(re.findall(r"^(\w+)\s*=\s*(.+)$", MANIFEST.read_text(encoding="utf-8"), re.MULTILINE))


def appModuleClass():
	tree = ast.parse(APP_MODULE.read_text(encoding="utf-8"))
	for node in tree.body:
		if isinstance(node, ast.ClassDef) and node.name == "AppModule":
			return node
	raise AssertionError("AppModule class not found")


class ManifestTests(unittest.TestCase):

	def testRequiredFields(self):
		values = manifestValues()
		for name in (
			"name", "summary", "description", "author", "url", "docFileName", "version",
			"minimumNVDAVersion", "lastTestedNVDAVersion",
		):
			self.assertTrue(values.get(name), name)
		self.assertEqual(values["name"], "freebuffDesktopAccess")
		self.assertEqual(values["version"], "2026.1.1")
		self.assertEqual(values["lastTestedNVDAVersion"], "2026.3.2")

	def testDocumentsExist(self):
		self.assertTrue((ROOT / "readme.md").is_file())
		self.assertTrue((ROOT / "doc" / "en" / "readme.md").is_file())
		self.assertTrue((ROOT / "changelog.md").is_file())


class ScriptTests(unittest.TestCase):

	def testGesturesPointToScripts(self):
		cls = appModuleClass()
		gestures = {}
		scripts = set()
		for node in cls.body:
			if isinstance(node, ast.FunctionDef) and node.name.startswith("script_"):
				scripts.add(node.name)
			if isinstance(node, ast.Assign):
				for target in node.targets:
					if isinstance(target, ast.Name) and target.id == "__gestures":
						gestures = ast.literal_eval(node.value)
		self.assertTrue(gestures)
		scriptNames = {name[len("script_"):] for name in scripts}
		missing = set(gestures.values()) - scriptNames
		self.assertFalse(missing, missing)
		self.assertEqual(len(gestures), len(set(gestures)), "duplicate gesture bindings")

	def testEveryScriptHasDecorator(self):
		cls = appModuleClass()
		for node in cls.body:
			if isinstance(node, ast.FunctionDef) and node.name.startswith("script_"):
				names = []
				for decorator in node.decorator_list:
					if isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Name):
						names.append(decorator.func.id)
					elif isinstance(decorator, ast.Name):
						names.append(decorator.id)
				self.assertIn("script", names, node.name)

	def testSettingsKeysExist(self):
		source = APP_MODULE.read_text(encoding="utf-8")
		pluginSource = PLUGIN.read_text(encoding="utf-8")
		used = set(re.findall(r'conf\["(\w+)"\]', source))
		self.assertTrue(used)
		for key in used:
			self.assertIn(f'"{key}":', pluginSource, key)


class PackageTests(unittest.TestCase):

	def testBuiltPackage(self):
		version = manifestValues()["version"]
		package = ROOT / "outputs" / f"freebuff-desktop-access-{version}.nvda-addon"
		if not package.is_file():
			self.skipTest("package has not been built")
		with zipfile.ZipFile(package) as archive:
			names = set(archive.namelist())
			self.assertIn("manifest.ini", names)
			self.assertIn("appModules/freebuff.py", names)
			self.assertIn("globalPlugins/freebuffDesktopAccess/__init__.py", names)
			self.assertIn("globalPlugins/freebuffDesktopAccess/sounds/normal/completion.wav", names)
			self.assertNotIn("__pycache__", " ".join(names))
			manifest = archive.read("manifest.ini").decode("utf-8")
			self.assertIn(f"version = {version}", manifest)


if __name__ == "__main__":
	unittest.main()
