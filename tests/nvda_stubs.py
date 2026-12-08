"""Minimal NVDA module stubs for importing the add-on outside NVDA."""

import builtins
import re
import sys
import types


def _default(spec):
	match = re.search(r"boolean\(default=(True|False)\)", spec)
	if match:
		return match.group(1) == "True"
	match = re.search(r"integer\(default=(-?\d+)", spec)
	if match:
		return int(match.group(1))
	match = re.search(r"option\([^)]*default='([^']*)'", spec)
	if match:
		return match.group(1)
	match = re.search(r"string\(default='([^']*)'", spec)
	if match:
		return match.group(1)
	return ""


class ConfDict(dict):
	def __init__(self, values):
		super().__init__(values)


class Conf:
	def __init__(self):
		self.spec = {}
		self._sections = {}

	def __getitem__(self, key):
		if key not in self._sections:
			spec = self.spec.get(key, {})
			self._sections[key] = ConfDict({name: _default(value) for name, value in spec.items()})
		return self._sections[key]


class Timer:
	def __init__(self, delay, callback, *args):
		self.delay = delay
		self.callback = callback
		self.args = args
		self.stopped = False

	def Stop(self):
		self.stopped = True


class WxStub(types.ModuleType):
	WXK_ESCAPE = 27
	WXK_RETURN = 13
	WXK_DOWN = 317
	WXK_UP = 316
	ID_CANCEL = 5101
	ID_OK = 5100
	ID_ANY = -1
	NOT_FOUND = -1
	VERTICAL = 1
	HORIZONTAL = 2
	LEFT = 4
	RIGHT = 8
	TOP = 16
	BOTTOM = 32
	EXPAND = 64
	ALL = 128
	LB_SINGLE = 1
	TE_MULTILINE = 2
	TE_READONLY = 4
	EVT_TEXT = object()
	EVT_CHOICE = object()
	EVT_LISTBOX = object()
	EVT_LISTBOX_DCLICK = object()
	EVT_KEY_DOWN = object()
	EVT_BUTTON = object()
	EVT_CHAR_HOOK = object()
	EVT_CLOSE = object()
	EVT_MENU = object()

	class Dialog:
		def __init__(self, *args, **kwargs):
			pass

	class Panel:
		def __init__(self, *args, **kwargs):
			pass

	class BoxSizer:
		def __init__(self, *args, **kwargs):
			pass

		def Add(self, *args, **kwargs):
			pass

	class _Control:
		def __init__(self, *args, **kwargs):
			self._value = False

		def Bind(self, *args, **kwargs):
			pass

		def SetValue(self, value):
			self._value = value

		def GetValue(self):
			return self._value

		def SetSelection(self, value):
			self._selection = value

		def GetSelection(self):
			return getattr(self, "_selection", 0)

		def SetFocus(self):
			pass

	class StaticText(_Control):
		pass

	class TextCtrl(_Control):
		def ChangeValue(self, value):
			self._value = value

	class Choice(_Control):
		pass

	class ListBox(_Control):
		def Set(self, values):
			self._items = list(values)

		def GetCount(self):
			return len(getattr(self, "_items", ()))

		def GetString(self, index):
			return self._items[index]

	class Button(_Control):
		pass

	class CheckBox(_Control):
		pass

	class SpinCtrl(_Control):
		pass

	class Notebook(_Control):
		def AddPage(self, *args, **kwargs):
			pass

	class Menu:
		def Append(self, *args, **kwargs):
			return object()

		def Bind(self, *args, **kwargs):
			pass

		def Destroy(self):
			pass

	def __getattr__(self, name):
		if name.startswith("EVT_") or name.startswith("WXK_"):
			return object()
		raise AttributeError(name)


def install():
	"""Install stubs for modules NVDA provides. Returns the created modules."""
	created = {}

	def module(name, **attributes):
		item = types.ModuleType(name)
		item.__dict__.update(attributes)
		sys.modules[name] = item
		created[name] = item
		return item

	def initTranslation():
		builtins._ = lambda text: text

	module("addonHandler", initTranslation=initTranslation)
	module("logHandler", log=types.SimpleNamespace(
		info=lambda *a, **k: None,
		debug=lambda *a, **k: None,
		debugWarning=lambda *a, **k: None,
		error=lambda *a, **k: None,
	))
	module("api", getForegroundObject=lambda: None, copyToClip=lambda *a, **k: None)
	module("braille", handler=types.SimpleNamespace(message=lambda *a, **k: None))
	module("speech", speakMessage=lambda *a, **k: None)
	module("ui", message=lambda *a, **k: None, browseableMessage=lambda *a, **k: None)
	module("nvwave", playWaveFile=lambda *a, **k: None)
	module("tones", beep=lambda *a, **k: None)

	conf = Conf()
	module("config", conf=conf)

	class AppModule:
		def __init__(self, *args, **kwargs):
			self.processID = 4242

		def terminate(self):
			pass

	module("appModuleHandler", AppModule=AppModule, registerExecutableWithAppModule=lambda *a, **k: None)

	class GlobalPlugin:
		def __init__(self):
			pass

		def terminate(self):
			pass

	module("globalPluginHandler", GlobalPlugin=GlobalPlugin)

	guiModule = module("gui", mainFrame=types.SimpleNamespace(prePopup=lambda: None, postPopup=lambda: None))
	guiHelper = module("gui.guiHelper", BoxSizerHelper=type("BoxSizerHelper", (), {
		"__init__": lambda self, *a, **k: None,
		"addItem": lambda self, item, *a, **k: item,
		"addLabeledControl": lambda self, *a, **k: a[-1]() if False else types.SimpleNamespace(
			SetSelection=lambda *a: None, GetSelection=lambda: 0, GetValue=lambda: 0,
		),
	}))
	guiModule.guiHelper = guiHelper

	class SettingsPanel:
		def __init__(self, *args, **kwargs):
			pass

	class NVDASettingsDialog:
		categoryClasses = []

	settingsDialogs = module(
		"gui.settingsDialogs",
		SettingsPanel=SettingsPanel,
		NVDASettingsDialog=NVDASettingsDialog,
	)
	guiModule.settingsDialogs = settingsDialogs

	def script(**kwargs):
		def decorator(function):
			return function
		return decorator

	module("scriptHandler", script=script, getLastScriptRepeatCount=lambda: 0)

	wxModule = WxStub("wx")
	wxModule.CallLater = Timer
	sys.modules["wx"] = wxModule
	created["wx"] = wxModule
	return created


def uninstall(created):
	for name in created:
		sys.modules.pop(name, None)
