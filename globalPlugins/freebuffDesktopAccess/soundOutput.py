"""Serialized, failure-safe sound output for Freebuff Desktop Access."""

import os
import wave
from collections import deque

import nvwave
import tones
import wx
from logHandler import log

from .core import soundKey, tonePattern

_SOUND_GAP_MILLISECONDS = 35
_MAX_PENDING_SOUNDS = 6
_TASK_ACTIVITY_SOUNDS = frozenset((
	"thinking", "working", "submission", "completion", "attention", "other",
))
_pendingSounds = deque()
_activeSound = None
_soundTimer = None
_waveDurationCache = {}


def safeBeep(frequency, duration):
	try:
		tones.beep(frequency, duration)
	except Exception:
		log.debugWarning("Freebuff Desktop Access tone output failed", exc_info=True)


def _playTonePattern(category, message=""):
	delay = 0
	for index, (frequency, duration) in enumerate(tonePattern(category, message)):
		if index == 0:
			safeBeep(frequency, duration)
		else:
			wx.CallLater(delay, safeBeep, frequency, duration)
		delay += duration + 25
	return max(0, delay - 25)


def _waveDurationMilliseconds(path):
	duration = _waveDurationCache.get(path)
	if duration is not None:
		return duration
	with wave.open(path, "rb") as source:
		frameRate = source.getframerate()
		duration = round(source.getnframes() * 1000.0 / frameRate) if frameRate else 0
	duration = max(1, duration)
	_waveDurationCache[path] = duration
	return duration


def _finishSound():
	global _activeSound, _soundTimer
	_activeSound = None
	_soundTimer = None
	if _pendingSounds:
		_startSound(_pendingSounds.popleft())


def _startSound(item):
	global _activeSound, _soundTimer
	category, message, style, volume = item
	_activeSound = item
	log.debug("Freebuff Desktop Access sound started: %s (%s)", category, style)
	if style == "tones":
		duration = _playTonePattern(category, message)
	else:
		path = os.path.join(
			os.path.dirname(__file__), "sounds", volume, f"{soundKey(category, message)}.wav",
		)
		if not os.path.isfile(path):
			# Chat and mode use the generic cue when no dedicated earcon exists.
			path = os.path.join(os.path.dirname(__file__), "sounds", volume, "other.wav")
		try:
			duration = _waveDurationMilliseconds(path)
			nvwave.playWaveFile(path)
		except Exception:
			log.debugWarning("Freebuff Desktop Access could not play the click earcon; using tones", exc_info=True)
			duration = _playTonePattern(category, message)
	_soundTimer = wx.CallLater(max(1, duration + _SOUND_GAP_MILLISECONDS), _finishSound)


def playProgressSound(category, message="", style="clicks", volume="normal"):
	"""Play meaningful cues in order, dropping Working ticks during another cue."""
	item = (category, message, style, volume)
	if _soundTimer is None:
		_startSound(item)
		return True
	if category == "working":
		log.debug("Freebuff Desktop Access skipped a Working tick during another sound")
		return False
	while len(_pendingSounds) >= _MAX_PENDING_SOUNDS:
		oldest = next((index for index, pending in enumerate(_pendingSounds) if pending[0] in _TASK_ACTIVITY_SOUNDS), None)
		if oldest is None:
			if category in _TASK_ACTIVITY_SOUNDS:
				return False
			removed = _pendingSounds.popleft()
		else:
			removed = _pendingSounds[oldest]
			del _pendingSounds[oldest]
		log.debug("Freebuff Desktop Access sound queue full; replaced %s with %s", removed[0], category)
	_pendingSounds.append(item)
	return True


def discardPendingActivitySounds():
	if not _pendingSounds:
		return
	retained = [item for item in _pendingSounds if item[0] not in _TASK_ACTIVITY_SOUNDS]
	_pendingSounds.clear()
	_pendingSounds.extend(retained)


def stopProgressSounds():
	global _activeSound, _soundTimer
	_pendingSounds.clear()
	if _soundTimer is not None:
		try:
			_soundTimer.Stop()
		except Exception:
			pass
	_soundTimer = None
	_activeSound = None
