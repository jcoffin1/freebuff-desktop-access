"""Small NVDAObject stand-ins that mirror Freebuff's live accessibility tree."""


class FakeRole:
	def __init__(self, name):
		self.name = name


class FakeState:
	def __init__(self, name):
		self.name = name


class FakeObject:
	def __init__(
		self, name="", role="GROUP", className="", identifier="", children=(),
		selected=False, invisible=False, placeholder="", value="",
	):
		self.name = name
		self.role = FakeRole(role)
		self.IA2Attributes = {"class": className} if className else {}
		self.identifier = identifier
		self.children = list(children)
		self.states = [FakeState("SELECTED")] if selected else []
		self.isInvisible = invisible
		self.placeholder = placeholder
		self.value = value
		self.focused = False
		self.actions = 0
		for child in self.children:
			child.parent = self

	def setFocus(self):
		self.focused = True

	def doAction(self):
		self.actions += 1


def text(name, role="TEXT", className=""):
	return FakeObject(name=name, role=role, className=className)


def button(name, className="", invisible=False):
	return FakeObject(name=name, role="BUTTON", className=className, invisible=invisible)


def group(name="", className="", children=(), role="GROUP", identifier=""):
	return FakeObject(name=name, role=role, className=className, identifier=identifier, children=children)


def build_freebuff_tree(busy=True):
	"""Build a tree shaped like the live Freebuff window observed in December 2026."""
	userOne = group("Your message", "msg user workspace-user-message", [
		text("Hello"),
		button("Copy message", "msg-copy"),
	])
	assistantOne = group("Freebuff response", "msg assistant workspace-response", [
		text("Working"),
		text(" for 1m 2s"),
		text("Here is the answer."),
		button("Run npm test", "run-stretch-toggle"),
		text("All tests passed."),
		button("Used browser tool", "tool-call"),
		button("Copy message", "msg-copy"),
	])
	userTwo = group("Your message", "msg user workspace-user-message", [
		text("Run the tests"),
	])
	assistantTwo = group("Freebuff response", "msg assistant workspace-response", [
		text("Done."),
	])
	turnOne = group("Conversation turn", "workspace-turn", [userOne, assistantOne])
	turnTwo = group("Conversation turn", "workspace-turn", [userTwo, assistantTwo])

	composer = FakeObject(
		name="Message Freebuff", role="EDIT", className="composer-input",
		placeholder="Type a message - added to the queue",
	)
	composerBar = group("Composer", "", [
		composer,
		button("Attach files", "icon-button quiet attach composer-attach"),
		button("notes.txt", "attachment-chip"),
		button("Model and reasoning", "agent-trigger"),
		button("Run location: Local", "picker-trigger agent-trigger"),
	])
	composerArea = group("Composer area", "", [composerBar])

	chatChildren = [turnOne, turnTwo, group("Permission request", "", [button("Allow")]), composerArea]
	if busy:
		chatChildren.append(button("Stop response", "icon-button quiet stop composer-key-swap"))
		chatChildren.append(group("Working", "fb-response-loading buffy-response-docked", [text("Working")], role="STATUSBAR"))
	chatPane = group(
		"Current chat", "threadview workspace-thread", chatChildren,
		identifier="workspace-chat-1234",
	)

	sidebar = group("Projects and chats", "project-sidebar", [
		button("New chat", "sidebar-new-chat"),
		button("New project", "sidebar-new-chat"),
		button("Search", "sidebar-new-chat workspace-search-button"),
		group("Projects", "workspace-sidebar-projects", [
			group("Codex", "sidebar-project workspace-sidebar-project", [
				button("Codex", "sidebar-project-name"),
			]),
		]),
		button("Older chat", "sidebar-thread-select"),
		button("Current chat", "sidebar-thread-select"),
	])

	document = group(
		"Freebuff: One free AI for everything", "", [
			group("App navigation", "shell-navigation", [
				button("Buffy", "shell-nav-button"),
				button("Home", "shell-nav-button"),
				button("Settings", "shell-nav-button"),
			]),
			button("Collapse left sidebar", "shell-nav-button workspace-sidebar-toggle"),
			group("Workspace mode", "segmented-control workspace-mode-toggle", [
				FakeObject(name="Code", role="RADIOBUTTON", className="segmented-button selected workspace-mode-toggle-option", selected=True),
				FakeObject(name="Chat", role="RADIOBUTTON", className="segmented-button workspace-mode-toggle-option"),
			]),
			button("Toggle overview", "icon-button quiet"),
			button("Toggle terminal", "icon-button quiet"),
			button("Toggle files", "icon-button quiet"),
			button("Toggle right panel", "icon-button quiet"),
			sidebar,
			group("Chat pane", "chat-group", [chatPane]),
			button("Start dictation", "icon-button quiet dictation-trigger composer-mic"),
		],
		role="DOCUMENT", identifier="RootWebArea",
	)
	window = group("Freebuff: One free AI for everything", "", [document], role="WINDOW")
	return window, document
