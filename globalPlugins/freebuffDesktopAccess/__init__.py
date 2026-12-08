"""Freebuff Desktop Access: NVDA support for the Freebuff desktop app."""

import time

import addonHandler
import api
import braille
import config
import globalPluginHandler
import gui
import speech
import ui
import wx
from gui import guiHelper
from gui.settingsDialogs import NVDASettingsDialog, SettingsPanel
from logHandler import log

from . import freebuffAdapter as adapter
from .core import (
	ADDON_NAME, ADDON_VERSION, formatElapsedDuration, isCompletionLabel, isWorkingLabel,
	normalize, shouldSuppressDuplicate,
)
from .soundOutput import playProgressSound, stopProgressSounds

addonHandler.initTranslation()

CONFIG_SECTION = "freebuffDesktopAccess"
SOUND_STYLE_CHOICES = ("clicks", "tones")
CLICK_VOLUME_CHOICES = ("soft", "normal", "loud")

config.conf.spec[CONFIG_SECTION] = {
	"speech": "boolean(default=True)",
	"braille": "boolean(default=True)",
	"announceStatus": "boolean(default=True)",
	"announceCompletion": "boolean(default=True)",
	"announceChatTitle": "boolean(default=True)",
	"announceMode": "boolean(default=True)",
	"announceSidebar": "boolean(default=True)",
	"announceInBackground": "boolean(default=True)",
	"announceAttention": "boolean(default=True)",
	"enableMessageList": "boolean(default=True)",
	"enableChatHistory": "boolean(default=True)",
	"includeActivityInMessages": "boolean(default=False)",
	"progressSounds": "boolean(default=True)",
	"completionSound": "boolean(default=True)",
	"submissionSound": "boolean(default=True)",
	"attentionSound": "boolean(default=True)",
	"soundStyle": "option('clicks', 'tones', default='clicks')",
	"clickVolume": "option('soft', 'normal', 'loud', default='normal')",
	"continuousWorkingClicks": "boolean(default=False)",
	"workingIntervalSeconds": "integer(default=5, min=1, max=300)",
	"workingStartDelaySeconds": "integer(default=2, min=0, max=60)",
	"pollIntervalMs": "integer(default=750, min=300, max=3000)",
	"maxScanNodes": "integer(default=1600, min=400, max=4000)",
	"redactSensitive": "boolean(default=False)",
	"diagnosticLogging": "boolean(default=False)",
	"paused": "boolean(default=False)",
}

_activePlugin = None


def getPlugin():
	return _activePlugin


def _settings():
	return config.conf[CONFIG_SECTION]


def _translate(text):
	return _(text)


class FreebuffDesktopAccessSettingsPanel(SettingsPanel):

	title = _("Freebuff Desktop Access")

	def _addPage(self, title):
		page = wx.Panel(self.notebook)
		sizer = wx.BoxSizer(wx.VERTICAL)
		page.SetSizer(sizer)
		self.notebook.AddPage(page, title)
		return page, guiHelper.BoxSizerHelper(page, sizer=sizer)

	def makeSettings(self, settingsSizer):
		conf = _settings()
		self.notebook = wx.Notebook(self)
		settingsSizer.Add(self.notebook, proportion=1, flag=wx.EXPAND)

		generalPage, helper = self._addPage(_("General"))
		helper.addItem(wx.StaticText(generalPage, label=_(
			"Press Control+Tab or Shift+Control+Tab to change pages. Chat messages and coding "
			"activity are always listed with separate headings; the conversation outline uses "
			"headings you can jump between with H and Shift+H."
		)))
		self.speech = helper.addItem(wx.CheckBox(generalPage, label=_("Enable &speech announcements")))
		self.braille = helper.addItem(wx.CheckBox(generalPage, label=_("Enable &braille messages")))
		self.announceStatus = helper.addItem(wx.CheckBox(generalPage, label=_("Announce when Freebuff starts &working")))
		self.announceCompletion = helper.addItem(wx.CheckBox(generalPage, label=_("Announce when a response &finishes or fails")))
		self.announceChatTitle = helper.addItem(wx.CheckBox(generalPage, label=_("Announce when you switch &chats")))
		self.announceMode = helper.addItem(wx.CheckBox(generalPage, label=_("Announce Code or Chat &mode changes")))
		self.announceSidebar = helper.addItem(wx.CheckBox(generalPage, label=_("Announce sidebar shown or &hidden")))
		self.announceInBackground = helper.addItem(wx.CheckBox(generalPage, label=_("Announce completion while Freebuff is in the &background")))
		self.announceAttention = helper.addItem(wx.CheckBox(generalPage, label=_("Announce permission and approval re&quests")))
		self.enableMessageList = helper.addItem(wx.CheckBox(generalPage, label=_("Enable the native conversation &item list")))
		self.enableChatHistory = helper.addItem(wx.CheckBox(generalPage, label=_("Enable the native &chat history list")))
		self.includeActivityInMessages = helper.addItem(wx.CheckBox(
			generalPage, label=_("Include coding activity when reading the newest &messages"),
		))
		for name in (
			"speech", "braille", "announceStatus", "announceCompletion", "announceChatTitle",
			"announceMode", "announceSidebar", "announceInBackground", "announceAttention",
			"enableMessageList", "enableChatHistory", "includeActivityInMessages",
		):
			getattr(self, name).SetValue(conf[name])
		self.testAnnouncement = helper.addItem(wx.Button(generalPage, label=_("&Test announcement")))
		self.testAnnouncement.Bind(wx.EVT_BUTTON, self._onTestAnnouncement)

		soundsPage, helper = self._addPage(_("Sounds"))
		helper.addItem(wx.StaticText(soundsPage, label=_(
			"Progress sounds mark submitting, thinking, attention, completion and failure. "
			"Choose clicks for the bundled earcons or tones for NVDA beeps."
		)))
		self.progressSounds = helper.addItem(wx.CheckBox(soundsPage, label=_("Play &progress sounds")))
		self.completionSound = helper.addItem(wx.CheckBox(soundsPage, label=_("Play completion and &failure sounds")))
		self.submissionSound = helper.addItem(wx.CheckBox(soundsPage, label=_("Play a sound when a message is &submitted")))
		self.attentionSound = helper.addItem(wx.CheckBox(soundsPage, label=_("Play an attention sound for permission re&quests")))
		self.soundStyle = helper.addLabeledControl(_("Progress sound st&yle:"), wx.Choice, choices=[
			_("Clicks"), _("Tones"),
		])
		self.soundStyle.SetSelection(SOUND_STYLE_CHOICES.index(conf["soundStyle"]))
		self.clickVolume = helper.addLabeledControl(_("Click &volume:"), wx.Choice, choices=[
			_("Soft"), _("Normal"), _("Loud"),
		])
		self.clickVolume.SetSelection(CLICK_VOLUME_CHOICES.index(conf["clickVolume"]))
		self.continuousWorkingClicks = helper.addItem(wx.CheckBox(
			soundsPage, label=_("Play a repeating Working sound while Freebuff is &busy"),
		))
		self.workingIntervalSeconds = helper.addLabeledControl(
			_("Working sound &interval (seconds):"), wx.SpinCtrl,
			min=1, max=300, initial=conf["workingIntervalSeconds"],
		)
		self.workingStartDelaySeconds = helper.addLabeledControl(
			_("&Delay before repeating Working sounds (seconds):"), wx.SpinCtrl,
			min=0, max=60, initial=conf["workingStartDelaySeconds"],
		)
		for name in ("progressSounds", "completionSound", "submissionSound", "attentionSound", "continuousWorkingClicks"):
			getattr(self, name).SetValue(conf[name])
		self.testCompletionSound = helper.addItem(wx.Button(soundsPage, label=_("Test completion sound (&K)")))
		self.testCompletionSound.Bind(wx.EVT_BUTTON, self._onTestCompletionSound)

		advancedPage, helper = self._addPage(_("Advanced"))
		helper.addItem(wx.StaticText(advancedPage, label=_(
			"These options trade responsiveness against how much of the accessibility tree is read. "
			"The defaults work for the tested Freebuff release."
		)))
		self.pollIntervalMs = helper.addLabeledControl(
			_("Status check &interval (milliseconds):"), wx.SpinCtrl,
			min=300, max=3000, initial=conf["pollIntervalMs"],
		)
		self.maxScanNodes = helper.addLabeledControl(
			_("Maximum accessibility &nodes per scan:"), wx.SpinCtrl,
			min=400, max=4000, initial=conf["maxScanNodes"],
		)
		self.redactSensitive = helper.addItem(wx.CheckBox(
			advancedPage, label=_("&Redact likely secrets and user names in copied diagnostics"),
		))
		self.redactSensitive.SetValue(conf["redactSensitive"])
		self.diagnosticLogging = helper.addItem(wx.CheckBox(
			advancedPage, label=_("Write &diagnostic details to the NVDA log"),
		))
		self.diagnosticLogging.SetValue(conf["diagnosticLogging"])
		helper.addItem(wx.StaticText(advancedPage, label=_(
			"Freebuff Desktop Access {version}. This add-on reads Freebuff's accessibility tree; "
			"it does not change Freebuff itself or send conversation data anywhere."
		).format(version=ADDON_VERSION)))

	def _onTestAnnouncement(self, event):
		ui.message(_("Freebuff Desktop Access is working"))

	def _onTestCompletionSound(self, event):
		plugin = getPlugin()
		if plugin is not None:
			plugin.play("completion", ignoreSettings=True)

	def onSave(self):
		conf = _settings()
		conf["speech"] = self.speech.GetValue()
		conf["braille"] = self.braille.GetValue()
		conf["announceStatus"] = self.announceStatus.GetValue()
		conf["announceCompletion"] = self.announceCompletion.GetValue()
		conf["announceChatTitle"] = self.announceChatTitle.GetValue()
		conf["announceMode"] = self.announceMode.GetValue()
		conf["announceSidebar"] = self.announceSidebar.GetValue()
		conf["announceInBackground"] = self.announceInBackground.GetValue()
		conf["announceAttention"] = self.announceAttention.GetValue()
		conf["enableMessageList"] = self.enableMessageList.GetValue()
		conf["enableChatHistory"] = self.enableChatHistory.GetValue()
		conf["includeActivityInMessages"] = self.includeActivityInMessages.GetValue()
		conf["progressSounds"] = self.progressSounds.GetValue()
		conf["completionSound"] = self.completionSound.GetValue()
		conf["submissionSound"] = self.submissionSound.GetValue()
		conf["attentionSound"] = self.attentionSound.GetValue()
		conf["soundStyle"] = SOUND_STYLE_CHOICES[self.soundStyle.GetSelection()]
		conf["clickVolume"] = CLICK_VOLUME_CHOICES[self.clickVolume.GetSelection()]
		conf["continuousWorkingClicks"] = self.continuousWorkingClicks.GetValue()
		conf["workingIntervalSeconds"] = self.workingIntervalSeconds.GetValue()
		conf["workingStartDelaySeconds"] = self.workingStartDelaySeconds.GetValue()
		conf["pollIntervalMs"] = self.pollIntervalMs.GetValue()
		conf["maxScanNodes"] = self.maxScanNodes.GetValue()
		conf["redactSensitive"] = self.redactSensitive.GetValue()
		conf["diagnosticLogging"] = self.diagnosticLogging.GetValue()


class GlobalPlugin(globalPluginHandler.GlobalPlugin):

	def __init__(self):
		global _activePlugin
		super().__init__()
		self._paused = bool(_settings()["paused"])
		self._lastMessage = ""
		self._lastMessageAt = 0.0
		self._lastBackground = ""
		self._lastBackgroundAt = 0.0
		self._backgroundBusy = False
		self._freebuffProcessIDs = set()
		_activePlugin = self
		if FreebuffDesktopAccessSettingsPanel not in NVDASettingsDialog.categoryClasses:
			NVDASettingsDialog.categoryClasses.append(FreebuffDesktopAccessSettingsPanel)
		log.info("%s %s loaded", ADDON_NAME, ADDON_VERSION)

	def terminate(self):
		global _activePlugin
		stopProgressSounds()
		try:
			NVDASettingsDialog.categoryClasses.remove(FreebuffDesktopAccessSettingsPanel)
		except ValueError:
			pass
		if _activePlugin is self:
			_activePlugin = None
		super().terminate()

	def registerProcess(self, processID):
		try:
			self._freebuffProcessIDs.add(int(processID))
		except (TypeError, ValueError):
			pass

	def isFreebuffObject(self, obj):
		appModule = getattr(obj, "appModule", None)
		if getattr(appModule, "appName", "") == "freebuff":
			return True
		try:
			return int(getattr(obj, "processID", -1)) in self._freebuffProcessIDs
		except (TypeError, ValueError):
			return False

	@staticmethod
	def _foregroundIsFreebuff():
		foreground = api.getForegroundObject()
		return bool(foreground is not None and getattr(getattr(foreground, "appModule", None), "appName", "") == "freebuff")

	def _deliver(self, message, speak=True, brailleMessage=None, force=False):
		message = normalize(message)
		if not message and not brailleMessage:
			return
		now = time.monotonic()
		if not force and shouldSuppressDuplicate(message, self._lastMessage, now - self._lastMessageAt, 0.8):
			return
		self._lastMessage, self._lastMessageAt = message, now
		brailleText = brailleMessage if brailleMessage is not None else message
		conf = _settings()
		speak = bool(speak and conf["speech"])
		useBraille = bool(brailleText and conf["braille"])
		try:
			if speak and useBraille:
				ui.message(brailleText)
			elif speak:
				speech.speakMessage(message)
			elif useBraille:
				braille.handler.message(brailleText)
		except Exception:
			log.debugWarning("Freebuff Desktop Access could not deliver an announcement", exc_info=True)

	def report(self, message, force=False):
		self._deliver(message, force=force)

	def play(self, category, message="", ignoreSettings=False):
		conf = _settings()
		if self._paused and not ignoreSettings:
			return
		if not ignoreSettings:
			if category in ("working", "thinking") and not conf["progressSounds"]:
				return
			if category in ("completion", "failure") and not conf["completionSound"]:
				return
			if category == "submission" and not conf["submissionSound"]:
				return
			if category == "attention" and not conf["attentionSound"]:
				return
		try:
			playProgressSound(
				category, message, style=conf["soundStyle"], volume=conf["clickVolume"],
			)
		except Exception:
			log.debugWarning("Freebuff Desktop Access could not play a sound", exc_info=True)

	def togglePause(self):
		self._paused = not self._paused
		_settings()["paused"] = self._paused
		ui.message(_("Freebuff announcements paused") if self._paused else _("Freebuff announcements resumed"))

	def isPaused(self):
		return self._paused

	def announceWorking(self, status="", background=False):
		if self._paused or not _settings()["announceStatus"]:
			return
		category = "thinking" if "think" in normalize(status).casefold() or "reason" in normalize(status).casefold() else "working"
		message = _("Freebuff is thinking") if category == "thinking" else _("Freebuff is working")
		if background:
			message = _("Freebuff started working in the background")
		self._deliver(message)
		self.play(category)

	def announceCompletion(self, elapsed=0, failed=False, background=False):
		if self._paused or not _settings()["announceCompletion"]:
			return
		category = "failure" if failed else "completion"
		if failed:
			message = _("Freebuff reported a problem")
		elif background:
			message = _("Freebuff finished responding in the background")
		elif elapsed and elapsed >= 5:
			message = _("Response complete, {duration}").format(
				duration=formatElapsedDuration(elapsed, _translate),
			)
		else:
			message = _("Response complete")
		self._deliver(message)
		self.play(category, message)

	def announceSubmission(self):
		if self._paused:
			return
		self.play("submission")

	def announceAttention(self):
		if self._paused or not _settings()["announceAttention"]:
			return
		self._deliver(_("Freebuff needs your attention"))
		self.play("attention")

	def announceChatTitle(self, title):
		if self._paused or not _settings()["announceChatTitle"] or not title:
			return
		self._deliver(_("Chat: {title}").format(title=title))
		self.play("chat")

	def announceMode(self, mode):
		if self._paused or not _settings()["announceMode"] or not mode:
			return
		self._deliver(_("{mode} mode").format(mode=mode))
		self.play("mode")

	def announceSidebar(self, shown):
		if self._paused or not _settings()["announceSidebar"]:
			return
		self._deliver(_("Sidebar shown") if shown else _("Sidebar hidden"))

	def _observeBackgroundStatus(self, obj):
		settings = _settings()
		if self._paused or not settings["announceInBackground"]:
			return
		if self._foregroundIsFreebuff():
			return
		if not self.isFreebuffObject(obj):
			return
		name = normalize(getattr(obj, "name", ""))
		if not name or len(name) > 80:
			return
		now = time.monotonic()
		if name == self._lastBackground and now - self._lastBackgroundAt < 4:
			return
		if isCompletionLabel(name):
			self._lastBackground, self._lastBackgroundAt = name, now
			if self._backgroundBusy:
				self._backgroundBusy = False
				self.announceCompletion(background=True, failed="fail" in name.casefold() or "error" in name.casefold())
		elif isWorkingLabel(name):
			self._lastBackground, self._lastBackgroundAt = name, now
			if not self._backgroundBusy:
				self._backgroundBusy = True
				self.announceWorking(name, background=True)

	def event_liveRegionChange(self, obj, nextHandler):
		try:
			self._observeBackgroundStatus(obj)
		finally:
			nextHandler()

	def event_nameChange(self, obj, nextHandler):
		try:
			status = getattr(obj, "role", None)
			roleName = str(getattr(status, "name", status)).upper()
			if roleName in ("STATUSBAR", "TEXT") and adapter.hasClass(obj, adapter.STATUS_CLASS):
				self._observeBackgroundStatus(obj)
		finally:
			nextHandler()

	def event_show(self, obj, nextHandler):
		try:
			if self.isFreebuffObject(obj) and normalize(getattr(obj, "name", "")).casefold() in (
				"allow", "approve", "approve request", "allow once", "always allow",
			):
				if not self._foregroundIsFreebuff():
					self.announceAttention()
		finally:
			nextHandler()
