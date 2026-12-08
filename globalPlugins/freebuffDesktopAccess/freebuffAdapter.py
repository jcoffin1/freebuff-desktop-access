"""Traverse the Freebuff desktop accessibility tree.

This module deliberately imports no NVDA modules.  It works with NVDAObjects by
duck typing (``name``, ``role``, ``states``, ``children``, ``IA2Attributes``,
``setFocus`` and ``doAction``), so the same code can be exercised with small
fake objects in the test suite.
"""

from collections import deque

try:
	from .core import (
		ATTENTION_BUTTON_LABELS, CHAT_KIND, COMPOSER_LABELS, DICTATION_LABELS, KNOWN_COMPOSER_BUTTONS,
		MODE_LABELS, NEW_CHAT_LABELS, SEARCH_LABELS, SIDEBAR_TOGGLE_LABELS, STOP_LABELS,
		STOP_DICTATION_LABELS, WORKSPACE_TOGGLE_LABELS, blockKindFromLabel, chatTitleFromDocumentName,
		conversationOutlineHtml, filterConversationItems, isActivityKind, isComposerLabel, isUiText,
		normalize, sidebarToggleState, uniqueNames,
	)
except ImportError:  # Loaded directly by the tests.
	from core import (
		ATTENTION_BUTTON_LABELS, CHAT_KIND, COMPOSER_LABELS, DICTATION_LABELS, KNOWN_COMPOSER_BUTTONS,
		MODE_LABELS, NEW_CHAT_LABELS, SEARCH_LABELS, SIDEBAR_TOGGLE_LABELS, STOP_LABELS,
		STOP_DICTATION_LABELS, WORKSPACE_TOGGLE_LABELS, blockKindFromLabel, chatTitleFromDocumentName,
		conversationOutlineHtml, filterConversationItems, isActivityKind, isComposerLabel, isUiText,
		normalize, sidebarToggleState, uniqueNames,
	)

DOCUMENT_ID = "RootWebArea"
CHAT_PANE_CLASS = "workspace-thread"
CHAT_PANE_ID_PREFIX = "workspace-chat-"
SIDEBAR_CLASS = "project-sidebar"
COMPOSER_CLASS = "composer-input"
TURN_CLASS = "workspace-turn"
USER_MESSAGE_CLASS = "workspace-user-message"
ASSISTANT_MESSAGE_CLASS = "workspace-response"
STATUS_CLASS = "fb-response-loading"
THREAD_BUTTON_CLASS = "sidebar-thread-select"
PROJECT_CLASS = "workspace-sidebar-project"
MODE_OPTION_CLASS = "workspace-mode-toggle-option"
SIDEBAR_TOGGLE_CLASS = "workspace-sidebar-toggle"
NEW_CHAT_CLASS = "sidebar-new-chat"
SEARCH_CLASS = "workspace-search-button"

DEFAULT_MAX_DEPTH = 18
DEFAULT_MAX_NODES = 1600


def roleName(obj):
	"""Return an upper-case role name such as ``BUTTON`` or ``TEXT``."""
	role = getattr(obj, "role", "")
	return str(getattr(role, "name", role) or "").upper()


def classNames(obj):
	"""Return the DOM class attribute of a Chromium object, or ``""``."""
	try:
		attributes = getattr(obj, "IA2Attributes", None) or {}
		value = attributes.get("class") if hasattr(attributes, "get") else ""
		if not value:
			element = getattr(obj, "UIAElement", None)
			if element is not None:
				value = element.CurrentClassName
		return " ".join(str(value or "").split())
	except Exception:
		return ""


def hasClass(obj, className):
	return className in classNames(obj).split()


def identifier(obj):
	try:
		return str(getattr(obj, "identifier", "") or getattr(obj, "automationId", "") or "")
	except Exception:
		return ""


def isInvisible(obj):
	"""Return whether an object is hidden, off screen or otherwise not present."""
	if getattr(obj, "isInvisible", False):
		return True
	if getattr(obj, "isOffscreen", False):
		return True
	try:
		for state in getattr(obj, "states", ()) or ():
			if str(getattr(state, "name", state)).upper() in ("INVISIBLE", "OFFSCREEN", "DEFUNCT"):
				return True
	except Exception:
		pass
	return False


def isSelected(obj):
	try:
		for state in getattr(obj, "states", ()) or ():
			if str(getattr(state, "name", state)).upper() in ("SELECTED", "CHECKED", "PRESSED"):
				return True
	except Exception:
		pass
	return False


def childrenOf(obj):
	try:
		return tuple(getattr(obj, "children", ()) or ())
	except Exception:
		return ()


def descendants(root, maxDepth=DEFAULT_MAX_DEPTH, maxNodes=DEFAULT_MAX_NODES, prune=None):
	"""Yield ``(object, depth)`` breadth first, bounded in depth and node count."""
	if root is None:
		return
	queue = deque(((root, 0),))
	visited = 0
	while queue and visited < maxNodes:
		obj, depth = queue.popleft()
		visited += 1
		yield obj, depth
		if depth >= maxDepth:
			continue
		try:
			if prune is not None and prune(obj):
				continue
		except Exception:
			pass
		for child in childrenOf(obj):
			queue.append((child, depth + 1))


def findAll(root, predicate, maxDepth=DEFAULT_MAX_DEPTH, maxNodes=DEFAULT_MAX_NODES):
	matches = []
	for obj, depth in descendants(root, maxDepth, maxNodes):
		try:
			if predicate(obj):
				matches.append(obj)
		except Exception:
			continue
	return tuple(matches)


def findFirst(root, predicate, maxDepth=DEFAULT_MAX_DEPTH, maxNodes=DEFAULT_MAX_NODES):
	for obj, depth in descendants(root, maxDepth, maxNodes):
		try:
			if predicate(obj):
				return obj
		except Exception:
			continue
	return None


def topLevelMatches(root, predicate, maxDepth=DEFAULT_MAX_DEPTH, maxNodes=DEFAULT_MAX_NODES):
	"""Find matches without descending into an object that already matched."""
	matches = []
	for obj, depth in descendants(
		root, maxDepth, maxNodes,
		prune=lambda candidate: bool(matches and candidate is not root and predicate(candidate)),
	):
		try:
			if predicate(obj):
				matches.append(obj)
		except Exception:
			continue
	return tuple(matches)


def isDocument(obj):
	return roleName(obj) == "DOCUMENT"


def findDocument(window):
	"""Return the outer Freebuff web document for a window."""
	if window is None:
		return None
	if isDocument(window):
		return window
	documents = findAll(window, isDocument, maxDepth=10, maxNodes=200)
	for document in documents:
		if identifier(document) == DOCUMENT_ID or normalize(getattr(document, "name", "")) == normalize(getattr(window, "name", "")):
			return document
	return documents[0] if documents else None


def findChatPane(document, maxNodes=900):
	"""Return the open thread's pane, which carries the chat title."""
	if document is None:
		return None
	pane = findFirst(
		document,
		lambda obj: CHAT_PANE_CLASS in classNames(obj).split()
		or identifier(obj).startswith(CHAT_PANE_ID_PREFIX),
		maxDepth=14, maxNodes=maxNodes,
	)
	return pane


def findSidebar(document):
	if document is None:
		return None
	return findFirst(document, lambda obj: SIDEBAR_CLASS in classNames(obj).split(), maxDepth=12, maxNodes=700)


def findComposer(document):
	"""Return Freebuff's message editor."""
	if document is None:
		return None
	composer = findFirst(
		document,
		lambda obj: COMPOSER_CLASS in classNames(obj).split(),
		maxDepth=18, maxNodes=1800,
	)
	if composer is not None:
		return composer
	return findFirst(
		document,
		lambda obj: roleName(obj) == "EDIT" and (
			isComposerLabel(getattr(obj, "name", ""))
			or isComposerLabel(getattr(obj, "placeholder", ""))
			or isComposerLabel(getattr(obj, "description", ""))
		),
		maxDepth=18, maxNodes=1800,
	)


def findStatusObject(document):
	if document is None:
		return None
	return findFirst(document, lambda obj: STATUS_CLASS in classNames(obj).split(), maxDepth=16, maxNodes=1400)


def statusText(document):
	status = findStatusObject(document)
	return normalize(getattr(status, "name", "")) if status is not None else ""


def findStopButton(document):
	if document is None:
		return None
	labels = {normalize(label).casefold() for label in STOP_LABELS}
	return findFirst(
		document,
		lambda obj: roleName(obj) == "BUTTON"
		and normalize(getattr(obj, "name", "")).casefold() in labels
		and not isInvisible(obj),
		maxDepth=18, maxNodes=1800,
	)


def isBusy(document):
	"""Return whether Freebuff is currently producing a response."""
	return findStopButton(document) is not None or bool(statusText(document))


def modeOptions(document):
	"""Return ``(name, selected, object)`` for the Chat and Code mode controls."""
	if document is None:
		return ()
	options = []
	for obj in findAll(document, lambda item: MODE_OPTION_CLASS in classNames(item).split(), maxDepth=10, maxNodes=500):
		name = normalize(getattr(obj, "name", ""))
		if name.casefold() in MODE_LABELS:
			options.append((name, isSelected(obj), obj))
	return tuple(options)


def selectedMode(document):
	for name, selected, obj in modeOptions(document):
		if selected:
			return name
	return ""


def otherModeControl(document):
	for name, selected, obj in modeOptions(document):
		if not selected:
			return obj
	return None


def findButton(root, labels, maxDepth=DEFAULT_MAX_DEPTH, maxNodes=DEFAULT_MAX_NODES):
	"""Find the first visible button whose name matches one of ``labels``."""
	wanted = {normalize(label).casefold() for label in labels}
	return findFirst(
		root,
		lambda obj: roleName(obj) == "BUTTON"
		and normalize(getattr(obj, "name", "")).casefold() in wanted
		and not isInvisible(obj),
		maxDepth=maxDepth, maxNodes=maxNodes,
	)


def findButtonContaining(root, words, maxDepth=DEFAULT_MAX_DEPTH, maxNodes=DEFAULT_MAX_NODES):
	"""Find a button whose name contains all of the given words."""
	needles = tuple(word.casefold() for word in words)
	return findFirst(
		root,
		lambda obj: roleName(obj) == "BUTTON"
		and all(needle in normalize(getattr(obj, "name", "")).casefold() for needle in needles)
		and not isInvisible(obj),
		maxDepth=maxDepth, maxNodes=maxNodes,
	)


def findNewChatButton(document):
	return findFirst(
		document,
		lambda obj: roleName(obj) == "BUTTON"
		and (
			NEW_CHAT_CLASS in classNames(obj).split()
			or normalize(getattr(obj, "name", "")).casefold() in NEW_CHAT_LABELS
		)
		and not isInvisible(obj),
		maxDepth=12, maxNodes=800,
	)


def findSearchButton(document):
	return findFirst(
		document,
		lambda obj: roleName(obj) == "BUTTON"
		and (
			SEARCH_CLASS in classNames(obj).split()
			or normalize(getattr(obj, "name", "")).casefold() in SEARCH_LABELS
		)
		and not isInvisible(obj),
		maxDepth=12, maxNodes=800,
	)


def findSidebarToggle(document):
	if document is None:
		return None
	return findFirst(
		document,
		lambda obj: roleName(obj) == "BUTTON" and (
			SIDEBAR_TOGGLE_CLASS in classNames(obj).split()
			or normalize(getattr(obj, "name", "")).casefold() in SIDEBAR_TOGGLE_LABELS
		),
		maxDepth=10, maxNodes=600,
	)


def sidebarShown(document):
	return sidebarToggleState(getattr(findSidebarToggle(document), "name", ""))


def findWorkspaceToggle(document, name):
	labels = WORKSPACE_TOGGLE_LABELS.get(name, ())
	return findButton(document, labels, maxDepth=10, maxNodes=600)


def findDictationButton(document):
	button = findButton(document, DICTATION_LABELS, maxDepth=16, maxNodes=1500)
	if button is not None:
		return button, True
	button = findButton(document, STOP_DICTATION_LABELS, maxDepth=16, maxNodes=1500)
	return (button, False) if button is not None else (None, False)


def findChats(document):
	"""Return visible sidebar chat buttons in tree order."""
	if document is None:
		return ()
	buttons = findAll(
		document,
		lambda obj: roleName(obj) == "BUTTON"
		and THREAD_BUTTON_CLASS in classNames(obj).split()
		and not isInvisible(obj),
		maxDepth=14, maxNodes=1200,
	)
	return tuple(button for button in buttons if normalize(getattr(button, "name", "")))


def chatTitles(document):
	return tuple(normalize(getattr(button, "name", "")) for button in findChats(document))


def findProjects(document):
	"""Return project containers in the sidebar."""
	if document is None:
		return ()
	projects = findAll(
		document,
		lambda obj: PROJECT_CLASS in classNames(obj).split() and not isInvisible(obj),
		maxDepth=12, maxNodes=900,
	)
	return tuple(project for project in projects if normalize(getattr(project, "name", "")))


def findFirstProjectButton(document):
	projects = findProjects(document)
	for project in projects:
		button = findFirst(project, lambda obj: roleName(obj) == "BUTTON" and not isInvisible(obj), maxDepth=4, maxNodes=60)
		if button is not None:
			return button
	return None


def chatTitle(document):
	"""Return the open chat's title."""
	pane = findChatPane(document)
	if pane is not None:
		title = normalize(getattr(pane, "name", ""))
		if title:
			return title
	return chatTitleFromDocumentName(getattr(document, "name", ""))


def iterTurns(document, maxNodes=1400):
	"""Return top-level conversation turn containers in order."""
	pane = findChatPane(document, maxNodes) or document
	if pane is None:
		return ()
	return topLevelMatches(pane, lambda obj: TURN_CLASS in classNames(obj).split(), maxDepth=12, maxNodes=maxNodes)


def turnSpeaker(obj):
	classes = classNames(obj).split()
	if USER_MESSAGE_CLASS in classes:
		return "user"
	if ASSISTANT_MESSAGE_CLASS in classes:
		return "assistant"
	return ""


def turnSides(turn):
	"""Return ``(speaker, object)`` groups inside one turn, in reading order."""
	sides = []
	for obj in findAll(turn, lambda item: bool(turnSpeaker(item)), maxDepth=5, maxNodes=120):
		speaker = turnSpeaker(obj)
		if speaker:
			sides.append((speaker, obj))
	if sides:
		return tuple(sides)
	speaker = turnSpeaker(turn)
	return ((speaker, turn),) if speaker else ()


def turnBlocks(obj, speaker="", maxNodes=800):
	"""Split one side of a turn into chat prose and coding-activity blocks.

	Consecutive text becomes one chat message.  Command, search, file and tool
	controls become their own block so they can be read, counted and navigated
	separately instead of being mixed into the assistant's prose.
	"""
	activities = []
	parts = []
	previous = ""

	def prune(item):
		if item is not obj and TURN_CLASS in classNames(item).split():
			return True
		return roleName(item) in ("BUTTON", "IMAGE", "STATUSBAR", "PROGRESSBAR", "EDIT")

	for item, depth in descendants(obj, maxDepth=14, maxNodes=maxNodes, prune=prune):
		role = roleName(item)
		if role == "BUTTON":
			name = normalize(getattr(item, "name", ""))
			if not name:
				continue
			if speaker == "user":
				continue
			kind = blockKindFromLabel(name, classNames(item))
			if isActivityKind(kind):
				activities.append((kind, name))
			continue
		if role not in ("TEXT", "STATICTEXT", "LINK", "HEADING", "LISTITEM", "PARAGRAPH"):
			continue
		text = normalize(getattr(item, "name", "") or getattr(item, "value", ""))
		if not text:
			continue
		if speaker != "user" and isUiText(text):
			continue
		if text == previous:
			continue
		parts.append(text)
		previous = text
	blocks = []
	message = normalize(" ".join(parts))
	if message:
		blocks.append((CHAT_KIND, message))
	if speaker != "user":
		blocks.extend(activities)
	return tuple(blocks)


def turnText(obj, speaker="", maxNodes=800):
	"""Return only the chat prose of a turn, without commands or tool output."""
	return normalize(" ".join(text for kind, text in turnBlocks(obj, speaker, maxNodes) if kind == CHAT_KIND))


def conversationItems(document, maxItems=400, maxNodes=1400):
	"""Return ``(speaker, kind, text, object)`` for every visible block, in order."""
	items = []
	for turn in iterTurns(document, maxNodes):
		for speaker, side in turnSides(turn):
			for kind, text in turnBlocks(side, speaker):
				if not text:
					continue
				items.append((speaker, kind, text, side))
				if len(items) >= maxItems:
					return tuple(items)
	return tuple(items)


def chatMessageItems(document, maxItems=200, maxNodes=1400):
	"""Return only chat-message blocks from the open conversation."""
	return filterConversationItems(conversationItems(document, maxItems, maxNodes), "messages")


def activityItems(document, maxItems=200, maxNodes=1400):
	"""Return only coding-activity blocks from the open conversation."""
	return filterConversationItems(conversationItems(document, maxItems, maxNodes), "activity")


def messageObjects(document, maxMessages=200, maxNodes=1400):
	"""Return ``(speaker, text, object)`` for each visible chat message."""
	messages = []
	for turn in iterTurns(document, maxNodes):
		for speaker, side in turnSides(turn):
			text = turnText(side, speaker)
			if text:
				messages.append((speaker, text, side))
			if len(messages) >= maxMessages:
				return tuple(messages)
	return tuple(messages)


def messages(document, maxMessages=200, maxNodes=1400):
	return tuple((speaker, text) for speaker, text, obj in messageObjects(document, maxMessages, maxNodes))


def latestAssistantMessage(document, maxNodes=1400):
	for speaker, text, obj in reversed(messageObjects(document, 200, maxNodes)):
		if speaker == "assistant":
			return speaker, text, obj
	return None


def conversationOutline(document, maxNodes=1400):
	"""Return browseable HTML with a heading for every message and coding action."""
	items = conversationItems(document, maxNodes=maxNodes)
	return conversationOutlineHtml(chatTitle(document), items)


def attachments(document):
	"""Return names of controls in the composer toolbar that look like files."""
	composer = findComposer(document)
	if composer is None:
		return ()
	container = composer
	for _ in range(5):
		parent = getattr(container, "parent", None)
		if parent is None:
			break
		container = parent
		if findButton(container, ("attach files",), maxDepth=4, maxNodes=80) is not None:
			break
	names = []
	for button in findAll(container, lambda obj: roleName(obj) == "BUTTON" and not isInvisible(obj), maxDepth=6, maxNodes=160):
		name = normalize(getattr(button, "name", ""))
		lower = name.casefold()
		if not name or lower in KNOWN_COMPOSER_BUTTONS or lower in ("send", "send message"):
			continue
		if isUiText(name):
			continue
		names.append(name)
	seen = set()
	unique = []
	for name in names:
		key = name.casefold()
		if key not in seen:
			seen.add(key)
			unique.append(name)
	return tuple(unique)


def composerContext(document):
	"""Return the model and run-location labels shown beside the composer."""
	composer = findComposer(document)
	if composer is None:
		return ()
	root = composer
	for _ in range(4):
		root = getattr(root, "parent", None) or root
	buttons = findAll(root, lambda obj: roleName(obj) == "BUTTON" and not isInvisible(obj), maxDepth=6, maxNodes=160)
	values = []
	for button in buttons:
		name = normalize(getattr(button, "name", ""))
		lower = name.casefold()
		if lower.startswith(("model and reasoning", "run location:", "model:")):
			values.append(name)
	return tuple(values)


def attentionControls(document):
	"""Return visible permission buttons that may need the user's decision."""
	if document is None:
		return ()
	wanted = set(ATTENTION_BUTTON_LABELS)
	controls = []
	for button in findAll(document, lambda obj: roleName(obj) == "BUTTON" and not isInvisible(obj), maxDepth=18, maxNodes=1600):
		if normalize(getattr(button, "name", "")).casefold() in wanted:
			controls.append(button)
	return tuple(controls)


def focus(obj):
	"""Move NVDA focus to an object, trying the least invasive route first."""
	if obj is None:
		return False
	try:
		obj.setFocus()
		return True
	except Exception:
		pass
	try:
		obj.doAction()
		return True
	except Exception:
		return False


def focusFirstFocusable(root, maxDepth=10, maxNodes=200):
	"""Focus the first visible, keyboard-focusable element below ``root``."""
	for obj, depth in descendants(root, maxDepth=maxDepth, maxNodes=maxNodes):
		if isInvisible(obj):
			continue
		if roleName(obj) in ("TEXT", "LINK", "BUTTON", "EDIT", "RADIOBUTTON"):
			if focus(obj):
				return True
	return False


def activate(obj):
	"""Invoke a control's default action."""
	if obj is None:
		return False
	try:
		obj.doAction()
		return True
	except Exception:
		return False


def visibleButtons(root, maxDepth=DEFAULT_MAX_DEPTH, maxNodes=DEFAULT_MAX_NODES):
	return tuple(
		obj for obj in findAll(
			root,
			lambda item: roleName(item) == "BUTTON" and not isInvisible(item),
			maxDepth=maxDepth, maxNodes=maxNodes,
		)
	)


def buttonNames(root, maxDepth=DEFAULT_MAX_DEPTH, maxNodes=DEFAULT_MAX_NODES):
	return uniqueNames(visibleButtons(root, maxDepth, maxNodes))


def describe(document, maxNodes=1400):
	"""Return safe diagnostic facts about the current document."""
	pane = findChatPane(document, maxNodes)
	status = statusText(document)
	return {
		"title": chatTitle(document),
		"documentName": normalize(getattr(document, "name", "")) if document is not None else "",
		"chatPane": bool(pane),
		"sidebar": bool(findSidebar(document)),
		"composer": bool(findComposer(document)),
		"busy": isBusy(document),
		"status": status,
		"mode": selectedMode(document),
		"turns": len(iterTurns(document, maxNodes)),
		"messages": len(messages(document, maxNodes=maxNodes)),
		"chats": len(findChats(document)),
		"projects": len(findProjects(document)),
		"sidebarShown": sidebarShown(document),
	}
