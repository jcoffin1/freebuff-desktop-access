"""Import and instantiate the add-on with NVDA modules stubbed."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import fake_ui
import nvda_stubs


class ImportTests(unittest.TestCase):

	def tearDown(self):
		for name in (
			"appModules", "appModules.freebuff", "globalPlugins",
			"globalPlugins.freebuffDesktopAccess",
			"globalPlugins.freebuffDesktopAccess.chatHistoryDialog",
			"globalPlugins.freebuffDesktopAccess.messageListDialog",
			"globalPlugins.freebuffDesktopAccess.soundOutput",
			"globalPlugins.freebuffDesktopAccess.core",
			"globalPlugins.freebuffDesktopAccess.freebuffAdapter",
		):
			sys.modules.pop(name, None)

	def testPluginAndAppModuleLoad(self):
		created = nvda_stubs.install()
		try:
			import globalPlugins.freebuffDesktopAccess as pluginPackage
			import appModules.freebuff as appModule

			plugin = pluginPackage.GlobalPlugin()
			self.assertIs(pluginPackage.getPlugin(), plugin)
			self.assertIn(pluginPackage.FreebuffDesktopAccessSettingsPanel, pluginPackage.NVDASettingsDialog.categoryClasses)

			app = appModule.AppModule()
			self.assertEqual(app.processID, 4242)
			gestures = getattr(appModule.AppModule, "_AppModule__gestures")
			self.assertIn("readMostRecentMessage", gestures.values())
			self.assertIn("openConversationOutline", gestures.values())

			window, document = fake_ui.build_freebuff_tree()
			window.processID = 4242
			import api
			api.getForegroundObject = lambda: window
			app._inspect()
			self.assertEqual(app._lastTitle, "Current chat")
			self.assertTrue(app._lastBusy)

			idleWindow, idleDocument = fake_ui.build_freebuff_tree(busy=False)
			idleWindow.processID = 4242
			api.getForegroundObject = lambda: idleWindow
			app._inspect()
			self.assertFalse(app._lastBusy)

			app.script_repeatStatus(None)
			app.script_openConversationOutline(None)
			app.script_readMostRecentMessage(None)
			app.script_showDiagnostics(None)
			app.script_showCommands(None)
			app.terminate()
			plugin.terminate()
		finally:
			nvda_stubs.uninstall(created)


if __name__ == "__main__":
	unittest.main()
