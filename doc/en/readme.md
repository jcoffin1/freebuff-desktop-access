# Freebuff Desktop Access for NVDA

Freebuff Desktop Access makes the Freebuff Windows app easier to navigate with
NVDA. It adds status announcements, sounds, direct focus commands, native
message and chat lists, and a conversation outline that separates chat messages
from coding activity.

## Chat messages and coding activity are separate

- **Conversation outline (NVDA+Alt+Shift+O)** opens a browseable window with one
  heading for every chat message and one for every coding action. Use H and
  Shift+H, or 2 and 3, to jump between them.
- **Conversation item list (NVDA+Alt+M)** lists each item with its type first and
  filters between all items, chat messages only and coding activity only.
- **Control+1 through Control+0** read chat messages without command lines or
  tool output.
- **NVDA+Alt+Shift+Up and Down** read commands, tool use, searches and file
  actions on their own.

## Keyboard commands

Commands work while Freebuff has focus and can be reassigned in NVDA Input
Gestures.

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

Open NVDA Settings, Freebuff Desktop Access. General controls speech, braille and
announcements. Sounds controls progress, completion, submission and permission
earcons, style and volume. Advanced controls status checking and diagnostics.

## Compatibility

Observed against Freebuff Desktop 0.0.210 with NVDA 2026.3.2. Freebuff updates
can rename the controls this add-on recognizes; the label and class lists in
`core.py` and `freebuffAdapter.py` are the first place to check.

The add-on reads Freebuff's accessibility tree and does not modify Freebuff or
send conversation data anywhere.
