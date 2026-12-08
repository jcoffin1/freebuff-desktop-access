"""A native, searchable conversation list with chat and activity headings."""

import addonHandler
import ui
import wx

from .core import CHAT_KIND, blockHeading, filterConversationItems, truncateText

addonHandler.initTranslation()


class MessageListDialog(wx.Dialog):
	"""Review a Freebuff conversation without leaving the live thread.

	Chat messages and coding activity share one list, but each entry names its
	block type first and the Show filter can separate the two completely.
	"""

	FILTERS = ("all", "messages", "activity")

	def __init__(self, parent, items, onRefresh, onClose, onCopy):
		super().__init__(parent, title=_("Conversation items"))
		self._items = tuple(items or ())
		self._visible = ()
		self._onRefresh = onRefresh
		self._onClose = onClose
		self._onCopy = onCopy
		self._closing = False
		main = wx.BoxSizer(wx.VERTICAL)
		main.Add(wx.StaticText(self, label=_("Search messages and coding activity:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.search = wx.TextCtrl(self)
		main.Add(self.search, flag=wx.EXPAND | wx.ALL, border=10)
		main.Add(wx.StaticText(self, label=_("Show:")), flag=wx.LEFT | wx.RIGHT, border=10)
		self.filter = wx.Choice(self, choices=[
			_("All conversation items"),
			_("Chat messages only"),
			_("Coding activity only"),
		])
		self.filter.SetSelection(0)
		main.Add(self.filter, flag=wx.EXPAND | wx.ALL, border=10)
		main.Add(wx.StaticText(self, label=_("Items, oldest to newest:")), flag=wx.LEFT | wx.RIGHT, border=10)
		self.messageList = wx.ListBox(self, style=wx.LB_SINGLE)
		main.Add(self.messageList, proportion=1, flag=wx.EXPAND | wx.ALL, border=10)
		main.Add(wx.StaticText(self, label=_("Selected item text:")), flag=wx.LEFT | wx.RIGHT, border=10)
		self.messageText = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY)
		main.Add(self.messageText, proportion=2, flag=wx.EXPAND | wx.ALL, border=10)
		self.status = wx.StaticText(self, label="")
		main.Add(self.status, flag=wx.LEFT | wx.RIGHT, border=10)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		self.copyButton = wx.Button(self, label=_("&Copy selected item"))
		self.refreshButton = wx.Button(self, label=_("&Refresh items"))
		buttons.Add(self.copyButton, flag=wx.RIGHT, border=8)
		buttons.Add(self.refreshButton)
		main.Add(buttons, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM, border=10)
		main.Add(self.CreateButtonSizer(wx.CANCEL), flag=wx.EXPAND | wx.ALL, border=10)
		self.SetSizerAndFit(main)
		self.SetMinSize((660, 520))
		self.SetSize((820, 620))
		self.CentreOnScreen()
		self.search.Bind(wx.EVT_TEXT, self._filter)
		self.search.Bind(wx.EVT_KEY_DOWN, self._onSearchKey)
		self.filter.Bind(wx.EVT_CHOICE, self._filter)
		self.messageList.Bind(wx.EVT_LISTBOX, self._selected)
		self.messageList.Bind(wx.EVT_LISTBOX_DCLICK, self._focusText)
		self.messageList.Bind(wx.EVT_KEY_DOWN, self._onListKey)
		self.copyButton.Bind(wx.EVT_BUTTON, self._copy)
		self.refreshButton.Bind(wx.EVT_BUTTON, self._refresh)
		self.Bind(wx.EVT_BUTTON, lambda event: self.Close(), id=wx.ID_CANCEL)
		self.Bind(wx.EVT_CHAR_HOOK, self._onCharHook)
		self.Bind(wx.EVT_CLOSE, self._close)
		self.updateItems(self._items)

	def updateItems(self, items):
		self._items = tuple(items or ())
		self._filter(None)

	def _mode(self):
		selection = self.filter.GetSelection()
		return self.FILTERS[selection] if 0 <= selection < len(self.FILTERS) else "all"

	def _filter(self, event):
		query = self.search.GetValue().strip().casefold()
		mode = self._mode()
		rows = []
		messageNumber = 0
		activityNumber = 0
		for speaker, kind, text, obj in self._items:
			isMessage = kind == CHAT_KIND
			if isMessage:
				messageNumber += 1
			else:
				activityNumber += 1
			if mode == "messages" and not isMessage:
				continue
			if mode == "activity" and isMessage:
				continue
			heading = blockHeading(kind, speaker)
			number = messageNumber if isMessage else activityNumber
			label = _("Message {number}, {heading}") if isMessage else _("Activity {number}, {heading}")
			headingText = label.format(number=number, heading=heading)
			preview = truncateText(text, 180)
			full = f"{headingText}: {preview}"
			if query and query not in full.casefold() and query not in text.casefold():
				continue
			rows.append((headingText, text, full))
		self._visible = tuple(rows)
		self.messageList.Set([row[2] for row in rows])
		if rows:
			self.messageList.SetSelection(len(rows) - 1)
		self._selected(None)
		messages = len(filterConversationItems(self._items, "messages"))
		activity = len(filterConversationItems(self._items, "activity"))
		self.status.SetLabel(_(
			"{shown} of {total} items shown ({messages} chat messages, {activity} coding actions). "
			"Older turns are not rendered by Freebuff and are not listed."
		).format(shown=len(rows), total=len(self._items), messages=messages, activity=activity))

	def _selected(self, event):
		index = self.messageList.GetSelection()
		if 0 <= index < len(self._visible):
			heading, text, full = self._visible[index]
			self.messageText.ChangeValue(f"{heading}\n\n{text}")
		else:
			self.messageText.ChangeValue("")

	def _onSearchKey(self, event):
		if event.GetKeyCode() == wx.WXK_DOWN and self.messageList.GetCount():
			self.messageList.SetFocus()
			self.messageList.SetSelection(0)
			return
		event.Skip()

	def _onListKey(self, event):
		if event.GetKeyCode() == wx.WXK_RETURN:
			self._focusText(None)
			return
		event.Skip()

	def _focusText(self, event):
		if self.messageList.GetCount():
			self.messageText.SetFocus()
			self.messageText.SetSelection(0, 0)

	def _copy(self, event):
		index = self.messageList.GetSelection()
		if not (0 <= index < len(self._visible)):
			ui.message(_("No item is selected"))
			return
		self._onCopy(self._visible[index][1])

	def _refresh(self, event):
		items = self._onRefresh()
		if items is None:
			ui.message(_("Conversation items are unavailable"))
			return
		self.updateItems(items)
		ui.message(self.status.GetLabel())

	def _onCharHook(self, event):
		if event.GetKeyCode() == wx.WXK_ESCAPE:
			self.Close()
			return
		event.Skip()

	def _close(self, event):
		if self._closing:
			return
		self._closing = True
		self.Hide()
		self.Destroy()
		self._onClose()
