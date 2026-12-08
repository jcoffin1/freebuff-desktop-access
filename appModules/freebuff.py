"""Application-scoped commands and status tracking for Freebuff Desktop."""

import html
import time

import addonHandler
import api
import appModuleHandler
import gui
import ui
import wx
from logHandler import log
from scriptHandler import script

from globalPlugins.freebuffDesktopAccess import freebuffAdapter as adapter
from globalPlugins.freebuffDesktopAccess import getPlugin
from globalPlugins.freebuffDesktopAccess.chatHistoryDialog import ChatHistoryDialog
from globalPlugins.freebuffDesktopAccess.core import (
	ADDON_VERSION, CHAT_KIND, blockHeading, conversationOutlineHtml, copyTextForMessage, elapsedSeconds,
	formatElapsedDuration, isFailureText, normalize, redactSensitive, speakerLabel, statusLine,
)
from globalPlugins.freebuffDesktopAccess.messageListDialog import MessageListDialog

addonHandler.initTranslation()


COMMAND_HELP = (
	("NVDA+Shift+C", "Announce the current chat title"),
	("NVDA+Alt+F", "Move to the message field"),
	("NVDA+Alt+T", "Move to the conversation"),
	("NVDA+Alt+S", "Move to the chat sidebar"),
	("NVDA+Alt+P", "Move to the first project in the sidebar"),
	("NVDA+Alt+N", "Start a new chat"),
	("NVDA+Alt+Shift+S", "Search chats"),
	("NVDA+Alt+B", "Show or hide the left sidebar"),
	("NVDA+Alt+K", "Switch between Code and Chat modes"),
	("NVDA+Alt+L", "Show or hide the terminal"),
	("NVDA+Alt+G", "Show or hide the files panel"),
	("NVDA+Alt+R", "Show or hide the right panel"),
	("NVDA+Alt+D", "Start or stop dictation"),
	("NVDA+Alt+E", "Report the model and run location"),
	("NVDA+Alt+A", "Report files attached to the message"),
	("Control+1 through Control+0", "Read the newest through tenth-newest chat messages"),
	("NVDA+Alt+Up or Down", "Read the previous or next newer chat message"),
	("NVDA+Alt+Shift+Up or Down", "Read the previous or next newer coding action"),
	("NVDA+Alt+Shift+O", "Open the conversation outline with headings"),
	("NVDA+Alt+M", "Open the conversation item list"),
	("NVDA+Alt+H", "Open Freebuff chat history"),
	("NVDA+Alt+Y", "Move to a permission or approval control"),
	("NVDA+Alt+C", "Copy the latest Freebuff response"),
	("NVDA+Alt+J", "Report Freebuff's current status"),
	("NVDA+Alt+Shift+P", "Pause or resume add-on announcements"),
	("NVDA+Alt+F1", "Show this command list"),
)


class AppModule(appModuleHandler.AppModule):

	scriptCategory = _("Freebuff Desktop Access")

	__gestures = {
		"kb:control+1": "readMostRecentMessage",
		"kb:control+2": "readSecondMostRecentMessage",
		"kb:control+3": "readThirdMostRecentMessage",
		"kb:control+4": "readFourthMostRecentMessage",
		"kb:control+5": "readFifthMostRecentMessage",
		"kb:control+6": "readSixthMostRecentMessage",
		"kb:control+7": "readSeventhMostRecentMessage",
		"kb:control+8": "readEighthMostRecentMessage",
		"kb:control+9": "readNinthMostRecentMessage",
		"kb:control+0": "readTenthMostRecentMessage",
		"kb:NVDA+alt+up": "readPreviousMessage",
		"kb:NVDA+alt+down": "readNextMessage",
		"kb:NVDA+alt+shift+up": "readPreviousActivity",
		"kb:NVDA+alt+shift+down": "readNextActivity",
		"kb:NVDA+shift+c": "announceChatTitle",
		"kb:NVDA+alt+f": "focusComposer",
		"kb:NVDA+alt+t": "focusConversation",
		"kb:NVDA+alt+s": "focusSidebar",
		"kb:NVDA+alt+p": "focusFirstProject",
		"kb:NVDA+alt+n": "newChat",
		"kb:NVDA+alt+shift+s": "searchChats",
		"kb:NVDA+alt+b": "toggleSidebar",
		"kb:NVDA+alt+k": "toggleWorkspaceMode",
		"kb:NVDA+alt+l": "toggleTerminal",
		"kb:NVDA+alt+g": "toggleFiles",
		"kb:NVDA+alt+r": "toggleRightPanel",
		"kb:NVDA+alt+d": "toggleDictation",
		"kb:NVDA+alt+e": "reportComposerContext",
		"kb:NVDA+alt+a": "reportComposerAttachments",
		"kb:NVDA+alt+shift+o": "openConversationOutline",
		"kb:NVDA+alt+m": "openConversationItems",
		"kb:NVDA+alt+h": "openChatHistory",
		"kb:NVDA+alt+y": "focusAttention",
		"kb:NVDA+alt+c": "copyLatestResponse",
		"kb:NVDA+alt+j": "repeatStatus",
		"kb:NVDA+alt+shift+p": "togglePause",
		"kb:NVDA+alt+f1": "showCommands",
	}

	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		self._timer = None
		self._terminated = False
		self._messageListDialog = None
		self._chatHistoryDialog = None
		self._lastTitle = None
		self._lastMode = None
		self._lastSidebar = None
		self._lastBusy = None
		self._startedAt = 0.0
		self._lastPulseAt = 0.0
		self._lastScanAt = 0.0
		self._lastUserCount = None
		self._attentionKey = ()
		self._messageCursor = 1
		self._activityCursor = 1
		plugin = self._plugin()
		if plugin is not None:
			plugin.registerProcess(self.processID)
		self._schedule(300)

	# Polling and status changes

	def _plugin(self):
		plugin = getPlugin()
		if plugin is not None:
			plugin.registerProcess(self.processID)
		return plugin

	def _schedule(self, delay=None):
		if self._terminated:
			return
		if self._timer is not None:
			try:
				self._timer.Stop()
			except Exception:
				pass
		if delay is None:
			try:
				delay = int(self._pluginSettings()["pollIntervalMs"])
			except Exception:
				delay = 750
		self._timer = wx.CallLater(delay, self._poll)

	def _pluginSettings(self):
		from globalPlugins.freebuffDesktopAccess import _settings
		return _settings()

	def _poll(self):
		self._timer = None
		try:
			self._inspect()
		except Exception:
			log.debugWarning("Freebuff Desktop Access status check failed", exc_info=True)
		finally:
			self._schedule()

	def _foreground(self):
		foreground = api.getForegroundObject()
		if foreground is None or foreground.processID != self.processID:
			return None
		return foreground

	def _document(self):
		foreground = self._foreground()
		if foreground is None:
			return None
		return adapter.findDocument(foreground)

	def _inspect(self):
		document = self._document()
		if document is None:
			return
		plugin = self._plugin()
		if plugin is None:
			return
		conf = self._pluginSettings()

		title = adapter.chatTitle(document)
		if self._lastTitle is None:
			self._lastTitle = title
		elif title and title != self._lastTitle:
			self._lastTitle = title
			self._messageCursor = 1
			self._activityCursor = 1
			self._lastUserCount = None
			self._lastBusy = None
			self._startedAt = 0.0
			plugin.announceChatTitle(title)

		mode = adapter.selectedMode(document)
		if mode:
			if self._lastMode is None:
				self._lastMode = mode
			elif mode != self._lastMode:
				self._lastMode = mode
				plugin.announceMode(mode)

		shown = adapter.sidebarShown(document)
		if shown is not None:
			if self._lastSidebar is None:
				self._lastSidebar = shown
			elif shown != self._lastSidebar:
				self._lastSidebar = shown
				plugin.announceSidebar(shown)

		pane = adapter.findChatPane(document) or document
		attention = tuple(
			normalize(getattr(control, "name", "")) for control in adapter.attentionControls(pane)
		)
		if attention and attention != self._attentionKey:
			self._attentionKey = attention
			plugin.announceAttention()
		elif not attention:
			self._attentionKey = ()

		status = adapter.statusText(pane)
		busy = adapter.isBusy(pane)
		now = time.monotonic()
		if self._lastBusy is None:
			self._lastBusy = busy
			if busy:
				self._startedAt = now
		elif busy and not self._lastBusy:
			self._lastBusy = True
			self._startedAt = now
			self._lastPulseAt = now
			plugin.announceWorking(status)
		elif not busy and self._lastBusy:
			self._lastBusy = False
			elapsed = int(now - self._startedAt) if self._startedAt else 0
			plugin.announceCompletion(elapsed, failed=isFailureText(status))
			self._scanMessages(pane, force=True)

		if busy and conf["continuousWorkingClicks"]:
			sinceStart = now - self._startedAt
			if (
				sinceStart >= conf["workingStartDelaySeconds"]
				and now - self._lastPulseAt >= conf["workingIntervalSeconds"]
			):
				self._lastPulseAt = now
				plugin.play("working")

		if busy or now - self._lastScanAt >= max(1800, int(conf["pollIntervalMs"]) * 3):
			self._scanMessages(pane)

	def _scanMessages(self, document, force=False):
		now = time.monotonic()
		if not force and now - self._lastScanAt < 1200:
			return ()
		self._lastScanAt = now
		messages = adapter.messages(document, 60, self._pluginSettings()["maxScanNodes"])
		userCount = sum(1 for speaker, text in messages if speaker == "user")
		plugin = self._plugin()
		if self._lastUserCount is None:
			self._lastUserCount = userCount
		elif userCount > self._lastUserCount:
			self._lastUserCount = userCount
			if plugin is not None:
				plugin.announceSubmission()
		else:
			self._lastUserCount = userCount
		return messages

	# Shared helpers

	def _documentOrReport(self):
		document = self._document()
		if document is None:
			ui.message(_("Open a Freebuff chat first"))
		return document

	def _activate(self, control, description=""):
		if control is None:
			if description:
				ui.message(description)
			return False
		if adapter.activate(control):
			return True
		ui.message(_("That Freebuff control is unavailable"))
		return False

	def _focus(self, obj, failureMessage):
		if obj is not None and adapter.focus(obj):
			return True
		ui.message(failureMessage)
		return False

	def _conversationItems(self, document):
		conf = self._pluginSettings()
		return adapter.conversationItems(document, maxNodes=conf["maxScanNodes"])

	def _messageItems(self, document):
		conf = self._pluginSettings()
		if conf["includeActivityInMessages"]:
			return self._conversationItems(document)
		return adapter.chatMessageItems(document, maxNodes=conf["maxScanNodes"])

	def _readItem(self, item):
		if item is None:
			return
		speaker, kind, text, obj = item
		if kind == CHAT_KIND:
			ui.message(_("{speaker}: {text}").format(speaker=speakerLabel(speaker, _), text=text))
		else:
			ui.message(_("{heading}: {text}").format(heading=blockHeading(kind, translate=_), text=text))

	def _readPosition(self, position):
		document = self._documentOrReport()
		if document is None:
			return
		items = self._messageItems(document)
		if not items:
			ui.message(_("No chat messages are available"))
			return
		if position > len(items):
			ui.message(_("Only {count} conversation items are available").format(count=len(items)))
			return
		self._readItem(items[-position])

	def _openMessageList(self):
		conf = self._pluginSettings()
		if not conf["enableMessageList"]:
			ui.message(_("The conversation item list is disabled in Freebuff Desktop Access settings"))
			return
		document = self._documentOrReport()
		if document is None:
			return
		items = self._conversationItems(document)
		if self._messageListDialog is not None:
			self._messageListDialog.updateItems(items)
			self._messageListDialog.Raise()
			self._messageListDialog.messageList.SetFocus()
			if not items:
				ui.message(_("No conversation items are available"))
			return
		def refresh():
			live = self._document()
			return self._conversationItems(live) if live is not None else None
		def closed():
			self._messageListDialog = None
			gui.mainFrame.postPopup()
		def copy(text):
			self._copyText(text, _("Copied the selected conversation item"))
		gui.mainFrame.prePopup()
		try:
			self._messageListDialog = MessageListDialog(
				gui.mainFrame, items, refresh, closed, copy,
			)
			self._messageListDialog.Show()
			self._messageListDialog.messageList.SetFocus()
		except Exception:
			self._messageListDialog = None
			gui.mainFrame.postPopup()
			raise
		gui.mainFrame.postPopup()
		if not items:
			ui.message(_("No conversation items are available"))

	def _openChatHistory(self):
		conf = self._pluginSettings()
		if not conf["enableChatHistory"]:
			ui.message(_("The chat history list is disabled in Freebuff Desktop Access settings"))
			return
		document = self._documentOrReport()
		if document is None:
			return
		titles = adapter.chatTitles(document)
		current = adapter.chatTitle(document)
		if self._chatHistoryDialog is not None:
			self._chatHistoryDialog.updateTitles(titles, current)
			self._chatHistoryDialog.Raise()
			self._chatHistoryDialog.chatList.SetFocus()
			return
		def refresh():
			live = self._document()
			if live is None:
				return None
			return adapter.chatTitles(live), adapter.chatTitle(live)
		def closed():
			self._chatHistoryDialog = None
			gui.mainFrame.postPopup()
		def openChat(title):
			self._openChatNamed(title)
		gui.mainFrame.prePopup()
		try:
			self._chatHistoryDialog = ChatHistoryDialog(
				gui.mainFrame, titles, current, refresh, openChat, closed,
			)
			self._chatHistoryDialog.Show()
			self._chatHistoryDialog.chatList.SetFocus()
		except Exception:
			self._chatHistoryDialog = None
			gui.mainFrame.postPopup()
			raise
		gui.mainFrame.postPopup()

	def _openChatNamed(self, title):
		document = self._document()
		if document is None:
			ui.message(_("Open a Freebuff chat first"))
			return
		for button in adapter.findChats(document):
			if normalize(getattr(button, "name", "")) == title:
				if adapter.activate(button):
					ui.message(_("Opening {title}").format(title=title))
					return
				if adapter.focus(button):
					ui.message(_("{title} is focused; press Enter to open it").format(title=title))
					return
		ui.message(_("That chat is no longer in the sidebar"))

	def _copyText(self, text, confirmation):
		text = normalize(text)
		if not text:
			ui.message(_("There is nothing to copy"))
			return False
		try:
			api.copyToClip(text)
		except Exception:
			log.debugWarning("Freebuff Desktop Access could not copy text", exc_info=True)
			ui.message(_("The text could not be copied"))
			return False
		ui.message(confirmation)
		return True

	def _statusElapsed(self, document):
		status = adapter.statusText(document)
		seconds = elapsedSeconds(status)
		if seconds is not None:
			return seconds
		if self._startedAt:
			return int(time.monotonic() - self._startedAt)
		return 0

	# Reading and navigation commands

	@script(description=_("Read the most recent chat message"))
	def script_readMostRecentMessage(self, gesture):
		self._readPosition(1)

	@script(description=_("Read the second most recent chat message"))
	def script_readSecondMostRecentMessage(self, gesture):
		self._readPosition(2)

	@script(description=_("Read the third most recent chat message"))
	def script_readThirdMostRecentMessage(self, gesture):
		self._readPosition(3)

	@script(description=_("Read the fourth most recent chat message"))
	def script_readFourthMostRecentMessage(self, gesture):
		self._readPosition(4)

	@script(description=_("Read the fifth most recent chat message"))
	def script_readFifthMostRecentMessage(self, gesture):
		self._readPosition(5)

	@script(description=_("Read the sixth most recent chat message"))
	def script_readSixthMostRecentMessage(self, gesture):
		self._readPosition(6)

	@script(description=_("Read the seventh most recent chat message"))
	def script_readSeventhMostRecentMessage(self, gesture):
		self._readPosition(7)

	@script(description=_("Read the eighth most recent chat message"))
	def script_readEighthMostRecentMessage(self, gesture):
		self._readPosition(8)

	@script(description=_("Read the ninth most recent chat message"))
	def script_readNinthMostRecentMessage(self, gesture):
		self._readPosition(9)

	@script(description=_("Read the tenth most recent chat message"))
	def script_readTenthMostRecentMessage(self, gesture):
		self._readPosition(10)

	@script(description=_("Read the previous, older chat message"))
	def script_readPreviousMessage(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		items = self._messageItems(document)
		if not items:
			ui.message(_("No chat messages are available"))
			return
		self._messageCursor = min(max(1, self._messageCursor + 1), len(items))
		self._readItem(items[-self._messageCursor])

	@script(description=_("Read the next, newer chat message"))
	def script_readNextMessage(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		items = self._messageItems(document)
		if not items:
			ui.message(_("No chat messages are available"))
			return
		self._messageCursor = min(max(1, self._messageCursor - 1), len(items))
		self._readItem(items[-self._messageCursor])

	@script(description=_("Read the previous, older coding action"))
	def script_readPreviousActivity(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		conf = self._pluginSettings()
		items = adapter.activityItems(document, maxNodes=conf["maxScanNodes"])
		if not items:
			ui.message(_("No coding actions are available"))
			return
		self._activityCursor = min(max(1, self._activityCursor + 1), len(items))
		self._readItem(items[-self._activityCursor])

	@script(description=_("Read the next, newer coding action"))
	def script_readNextActivity(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		conf = self._pluginSettings()
		items = adapter.activityItems(document, maxNodes=conf["maxScanNodes"])
		if not items:
			ui.message(_("No coding actions are available"))
			return
		self._activityCursor = min(max(1, self._activityCursor - 1), len(items))
		self._readItem(items[-self._activityCursor])

	@script(description=_("Open the conversation outline with headings for messages and coding actions"))
	def script_openConversationOutline(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		items = self._conversationItems(document)
		if not items:
			ui.message(_("No conversation items are available"))
			return
		title = adapter.chatTitle(document) or _("Freebuff conversation")
		ui.browseableMessage(
			conversationOutlineHtml(title, items, _),
			_("Conversation outline"),
			isHtml=True,
		)

	@script(description=_("Open the conversation item list"))
	def script_openConversationItems(self, gesture):
		self._openMessageList()

	@script(description=_("Open Freebuff chat history"))
	def script_openChatHistory(self, gesture):
		self._openChatHistory()

	@script(description=_("Copy the latest Freebuff response"))
	def script_copyLatestResponse(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		conf = self._pluginSettings()
		latest = adapter.latestAssistantMessage(document, conf["maxScanNodes"])
		if latest is None:
			ui.message(_("No Freebuff response is available"))
			return
		self._copyText(copyTextForMessage((latest[0], latest[1])), _("Copied the latest Freebuff response"))

	# Focus and navigation commands

	@script(description=_("Announce the current chat title"))
	def script_announceChatTitle(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		plugin = self._plugin()
		title = adapter.chatTitle(document)
		if title:
			if plugin is not None:
				plugin.announceChatTitle(title)
			else:
				ui.message(title)
		else:
			ui.message(_("The chat title is unavailable"))

	@script(description=_("Move to the message field"))
	def script_focusComposer(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		self._focus(adapter.findComposer(document), _("The message field is unavailable"))

	@script(description=_("Move to the conversation"))
	def script_focusConversation(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		conf = self._pluginSettings()
		latest = adapter.latestAssistantMessage(document, conf["maxScanNodes"])
		if latest is not None and adapter.focus(latest[2]):
			return
		pane = adapter.findChatPane(document)
		if adapter.focusFirstFocusable(pane):
			return
		ui.message(_("The conversation is unavailable"))

	@script(description=_("Move to the chat sidebar"))
	def script_focusSidebar(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		chats = adapter.findChats(document)
		if chats:
			self._focus(chats[0], _("The sidebar is unavailable"))
			return
		newChat = adapter.findNewChatButton(document)
		self._focus(newChat, _("No chats are available in the sidebar"))

	@script(description=_("Move to the first project in the sidebar"))
	def script_focusFirstProject(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		button = adapter.findFirstProjectButton(document)
		self._focus(button, _("No projects are available in the sidebar"))

	@script(description=_("Start a new chat"))
	def script_newChat(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		button = adapter.findNewChatButton(document)
		if self._activate(button, _("The New chat control is unavailable")):
			ui.message(_("New chat"))
			wx.CallLater(500, self._focusComposerLater)

	def _focusComposerLater(self):
		if self._terminated:
			return
		document = self._document()
		if document is not None:
			adapter.focus(adapter.findComposer(document))

	@script(description=_("Search chats"))
	def script_searchChats(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		self._activate(adapter.findSearchButton(document), _("The Search control is unavailable"))

	@script(description=_("Show or hide the left sidebar"))
	def script_toggleSidebar(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		self._activate(adapter.findSidebarToggle(document), _("The sidebar control is unavailable"))

	@script(description=_("Switch between Code and Chat modes"))
	def script_toggleWorkspaceMode(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		target = adapter.otherModeControl(document)
		if self._activate(target, _("The mode control is unavailable")):
			name = normalize(getattr(target, "name", "")) or _("the other mode")
			ui.message(_("Switching to {mode} mode").format(mode=name))

	@script(description=_("Show or hide the terminal"))
	def script_toggleTerminal(self, gesture):
		self._toggleWorkspacePanel("terminal", _("The terminal control is unavailable"))

	@script(description=_("Show or hide the files panel"))
	def script_toggleFiles(self, gesture):
		self._toggleWorkspacePanel("files", _("The files control is unavailable"))

	@script(description=_("Show or hide the right panel"))
	def script_toggleRightPanel(self, gesture):
		self._toggleWorkspacePanel("rightPanel", _("The right panel control is unavailable"))

	def _toggleWorkspacePanel(self, name, failure):
		document = self._documentOrReport()
		if document is None:
			return
		self._activate(adapter.findWorkspaceToggle(document, name), failure)

	@script(description=_("Start or stop dictation"))
	def script_toggleDictation(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		button, starting = adapter.findDictationButton(document)
		if self._activate(button, _("The dictation control is unavailable")):
			ui.message(_("Starting dictation") if starting else _("Stopping dictation"))

	@script(description=_("Report the model and run location"))
	def script_reportComposerContext(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		values = adapter.composerContext(document)
		ui.message("; ".join(values) if values else _("Model and run location are unavailable"))

	@script(description=_("Report files attached to the message"))
	def script_reportComposerAttachments(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		names = adapter.attachments(document)
		if names:
			ui.message(_("Attached: {names}").format(names=", ".join(names)))
		else:
			ui.message(_("No attachments are in the message field"))

	@script(description=_("Move to a permission or approval control"))
	def script_focusAttention(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		controls = adapter.attentionControls(document)
		if not controls:
			ui.message(_("No permission request is waiting"))
			return
		self._focus(controls[0], _("The permission control is unavailable"))

	# Status and support commands

	@script(description=_("Report Freebuff's current status"))
	def script_repeatStatus(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		busy = adapter.isBusy(document)
		elapsed = self._statusElapsed(document) if busy else 0
		ui.message(statusLine(busy, elapsed, adapter.chatTitle(document), _))

	@script(description=_("Read Freebuff's working timer"))
	def script_readTaskTimer(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		status = adapter.statusText(document)
		seconds = elapsedSeconds(status)
		if seconds is None:
			if adapter.isBusy(document):
				seconds = self._statusElapsed(document)
			else:
				ui.message(_("Freebuff is not working"))
				return
		ui.message(_("Freebuff has been working for {duration}").format(
			duration=formatElapsedDuration(seconds, _),
		))

	@script(description=_("Pause or resume Freebuff add-on announcements"))
	def script_togglePause(self, gesture):
		plugin = self._plugin()
		if plugin is not None:
			plugin.togglePause()
		else:
			ui.message(_("Freebuff Desktop Access is not ready"))

	@script(description=_("Show the Freebuff Desktop Access command list"))
	def script_showCommands(self, gesture):
		rows = "".join(
			f"<dt><kbd>{html.escape(keys)}</kbd></dt><dd>{html.escape(description)}</dd>"
			for keys, description in COMMAND_HELP
		)
		ui.browseableMessage(
			_(
				"<h1>Freebuff Desktop Access commands</h1>"
				"<p>Commands work while Freebuff has focus. Every command can also be reassigned in NVDA Input Gestures.</p>"
				"<dl>{rows}</dl>"
			).format(rows=rows),
			_("Freebuff Desktop Access commands"),
			isHtml=True,
		)

	@script(description=_("Show Freebuff Desktop Access diagnostics"))
	def script_showDiagnostics(self, gesture):
		document = self._documentOrReport()
		if document is None:
			return
		conf = self._pluginSettings()
		facts = adapter.describe(document, conf["maxScanNodes"])
		report = _(
			"Freebuff Desktop Access {version}\n\n"
			"Chat: {title}\nDocument: {documentName}\nMode: {mode}\n"
			"Chat pane: {chatPane}\nSidebar: {sidebar}\nComposer: {composer}\n"
			"Busy: {busy}\nStatus: {status}\nSidebar shown: {sidebarShown}\n"
			"Turns: {turns}\nChat messages: {messages}\nChats: {chats}\nProjects: {projects}\n\n"
			"Poll interval: {poll} ms\nMaximum scan nodes: {nodes}\n"
			"Speech: {speech}\nBraille: {braille}\nBackground announcements: {background}"
		).format(
			version=ADDON_VERSION,
			title=facts["title"],
			documentName=facts["documentName"],
			mode=facts["mode"],
			chatPane=facts["chatPane"],
			sidebar=facts["sidebar"],
			composer=facts["composer"],
			busy=facts["busy"],
			status=facts["status"],
			sidebarShown=facts["sidebarShown"],
			turns=facts["turns"],
			messages=facts["messages"],
			chats=facts["chats"],
			projects=facts["projects"],
			poll=conf["pollIntervalMs"],
			nodes=conf["maxScanNodes"],
			speech=conf["speech"],
			braille=conf["braille"],
			background=conf["announceInBackground"],
		)
		if conf["redactSensitive"]:
			report = redactSensitive(report)
		ui.browseableMessage(report, _("Freebuff Desktop Access diagnostics"))

	def terminate(self):
		self._terminated = True
		if self._timer is not None:
			try:
				self._timer.Stop()
			except Exception:
				pass
			self._timer = None
		if self._messageListDialog is not None:
			self._messageListDialog.Destroy()
			self._messageListDialog = None
		if self._chatHistoryDialog is not None:
			self._chatHistoryDialog.Destroy()
			self._chatHistoryDialog = None
		super().terminate()
