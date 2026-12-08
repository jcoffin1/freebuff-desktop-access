"""Pure, NVDA-independent helpers for Freebuff Desktop Access.

Everything in this module can be imported and tested without NVDA. The UI
traversal lives in freebuffAdapter.py, and the NVDA integration lives in
__init__.py and appModules/freebuff.py.
"""

import html
import re

ADDON_NAME = "Freebuff Desktop Access"
ADDON_VERSION = "2026.1.0"

# Freebuff interface wording. Freebuff renames controls between releases, so
# when a command stops working after an app update, check this list first.
COMPOSER_LABELS = (
	"message freebuff",
	"type a message - added to the queue",
)
NEW_CHAT_LABELS = ("new chat", "new conversation")
SEARCH_LABELS = ("search",)
STOP_LABELS = (
	"stop response",
	"stop generating",
	"stop",
	"cancel",
	"cancel response",
)
SEND_LABELS = ("send message", "send", "send prompt")
SIDEBAR_TOGGLE_LABELS = (
	"collapse left sidebar",
	"expand left sidebar",
	"show sidebar",
	"hide sidebar",
)
MODE_LABELS = ("code", "chat")
WORKSPACE_TOGGLE_LABELS = {
	"overview": ("toggle overview",),
	"terminal": ("toggle terminal",),
	"files": ("toggle files",),
	"rightPanel": ("toggle right panel",),
}
DICTATION_LABELS = ("start dictation", "start voice input", "dictate")
STOP_DICTATION_LABELS = ("stop dictation", "stop voice input", "stop listening")
ATTENTION_BUTTON_LABELS = (
	"allow",
	"allow once",
	"always allow",
	"approve",
	"approve request",
	"accept",
	"deny",
	"reject",
	"decline",
)
KNOWN_COMPOSER_BUTTONS = {
	"attach files", "model and reasoning", "start dictation", "stop dictation",
	"stop response", "send message", "send", "add files and more",
	"run location: local", "run location: cloud", "toggle files",
}
UI_TEXT_EXACT = {
	"working", "thinking", "response complete", "stopped", "cancelled", "canceled",
	"copy message", "edit prompt", "copy", "retry", "good response", "bad response",
	"more", "share", "open chat", "settings", "account", "home", "buffy", "more",
	"collapse left sidebar", "expand left sidebar", "back", "forward",
	"new chat", "new project", "search", "projects and chats", "projects",
	"chat layout", "app navigation", "workspace mode", "navigation history",
	"right panel", "chat pane", "conversation turn", "your message",
	"freebuff response", "getting started progress", "checklist options",
	"expand checklist", "model and reasoning", "attach files", "start dictation",
	"stop dictation", "stop response", "send message",
}
UI_TEXT_PATTERNS = (
	re.compile(r"(?i)^(?:today|yesterday)\s+\d{1,2}:\d{2}(?:\s*[ap]m)?$"),
	re.compile(r"(?i)^(?:working|worked|thinking|thought)\s+(?:for|about)\s+.+$"),
	re.compile(r"(?i)^for\s+\d+(?:\s*[hms]|\s*(?:hours?|minutes?|seconds?)).*$"),
	re.compile(r"(?i)^edited\s+\d+\s+files?$"),
	re.compile(r"(?i)^\d+\s+files?\s+changed$"),
	re.compile(r"(?i)^step\s+\d+\s*/\s*\d+$"),
	re.compile(r"(?i)^(?:reasoning|analysis)\s+(?:for|\.\.\.)"),
	re.compile(r"(?i)^\d+\s+days?\s+streak.*$"),
)

TONE_PATTERNS = {
	"thinking": ((392, 45), (440, 45)),
	"working": ((440, 45),),
	"submission": ((523, 40), (659, 50), (784, 65)),
	"completion": ((659, 55), (784, 55), (988, 85)),
	"failure": ((659, 65), (523, 65), (392, 100)),
	"attention": ((784, 70), (988, 100)),
	"chat": ((523, 40), (659, 50)),
	"mode": ((494, 40), (587, 50)),
	"other": ((392, 50),),
}

SOUND_CATEGORIES = frozenset(TONE_PATTERNS)


def normalize(value):
	"""Collapse whitespace in an accessible name or message."""
	return " ".join(str(value or "").split())


def folded(value):
	return normalize(value).casefold()


def isComposerLabel(label):
	"""Return whether an edit's name or placeholder is Freebuff's composer."""
	text = folded(label)
	return bool(text) and any(text == candidate or text.startswith(candidate) for candidate in COMPOSER_LABELS)


def isUiText(value):
	"""Return whether accessible text is Freebuff chrome rather than message text."""
	text = normalize(value)
	if not text:
		return True
	lower = text.casefold()
	if lower in UI_TEXT_EXACT:
		return True
	if lower.startswith(("workspace for ", "conversation turn", "freebuff response", "your message")):
		return True
	return any(pattern.match(text) for pattern in UI_TEXT_PATTERNS)


def isFailureText(value):
	"""Return whether text reports failure, error or cancellation.

	Zero counts such as "0 errors" or "no failures" report success.
	"""
	text = folded(value)
	text = re.sub(r"\b(?:0|no|zero)\s+(?:errors?|failures?|failed)\b", "", text)
	return any(word in text for word in ("fail", "error", "cancel", "cancelled", "canceled"))


def isWorkingLabel(value):
	text = folded(value)
	return text.startswith(("working", "thinking", "processing", "preparing", "reasoning"))


def isCompletionLabel(value):
	text = folded(value)
	return text.startswith((
		"response complete", "finished", "completed", "done", "stopped",
		"cancelled", "canceled", "failed", "error",
	))


def statusCategory(value):
	"""Classify a Freebuff status label into a sound/announcement category."""
	text = folded(value)
	if not text:
		return ""
	if text.startswith(("permission", "approval", "allow", "needs your", "requires your", "waiting for approval")):
		return "attention"
	if isFailureText(text):
		return "failure"
	if text.startswith(("response complete", "finished", "completed", "done")):
		return "completion"
	if text.startswith(("stopped", "cancelled", "canceled")):
		return "completion"
	if text.startswith(("working", "processing", "preparing")):
		return "working"
	if text.startswith(("thinking", "reasoning")):
		return "thinking"
	if text.startswith(("waiting", "paused")):
		return "attention"
	return ""


def statusDetails(value):
	"""Return ``(category, short message)`` for a status label."""
	category = statusCategory(value)
	if not category:
		return "", ""
	text = normalize(value)
	if category == "attention":
		return category, "Needs your attention"
	if category == "failure":
		return category, "Freebuff reported a problem"
	if category == "completion":
		return category, "Response complete"
	if category == "thinking":
		return category, "Thinking"
	return category, "Working"


def elapsedSeconds(value):
	"""Return total elapsed seconds from labels such as "Working for 1m 30s"."""
	text = normalize(value)
	match = re.search(
		r"(?i)(?:(?P<hours>\d+)\s*h(?:ours?|rs?)?\s+)?"
		r"(?:(?P<minutes>\d+)\s*m(?:in(?:ute)?s?)?\s+)?"
		r"(?P<seconds>\d+)\s*s(?:ec(?:ond)?s?)?\b",
		text,
	)
	if not match:
		return None
	return (
		int(match.group("hours") or 0) * 3600
		+ int(match.group("minutes") or 0) * 60
		+ int(match.group("seconds"))
	)


def formatElapsedDuration(totalSeconds, translate=lambda text: text):
	"""Format elapsed seconds as compact, speech-friendly hours, minutes, seconds."""
	totalSeconds = max(0, int(round(float(totalSeconds or 0))))
	hours, remainder = divmod(totalSeconds, 3600)
	minutes, seconds = divmod(remainder, 60)
	parts = []
	if hours:
		parts.append(translate("{count} hour" if hours == 1 else "{count} hours").format(count=hours))
	if minutes:
		parts.append(translate("{count} minute" if minutes == 1 else "{count} minutes").format(count=minutes))
	if seconds or not parts:
		parts.append(translate("{count} second" if seconds == 1 else "{count} seconds").format(count=seconds))
	return " ".join(parts)


def currentActivitySummary(busy, elapsed=0, translate=lambda text: text):
	"""Return a short status line for the repeat-status command."""
	if not busy:
		return translate("Freebuff is idle")
	if elapsed:
		return translate("Freebuff is working, {duration}").format(
			duration=formatElapsedDuration(elapsed, translate),
		)
	return translate("Freebuff is working")


def speakerLabel(speaker, translate=lambda text: text):
	return translate("You") if speaker == "user" else translate("Freebuff")


def messageForSpeech(speaker, text, translate=lambda text: text):
	return translate("{speaker}: {text}").format(
		speaker=speakerLabel(speaker, translate), text=normalize(text),
	)


def redactSensitive(value):
	"""Redact likely secrets and personal path names from diagnostic output."""
	text = normalize(value)
	text = re.sub(r"(?i)(https?://[^\s?]+)\?\S+", r"\1?[query redacted]", text)
	text = re.sub(r"(?i)\b[\w.-]+@[\w.-]+\.[a-z]{2,}\b", "[email redacted]", text)
	secret = r'''(?:"[^"]*"|'[^']*'|[^\s;]+)'''
	text = re.sub(
		r"(?i)\b(api[_-]?key|token|secret|password|passwd|pwd|authorization)\s*[:=]\s*" + secret,
		r"\1=[redacted]", text,
	)
	text = re.sub(
		r"(?i)(--?(?:api[_-]?key|token|secret|password|passwd|pwd|authorization))\s+" + secret,
		r"\1 [redacted]", text,
	)
	text = re.sub(r"(?i)(C:\\Users\\)[^\\]+", r"\1[user]", text)
	text = re.sub(r"(?i)(/home/|/users/)[^/\s]+", r"\1[user]", text)
	text = re.sub(r"(?i)\b(bearer)\s+[a-z0-9._~+/-]+=*", r"\1 [redacted]", text)
	return text


def truncateText(value, limit=500, ellipsis="\u2026"):
	"""Bound a spoken or copied message without cutting mid-word when possible."""
	text = normalize(value)
	limit = max(1, int(limit or 1))
	if len(text) <= limit:
		return text
	cut = text[:limit]
	space = cut.rfind(" ")
	if space >= limit // 2:
		cut = cut[:space]
	return cut.rstrip(" ,;:") + ellipsis


def mergeMessages(existing, incoming):
	"""Merge a fresh transcript snapshot with the previous cache.

	Freebuff renders only part of a long conversation.  When the new snapshot
	overlaps the old one, keep the earlier turns; otherwise use the snapshot.
	"""
	existing = tuple(existing or ())
	incoming = tuple(incoming or ())
	if not incoming:
		return existing
	if not existing:
		return incoming
	for start in range(len(existing)):
		count = min(len(existing) - start, len(incoming))
		if existing[start:start + count] == incoming[:count]:
			return existing[:start] + incoming
	return incoming


def messageAtPosition(messages, position):
	"""Return a message counted newest-first, or ``None``."""
	try:
		position = int(position)
	except (TypeError, ValueError):
		return None
	messages = tuple(messages or ())
	if position < 1 or position > len(messages):
		return None
	return messages[-position]


def copyTextForMessage(message):
	"""Return the text to put on the clipboard for one ``(speaker, text)`` item."""
	if not message:
		return ""
	return normalize(message[1])


def brailleSummary(value, limit=120):
	"""Return a bounded Braille-friendly summary."""
	text = normalize(value)
	if len(text) <= limit:
		return text
	return text[: max(1, limit - 1)].rstrip() + "\u2026"


def shouldSuppressDuplicate(message, previous, elapsed, window=1.0):
	"""Return whether an identical announcement just occurred."""
	return bool(
		message
		and message == previous
		and 0 <= float(elapsed) < float(window)
	)


def soundKey(category, message=""):
	"""Return the bundled click-earcon name for a category and message."""
	if category == "completion" and isFailureText(message):
		return "failure"
	return category if category in SOUND_CATEGORIES else "other"


def tonePattern(category, message=""):
	"""Return a short earcon pattern for a progress category and message."""
	if category == "completion" and isFailureText(message):
		return TONE_PATTERNS["failure"]
	return TONE_PATTERNS.get(category, TONE_PATTERNS["other"])


def chatTitleFromDocumentName(value):
	"""Strip the application-name suffix from a window title."""
	title = normalize(value)
	for suffix in (" - Freebuff", " \u2014 Freebuff", " | Freebuff"):
		if title.endswith(suffix):
			title = title[: -len(suffix)].strip()
	lower = title.casefold()
	if lower in ("freebuff", "freebuff: one free ai for everything"):
		return ""
	return title


def sidebarToggleState(label):
	"""Return ``True`` when the sidebar is shown, ``False`` when hidden."""
	text = folded(label)
	if "collapse" in text or text == "hide sidebar":
		return True
	if "expand" in text or text == "show sidebar":
		return False
	return None


def statusLine(busy, elapsed=0, title="", translate=lambda text: text):
	"""Build a readable status report for the diagnostics and status commands."""
	parts = [currentActivitySummary(busy, elapsed, translate)]
	if title:
		parts.append(translate("Chat: {title}").format(title=title))
	return ". ".join(parts)


def uniqueNames(objects):
	"""Return visible, non-empty names once each, preserving tree order."""
	seen = set()
	names = []
	for obj in objects or ():
		name = normalize(getattr(obj, "name", ""))
		key = name.casefold()
		if not name or key in seen:
			continue
		seen.add(key)
		names.append(name)
	return tuple(names)


# Conversation blocks
# ------------------
# A Freebuff turn is a mix of chat prose and coding activity.  These helpers
# keep the two apart so message reading, navigation and the outline agree.

CHAT_KIND = "message"
ACTIVITY_KINDS = ("command", "tool", "file", "search", "thinking", "status")
KIND_HEADINGS = {
	"user": "You",
	"assistant": "Freebuff",
	"command": "Command",
	"tool": "Tool use",
	"file": "File activity",
	"search": "Web search",
	"thinking": "Thinking",
	"status": "Status",
}


def blockKindFromLabel(value, classes=""):
	"""Classify one conversation block from its accessible name and CSS classes."""
	text = folded(value)
	classText = " ".join(str(classes or "").casefold().split())
	tokens = set(classText.split())
	if "run-stretch-toggle" in tokens or text.startswith(("run ", "running ", "ran ")):
		return "command"
	if any(token.startswith("act-") for token in tokens) and text.startswith(("run ", "used ", "tool ")):
		return "tool"
	if "reasoning" in classText or text.startswith(("thinking", "thought for", "reasoning")):
		return "thinking"
	if any(word in tokens for word in ("diff", "file-change", "file-diff", "edited-file")):
		return "file"
	if text.startswith(("edited ", "created ", "updated ", "wrote ", "changed ", "deleted ", "read ")):
		return "file"
	if "search" in classText or text.startswith(("searched ", "searching ", "web search")):
		return "search"
	if "tool" in tokens or text.startswith(("used ", "using tool", "tool ", "called tool")):
		return "tool"
	if text.startswith(("working", "stopped", "failed", "error")):
		return "status"
	return CHAT_KIND


def isActivityKind(kind):
	return str(kind or "") in ACTIVITY_KINDS


def blockHeading(kind, speaker="", translate=lambda text: text):
	"""Return the human heading for a conversation block."""
	kind = str(kind or CHAT_KIND)
	if kind == CHAT_KIND:
		label = KIND_HEADINGS.get(speaker, "Freebuff")
	else:
		label = KIND_HEADINGS.get(kind, "Activity")
	return translate(label)


def itemSummary(speaker, kind, text, limit=180):
	"""Return a one-line list label that names the block type first."""
	heading = blockHeading(kind, speaker)
	preview = truncateText(text, limit, "…")
	return f"{heading}: {preview}" if preview else heading


def filterConversationItems(items, mode="all"):
	"""Filter ``(speaker, kind, text, object)`` items by category."""
	items = tuple(items or ())
	if mode == "messages":
		return tuple(item for item in items if item[1] == CHAT_KIND)
	if mode == "activity":
		return tuple(item for item in items if isActivityKind(item[1]))
	return items


def conversationOutlineHtml(title, items, translate=lambda text: text):
	"""Build a browseable-HTML outline with one heading per chat message or action.

	NVDA's browseable-message window supports heading navigation, so H and
	Shift+H, or the 2 and 3 keys, move between blocks instead of through a wall
	of prose and command output.
	"""
	title = normalize(title) or translate("Freebuff conversation")
	items = tuple(items or ())
	messages = filterConversationItems(items, "messages")
	activity = filterConversationItems(items, "activity")
	parts = [
		"<!DOCTYPE html><html><head><meta charset=\"utf-8\"><title>",
		html.escape(title),
		"</title></head><body>",
		"<h1>", html.escape(title), "</h1>",
		"<p>",
		html.escape(translate("{messages} chat messages and {activity} coding actions").format(
			messages=len(messages), activity=len(activity),
		)),
		"</p>",
	]
	messageNumber = 0
	activityNumber = 0
	for speaker, kind, text, obj in items:
		text = normalize(text)
		if not text:
			continue
		if kind == CHAT_KIND:
			messageNumber += 1
			heading = translate("Message {number}, {speaker}").format(
				number=messageNumber, speaker=blockHeading(kind, speaker, translate),
			)
			parts.append(f"<h2>{html.escape(heading)}</h2>")
			parts.append(f"<p>{html.escape(text)}</p>")
		else:
			activityNumber += 1
			heading = translate("Activity {number}, {kind}").format(
				number=activityNumber, kind=blockHeading(kind, speaker, translate),
			)
			parts.append(f"<h3>{html.escape(heading)}</h3>")
			parts.append(f"<pre>{html.escape(text)}</pre>")
	parts.append("</body></html>")
	return "".join(parts)
