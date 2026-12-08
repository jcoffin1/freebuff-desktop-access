"""Searchable list of the chats shown in Freebuff's sidebar."""

import addonHandler
import ui
import wx

addonHandler.initTranslation()


class ChatHistoryDialog(wx.Dialog):
	"""Open a sidebar chat from a native, searchable list."""

	def __init__(self, parent, titles, currentTitle, onRefresh, onOpen, onClose):
		super().__init__(parent, title=_("Freebuff chat history"))
		self._titles = tuple(titles or ())
		self._currentTitle = currentTitle or ""
		self._onRefresh = onRefresh
		self._onOpen = onOpen
		self._onClose = onClose
		self._closing = False
		self._visible = ()
		main = wx.BoxSizer(wx.VERTICAL)
		main.Add(wx.StaticText(self, label=_("Search chats:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.search = wx.TextCtrl(self)
		main.Add(self.search, flag=wx.EXPAND | wx.ALL, border=10)
		main.Add(wx.StaticText(self, label=_("Chats in the sidebar:")), flag=wx.LEFT | wx.RIGHT, border=10)
		self.chatList = wx.ListBox(self, style=wx.LB_SINGLE)
		main.Add(self.chatList, proportion=1, flag=wx.EXPAND | wx.ALL, border=10)
		self.resultStatus = wx.StaticText(self, label="")
		main.Add(self.resultStatus, flag=wx.LEFT | wx.RIGHT, border=10)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		self.openButton = wx.Button(self, label=_("&Open chat"))
		self.refreshButton = wx.Button(self, label=_("&Refresh chat list"))
		buttons.Add(self.openButton, flag=wx.RIGHT, border=8)
		buttons.Add(self.refreshButton)
		main.Add(buttons, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM, border=10)
		main.Add(self.CreateButtonSizer(wx.CANCEL), flag=wx.EXPAND | wx.ALL, border=10)
		self.SetSizerAndFit(main)
		self.SetMinSize((540, 440))
		self.SetSize((680, 560))
		self.CentreOnScreen()
		self.search.Bind(wx.EVT_TEXT, self._filter)
		self.search.Bind(wx.EVT_KEY_DOWN, self._onSearchKey)
		self.chatList.Bind(wx.EVT_LISTBOX_DCLICK, self._open)
		self.chatList.Bind(wx.EVT_KEY_DOWN, self._onListKey)
		self.openButton.Bind(wx.EVT_BUTTON, self._open)
		self.refreshButton.Bind(wx.EVT_BUTTON, self._refresh)
		self.Bind(wx.EVT_BUTTON, lambda event: self.Close(), id=wx.ID_CANCEL)
		self.Bind(wx.EVT_CHAR_HOOK, self._onCharHook)
		self.Bind(wx.EVT_CLOSE, self._close)
		self.updateTitles(self._titles, self._currentTitle)

	def updateTitles(self, titles, currentTitle):
		self._titles = tuple(titles or ())
		self._currentTitle = currentTitle or ""
		self._filter(None)

	def _filter(self, event):
		query = self.search.GetValue().strip().casefold()
		rows = []
		for title in self._titles:
			if query and query not in title.casefold():
				continue
			label = title
			if title == self._currentTitle:
				label = _("{title} (current)").format(title=title)
			rows.append((title, label))
		self._visible = tuple(rows)
		self.chatList.Set([label for title, label in rows])
		if rows:
			self.chatList.SetSelection(0)
		self.resultStatus.SetLabel(_(
			"{shown} of {total} sidebar chats shown. Chats scrolled out of the sidebar are not listed."
		).format(shown=len(rows), total=len(self._titles)))

	def selectedTitle(self):
		selection = self.chatList.GetSelection()
		if 0 <= selection < len(self._visible):
			return self._visible[selection][0]
		return ""

	def _open(self, event):
		title = self.selectedTitle()
		if not title:
			ui.message(_("No chat is selected"))
			return
		self._onOpen(title)
		self.Close()

	def _onSearchKey(self, event):
		if event.GetKeyCode() == wx.WXK_DOWN and self.chatList.GetCount():
			self.chatList.SetFocus()
			self.chatList.SetSelection(0)
			return
		event.Skip()

	def _onListKey(self, event):
		if event.GetKeyCode() == wx.WXK_RETURN:
			self._open(None)
			return
		event.Skip()

	def _refresh(self, event):
		result = self._onRefresh()
		if not result:
			ui.message(_("The chat list is unavailable"))
			return
		titles, currentTitle = result
		self.updateTitles(titles, currentTitle)
		ui.message(self.resultStatus.GetLabel())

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
