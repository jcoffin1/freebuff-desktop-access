"""Tests for Freebuff accessibility-tree traversal using the fake UI tree."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "globalPlugins" / "freebuffDesktopAccess"
sys.path.insert(0, str(PLUGIN_DIR))
sys.path.insert(0, str(ROOT / "tests"))

import fake_ui
import freebuffAdapter as adapter


class TreeTests(unittest.TestCase):

	def setUp(self):
		self.window, self.document = fake_ui.build_freebuff_tree()

	def testDocumentAndTitle(self):
		document = adapter.findDocument(self.window)
		self.assertIs(document, self.document)
		self.assertTrue(adapter.findChatPane(document) is not None)
		self.assertEqual(adapter.chatTitle(document), "Current chat")
		self.assertEqual(adapter.findSidebar(document).name, "Projects and chats")

	def testSidebar(self):
		document = self.document
		self.assertEqual(adapter.chatTitles(document), ("Older chat", "Current chat"))
		self.assertEqual(len(adapter.findChats(document)), 2)
		self.assertEqual(len(adapter.findProjects(document)), 1)
		self.assertEqual(adapter.findFirstProjectButton(document).name, "Codex")
		self.assertEqual(adapter.findSidebarToggle(document).name, "Collapse left sidebar")
		self.assertIs(adapter.sidebarShown(document), True)
		newChat = adapter.findNewChatButton(document)
		self.assertEqual(newChat.name, "New chat")
		self.assertTrue(adapter.activate(newChat))
		self.assertEqual(newChat.actions, 1)
		self.assertEqual(adapter.findSearchButton(document).name, "Search")

	def testModesAndPanels(self):
		self.assertEqual(adapter.selectedMode(self.document), "Code")
		self.assertEqual(adapter.otherModeControl(self.document).name, "Chat")
		self.assertEqual(adapter.findWorkspaceToggle(self.document, "terminal").name, "Toggle terminal")
		self.assertEqual(adapter.findWorkspaceToggle(self.document, "files").name, "Toggle files")
		self.assertEqual(adapter.findWorkspaceToggle(self.document, "rightPanel").name, "Toggle right panel")

	def testComposerAndContext(self):
		composer = adapter.findComposer(self.document)
		self.assertEqual(composer.name, "Message Freebuff")
		self.assertTrue(adapter.focus(composer))
		self.assertTrue(composer.focused)
		self.assertEqual(adapter.attachments(self.document), ("notes.txt",))
		self.assertEqual(
			adapter.composerContext(self.document),
			("Model and reasoning", "Run location: Local"),
		)
		dictation, starting = adapter.findDictationButton(self.document)
		self.assertEqual(dictation.name, "Start dictation")
		self.assertTrue(starting)

	def testBusyAndStatus(self):
		self.assertEqual(adapter.statusText(self.document), "Working")
		self.assertTrue(adapter.isBusy(self.document))
		self.assertEqual(adapter.findStopButton(self.document).name, "Stop response")
		idleWindow, idleDocument = fake_ui.build_freebuff_tree(busy=False)
		self.assertFalse(adapter.isBusy(idleDocument))
		self.assertEqual(adapter.statusText(idleDocument), "")

	def testAttention(self):
		controls = adapter.attentionControls(self.document)
		self.assertEqual(tuple(control.name for control in controls), ("Allow",))


class ConversationTests(unittest.TestCase):

	def setUp(self):
		self.window, self.document = fake_ui.build_freebuff_tree()

	def testMessagesExcludeActivity(self):
		messages = adapter.messages(self.document)
		self.assertEqual(
			messages,
			(
				("user", "Hello"),
				("assistant", "Here is the answer. All tests passed."),
				("user", "Run the tests"),
				("assistant", "Done."),
			),
		)
		self.assertNotIn("Run npm test", " ".join(text for speaker, text in messages))

	def testActivityIsSeparate(self):
		items = adapter.activityItems(self.document)
		self.assertEqual(
			tuple((kind, text) for speaker, kind, text, obj in items),
			(("command", "Run npm test"), ("tool", "Used browser tool")),
		)

	def testConversationOrderAndKinds(self):
		items = [(speaker, kind, text) for speaker, kind, text, obj in adapter.conversationItems(self.document)]
		self.assertEqual(items, [
			("user", "message", "Hello"),
			("assistant", "message", "Here is the answer. All tests passed."),
			("assistant", "command", "Run npm test"),
			("assistant", "tool", "Used browser tool"),
			("user", "message", "Run the tests"),
			("assistant", "message", "Done."),
		])
		self.assertEqual(len(adapter.chatMessageItems(self.document)), 4)

	def testOutlineUsesHeadings(self):
		html = adapter.conversationOutline(self.document)
		self.assertIn("<h2>Message 1, You</h2>", html)
		self.assertIn("<h2>Message 2, Freebuff</h2>", html)
		self.assertIn("<h3>Activity 1, Command</h3>", html)
		self.assertIn("<h3>Activity 2, Tool use</h3>", html)
		self.assertIn("Run npm test", html)
		self.assertNotIn("Run npm test</p>", html)

	def testLatestAssistant(self):
		speaker, text, obj = adapter.latestAssistantMessage(self.document)
		self.assertEqual((speaker, text), ("assistant", "Done."))

	def testDescribe(self):
		facts = adapter.describe(self.document)
		self.assertEqual(facts["title"], "Current chat")
		self.assertEqual(facts["messages"], 4)
		self.assertEqual(facts["turns"], 2)
		self.assertEqual(facts["chats"], 2)
		self.assertEqual(facts["projects"], 1)
		self.assertTrue(facts["busy"])
		self.assertEqual(facts["mode"], "Code")


if __name__ == "__main__":
	unittest.main()
