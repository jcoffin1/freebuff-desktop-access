"""Tests for the NVDA-independent classification and outline helpers."""

from pathlib import Path
import sys
import unittest

PLUGIN_DIR = Path(__file__).resolve().parents[1] / "globalPlugins" / "freebuffDesktopAccess"
sys.path.insert(0, str(PLUGIN_DIR))

import core


class StatusTests(unittest.TestCase):

	def testWorkingTimer(self):
		self.assertEqual(core.elapsedSeconds("Working for 1m 2s"), 62)
		self.assertEqual(core.elapsedSeconds("Working for 2h 3m 4s"), 7384)
		self.assertIsNone(core.elapsedSeconds("Working"))

	def testFormatElapsed(self):
		self.assertEqual(core.formatElapsedDuration(62), "1 minute 2 seconds")
		self.assertEqual(core.formatElapsedDuration(0), "0 seconds")

	def testStatusCategory(self):
		self.assertEqual(core.statusCategory("Working"), "working")
		self.assertEqual(core.statusCategory("Thinking"), "thinking")
		self.assertEqual(core.statusCategory("Response complete"), "completion")
		self.assertEqual(core.statusCategory("Response failed"), "failure")
		self.assertEqual(core.statusCategory("Permission required"), "attention")
		self.assertEqual(core.statusCategory("Hello there"), "")

	def testCurrentActivitySummary(self):
		self.assertEqual(core.currentActivitySummary(False), "Freebuff is idle")
		self.assertIn("1 minute", core.currentActivitySummary(True, 60))

	def testSidebarToggleState(self):
		self.assertTrue(core.sidebarToggleState("Collapse left sidebar"))
		self.assertFalse(core.sidebarToggleState("Expand left sidebar"))
		self.assertIsNone(core.sidebarToggleState("Sidebar"))


class UiTextTests(unittest.TestCase):

	def testFiltersChromeButNotProse(self):
		for value in ("Working", " for 1m 2s", "Copy message", "Today 7:24 AM", "Edited 2 files", "1 day streak, 3 of 7 days"):
			self.assertTrue(core.isUiText(value), value)
		for value in ("Here is the answer.", "Run the tests", "All tests passed."):
			self.assertFalse(core.isUiText(value), value)

	def testChatTitle(self):
		self.assertEqual(core.chatTitleFromDocumentName("Freebuff: One free AI for everything"), "")
		self.assertEqual(core.chatTitleFromDocumentName("My chat - Freebuff"), "My chat")

	def testFailureTextIgnoresZeroCounts(self):
		self.assertTrue(core.isFailureText("2 errors"))
		self.assertFalse(core.isFailureText("0 errors"))
		self.assertFalse(core.isFailureText("no failures"))


class BlockTests(unittest.TestCase):

	def testBlockClassification(self):
		self.assertEqual(core.blockKindFromLabel("Run npm test", "run-stretch-toggle"), "command")
		self.assertEqual(core.blockKindFromLabel("Used browser tool", "tool-call"), "tool")
		self.assertEqual(core.blockKindFromLabel("Edited 2 files", "diff-block"), "file")
		self.assertEqual(core.blockKindFromLabel("Searching the web"), "search")
		self.assertEqual(core.blockKindFromLabel("Thinking about the request", "reasoning-row"), "thinking")
		self.assertEqual(core.blockKindFromLabel("Here is the answer."), "message")

	def testHeadingsAndSummary(self):
		self.assertEqual(core.blockHeading("message", "user"), "You")
		self.assertEqual(core.blockHeading("message", "assistant"), "Freebuff")
		self.assertEqual(core.blockHeading("command"), "Command")
		self.assertEqual(core.itemSummary("assistant", "command", "Run npm test"), "Command: Run npm test")

	def testFilterItems(self):
		items = (
			("user", "message", "Hello", object()),
			("assistant", "message", "Answer", object()),
			("assistant", "command", "Run tests", object()),
		)
		self.assertEqual(len(core.filterConversationItems(items, "messages")), 2)
		self.assertEqual(len(core.filterConversationItems(items, "activity")), 1)
		self.assertEqual(len(core.filterConversationItems(items, "all")), 3)

	def testOutlineHeadingsAndEscaping(self):
		items = (
			("user", "message", "Hello <script>", object()),
			("assistant", "message", "Answer", object()),
			("assistant", "command", "Run npm test && echo <ok>", object()),
			("assistant", "tool", "Used browser tool", object()),
		)
		html = core.conversationOutlineHtml("My chat", items)
		self.assertIn("<h1>My chat</h1>", html)
		self.assertIn("<h2>Message 1, You</h2>", html)
		self.assertIn("<h2>Message 2, Freebuff</h2>", html)
		self.assertIn("<h3>Activity 1, Command</h3>", html)
		self.assertIn("<h3>Activity 2, Tool use</h3>", html)
		self.assertIn("Hello &lt;script&gt;", html)
		self.assertIn("Run npm test &amp;&amp; echo &lt;ok&gt;", html)
		self.assertNotIn("<script>", html)

	def testOutlineCounts(self):
		items = (("user", "message", "Hello", object()), ("assistant", "command", "Run", object()))
		html = core.conversationOutlineHtml("Chat", items)
		self.assertIn("1 chat messages and 1 coding actions", html)


class TextTests(unittest.TestCase):

	def testRedaction(self):
		value = "api_key=sk-123 and C:\\Users\\jcoff\\Documents\\x token: abc"
		redacted = core.redactSensitive(value)
		self.assertNotIn("sk-123", redacted)
		self.assertNotIn("jcoff", redacted)
		self.assertNotIn("abc", redacted)

	def testTruncate(self):
		self.assertEqual(core.truncateText("short", 20), "short")
		self.assertTrue(core.truncateText("a long message that must be cut", 10).endswith("\u2026"))

	def testSoundKeys(self):
		self.assertEqual(core.soundKey("completion"), "completion")
		self.assertEqual(core.soundKey("completion", "failed"), "failure")
		self.assertEqual(core.soundKey("unknown"), "other")
		self.assertEqual(core.tonePattern("thinking")[0][0], 392)

	def testDuplicateSuppression(self):
		self.assertTrue(core.shouldSuppressDuplicate("Working", "Working", 0.2))
		self.assertFalse(core.shouldSuppressDuplicate("Working", "Idle", 0.2))
		self.assertFalse(core.shouldSuppressDuplicate("Working", "Working", 2.0))


if __name__ == "__main__":
	unittest.main()
