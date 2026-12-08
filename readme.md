# Freebuff Desktop Access for NVDA

Freebuff Desktop Access makes the Freebuff Windows app easier to navigate with
NVDA. It adds status announcements, sounds, direct focus commands, native
message and chat lists, and a conversation outline that separates chat messages
from coding activity.

The add-on reads Freebuff's accessibility tree. It does not modify Freebuff,
run commands, send messages, or transmit conversation data anywhere.

## Chat messages and coding activity are separate

Freebuff mixes assistant prose with commands, tool calls, web searches and file
actions in one transcript. This add-on keeps them apart:

- **Conversation outline (NVDA+Alt+Shift+O)** opens a browseable window with one
  heading for every chat message and one for every coding action. Use H and
  Shift+H, or 2 and 3, to jump between them. Message headings read
  "Message 2, Freebuff"; activity headings read "Activity 1, Command".
- **Conversation item list (NVDA+Alt+M)** lists each item with its type first.
  The Show filter switches between All conversation items, Chat messages only
  and Coding activity only. Search covers both the heading and the text.
- **Message reading** (Control+1 through Control+0) reads chat messages without
  reading command lines or tool output.
- **Activity reading** (NVDA+Alt+Shift+Up and Down) moves through commands,
  tool use, searches and file actions on their own.

Freebuff only exposes turns that are currently rendered. Long conversations may
need scrolling before older turns appear in the native lists.

## Keyboard commands

Commands work while Freebuff has focus. Every command can be reassigned in NVDA
Input Gestures under the Freebuff Desktop Access category.

| Command | Action |
| --- | --- |
| NVDA+Shift+C | Announce the current chat title |
| NVDA+Alt+F | Move to the message field |
| NVDA+Alt+T | Move to the conversation |
| NVDA+Alt+S | Move to the chat sidebar |
| NVDA+Alt+P | Move to the first project in the sidebar |
| NVDA+Alt+N | Start a new chat |
| NVDA+Alt+Shift+S | Search chats |
| NVDA+Alt+B | Show or hide the left sidebar |
| NVDA+Alt+K | Switch between Code and Chat modes |
| NVDA+Alt+L | Show or hide the terminal |
| NVDA+Alt+G | Show or hide the files panel |
| NVDA+Alt+R | Show or hide the right panel |
| NVDA+Alt+D | Start or stop dictation |
| NVDA+Alt+E | Report the model and run location |
| NVDA+Alt+A | Report files attached to the message |
| Control+1 through Control+0 | Read the newest through tenth-newest chat messages |
| NVDA+Alt+Up or Down | Read the previous or next newer chat message |
| NVDA+Alt+Shift+Up or Down | Read the previous or next newer coding action |
| NVDA+Alt+Shift+O | Open the conversation outline with headings |
| NVDA+Alt+M | Open the conversation item list |
| NVDA+Alt+H | Open Freebuff chat history |
| NVDA+Alt+Y | Move to a permission or approval control |
| NVDA+Alt+C | Copy the latest Freebuff response |
| NVDA+Alt+J | Report Freebuff's current status |
| NVDA+Alt+Shift+P | Pause or resume add-on announcements |
| NVDA+Alt+F1 | Show the command list |

## Settings

Open **NVDA Settings > Freebuff Desktop Access**. The panel has three pages:

- **General**: speech, braille, status and completion announcements, chat title,
  mode and sidebar announcements, background announcements, permission
  announcements, the native lists, and whether message reading includes coding
  activity.
- **Sounds**: progress, completion, submission and permission switches; click or
  tone style; soft, normal or loud volume; and an optional repeating Working
  sound with configurable interval and delay.
- **Advanced**: status check interval, maximum accessibility nodes per scan,
  redaction of copied diagnostics, and diagnostic logging.

Press Control+Tab or Shift+Control+Tab to change pages. Select OK or Apply to save.

## Announcements and sounds

The add-on reports when Freebuff starts working, when a response completes or
fails, when a permission request appears, when the chat changes, when Code or
Chat mode changes, and when the sidebar is shown or hidden. Routine streaming
text is left to NVDA's normal reading so it does not interrupt you.

Sounds use bundled earcons by default. Choose Tones to use NVDA's own beeps.
Every category can be switched off independently.

## Compatibility

Observed against Freebuff Desktop 0.0.210 on Windows with NVDA 2026.3.2. The
accessibility classes and labels this add-on uses are listed in
`globalPlugins/freebuffDesktopAccess/core.py` and `freebuffAdapter.py`; if a
Freebuff update renames them, those constants are the first place to check.

This first release has automated coverage for classification, traversal and
packaging. A live NVDA pass across Code mode, Chat mode, permissions, dictation
and long conversations is still required before treating every command as
confirmed.

## Building

```
powershell -NoProfile -ExecutionPolicy Bypass -File build-addon.ps1
python -m unittest discover -s tests
```

The build writes `outputs/freebuff-desktop-access-2026.1.1.nvda-addon` and its
SHA-256 file.
