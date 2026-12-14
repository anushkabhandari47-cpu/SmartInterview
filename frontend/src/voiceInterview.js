export const VOICE_STATES = Object.freeze({
  IDLE: 'idle',
  SPEAKING: 'speaking',
  LISTENING: 'listening',
  PROCESSING: 'processing',
  CLARIFICATION: 'clarification',
  ERROR: 'error',
  COMPLETED: 'completed',
});

const VOICE_TRANSITIONS = {
  idle: { SPEAK: 'speaking', LISTEN: 'listening', ERROR: 'error', COMPLETE: 'completed' },
  speaking: { LISTEN: 'listening', INTERRUPT: 'listening', IDLE: 'idle', ERROR: 'error', COMPLETE: 'completed' },
  listening: { PROCESS: 'processing', CLARIFY: 'clarification', SPEAK: 'speaking', IDLE: 'idle', ERROR: 'error' },
  processing: { SPEAK: 'speaking', LISTEN: 'listening', CLARIFY: 'clarification', IDLE: 'idle', ERROR: 'error', COMPLETE: 'completed' },
  clarification: { LISTEN: 'listening', PROCESS: 'processing', IDLE: 'idle', ERROR: 'error' },
  error: { RECOVER: 'idle', SPEAK: 'speaking', LISTEN: 'listening', IDLE: 'idle' },
  completed: { IDLE: 'idle' },
};

export function transitionVoiceState(currentState, event) {
  return VOICE_TRANSITIONS[currentState]?.[event] || currentState;
}

export function getSpeechRecognitionConstructor(browserWindow = globalThis.window) {
  return browserWindow?.SpeechRecognition || browserWindow?.webkitSpeechRecognition || null;
}

export function readTranscriptResults(results) {
  const finalParts = [];
  const provisionalParts = [];
  const confidences = [];

  for (let index = 0; index < (results?.length || 0); index += 1) {
    const result = results[index];
    const transcript = result?.[0]?.transcript?.trim();
    if (!transcript) continue;
    if (result.isFinal) {
      finalParts.push(transcript);
      const confidence = result[0].confidence;
      if (Number.isFinite(confidence) && confidence >= 0 && confidence <= 1) confidences.push(confidence);
    } else {
      provisionalParts.push(transcript);
    }
  }

  const finalTranscript = finalParts.join(' ').trim();
  const provisionalTranscript = provisionalParts.join(' ').trim();
  return {
    finalTranscript,
    provisionalTranscript,
    transcript: [finalTranscript, provisionalTranscript].filter(Boolean).join(' '),
    transcriptionConfidence: confidences.length
      ? confidences.reduce((total, value) => total + value, 0) / confidences.length
      : null,
  };
}

export function requiresTranscriptionClarification(confidence, threshold = 0.55) {
  return Number.isFinite(confidence) && confidence < threshold;
}

export function findTranscriptFillerMarkers(transcript) {
  const matches = transcript.match(/\b(?:um+|uh+|er+|erm+)\b/gi) || [];
  return matches.map((marker) => marker.toLowerCase());
}


const PREFERRED_FEMALE_VOICE_PATTERNS = [
  /microsoft\s+aria/i,
  /microsoft\s+jenny/i,
  /microsoft\s+zira/i,
  /google\s+uk\s+english\s+female/i,
  /google\s+us\s+english/i,
  /samantha/i,
  /victoria/i,
  /karen/i,
  /moira/i,
  /tessa/i,
  /fiona/i,
  /female/i,
  /woman/i,
];

export function selectFemaleEnglishVoice(voices = []) {
  if (!Array.isArray(voices) || voices.length === 0) return null;
  const englishVoices = voices.filter((v) => /^en(-|_|$)/i.test(v?.lang || ''));
  const pool = englishVoices.length > 0 ? englishVoices : voices;

  for (const pattern of PREFERRED_FEMALE_VOICE_PATTERNS) {
    const match = pool.find((v) => pattern.test(v?.name || ''));
    if (match) return match;
  }

  return englishVoices[0] || pool[0] || null;
}
