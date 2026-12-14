import test from 'node:test';
import assert from 'node:assert/strict';

import {
  VOICE_STATES,
  findTranscriptFillerMarkers,
  getSpeechRecognitionConstructor,
  readTranscriptResults,
  requiresTranscriptionClarification,
  transitionVoiceState,
} from './voiceInterview.js';

test('assembles final and provisional speech without conflating them', () => {
  const transcript = readTranscriptResults([
    Object.assign([{ transcript: 'TCP provides reliable delivery', confidence: 0.9 }], { isFinal: true }),
    Object.assign([{ transcript: 'using acknowledgements' }], { isFinal: false }),
  ]);

  assert.equal(transcript.finalTranscript, 'TCP provides reliable delivery');
  assert.equal(transcript.provisionalTranscript, 'using acknowledgements');
  assert.equal(transcript.transcript, 'TCP provides reliable delivery using acknowledgements');
  assert.equal(transcript.transcriptionConfidence, 0.9);
});

test('handles unavailable recognition confidence without treating it as zero', () => {
  const transcript = readTranscriptResults([
    Object.assign([{ transcript: 'an answer' }], { isFinal: true }),
  ]);
  assert.equal(transcript.transcriptionConfidence, null);
  assert.equal(requiresTranscriptionClarification(transcript.transcriptionConfidence), false);
  assert.equal(requiresTranscriptionClarification(0.2), true);
});

test('resolves standard and prefixed browser recognition constructors', () => {
  class StandardRecognition {}
  class PrefixedRecognition {}
  assert.equal(getSpeechRecognitionConstructor({ SpeechRecognition: StandardRecognition }), StandardRecognition);
  assert.equal(getSpeechRecognitionConstructor({ webkitSpeechRecognition: PrefixedRecognition }), PrefixedRecognition);
  assert.equal(getSpeechRecognitionConstructor({}), null);
});

test('counts transcript filler markers only as text evidence', () => {
  assert.deepEqual(findTranscriptFillerMarkers('Um, the router uh forwards packets, erm, by destination.'), ['um', 'uh', 'erm']);
});

test('voice conversation transitions handle speech, listening, clarification, and recovery', () => {
  let state = transitionVoiceState(VOICE_STATES.IDLE, 'SPEAK');
  assert.equal(state, VOICE_STATES.SPEAKING);
  state = transitionVoiceState(state, 'INTERRUPT');
  assert.equal(state, VOICE_STATES.LISTENING);
  state = transitionVoiceState(state, 'CLARIFY');
  assert.equal(state, VOICE_STATES.CLARIFICATION);
  state = transitionVoiceState(state, 'LISTEN');
  assert.equal(state, VOICE_STATES.LISTENING);
  state = transitionVoiceState(state, 'ERROR');
  assert.equal(state, VOICE_STATES.ERROR);
  assert.equal(transitionVoiceState(state, 'RECOVER'), VOICE_STATES.IDLE);
});


import { selectFemaleEnglishVoice } from './voiceInterview.js';

test('selectFemaleEnglishVoice prefers female English voices and falls back cleanly', () => {
  const voices = [
    { name: 'Microsoft David - English (United States)', lang: 'en-US' },
    { name: 'Microsoft Zira - English (United States)', lang: 'en-US' },
    { name: 'Google UK English Female', lang: 'en-GB' },
  ];
  assert.equal(selectFemaleEnglishVoice(voices)?.name, 'Microsoft Zira - English (United States)');
  assert.equal(
    selectFemaleEnglishVoice([{ name: 'Microsoft Aria Online (Natural) - English (United States)', lang: 'en-US' }, ...voices])?.name,
    'Microsoft Aria Online (Natural) - English (United States)',
  );
  assert.equal(selectFemaleEnglishVoice([]), null);
});
