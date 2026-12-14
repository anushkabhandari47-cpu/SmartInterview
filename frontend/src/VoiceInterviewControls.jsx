import { useEffect, useReducer, useRef, useState } from 'react';
import {
  AlertCircle, Headphones, Mic, MicOff, RotateCcw, Volume2, VolumeX,
} from 'lucide-react';
import {
  VOICE_STATES,
  findTranscriptFillerMarkers,
  getSpeechRecognitionConstructor,
  readTranscriptResults,
  requiresTranscriptionClarification,
  selectFemaleEnglishVoice,
  transitionVoiceState,
} from './voiceInterview';
import { INITIAL_VIDEO_CONTROLS, videoControlsReducer } from './videoMedia';

function speak(text, onEnd, { onStart, onError } = {}) {
  if (!('speechSynthesis' in window) || typeof SpeechSynthesisUtterance === 'undefined' || !text) {
    return () => {};
  }
  const synth = window.speechSynthesis;
  let cancelled = false;
  let timeoutId = null;

  const startSpeaking = () => {
    if (cancelled) return;
    const voices = typeof synth.getVoices === 'function' ? synth.getVoices() : [];
    let preferredName = '';
    try {
      preferredName = localStorage.getItem('smartinterview_voice_name') || '';
    } catch {}
    const selectedVoice =
      (preferredName && voices.find((v) => v.name === preferredName)) ||
      selectFemaleEnglishVoice(voices);
    const utterance = new SpeechSynthesisUtterance(text);
    if (selectedVoice) {
      utterance.voice = selectedVoice;
      utterance.lang = selectedVoice.lang || 'en-US';
    } else {
      utterance.lang = 'en-US';
    }
    utterance.rate = 0.96;
    utterance.pitch = 1.08;
    utterance.volume = 1;
    if (onStart) utterance.onstart = onStart;
    if (onEnd) utterance.onend = onEnd;
    if (onError) utterance.onerror = onError;
    synth.cancel();
    synth.speak(utterance);
  };

  synth.cancel();
  const initialVoices = typeof synth.getVoices === 'function' ? synth.getVoices() : [];
  if (initialVoices.length > 0 || typeof synth.addEventListener !== 'function') {
    startSpeaking();
    return () => {
      cancelled = true;
      synth.cancel();
    };
  }

  const handleVoicesChanged = () => {
    if (timeoutId) {
      clearTimeout(timeoutId);
      timeoutId = null;
    }
    synth.removeEventListener('voiceschanged', handleVoicesChanged);
    startSpeaking();
  };

  synth.addEventListener('voiceschanged', handleVoicesChanged);
  timeoutId = setTimeout(() => {
    synth.removeEventListener('voiceschanged', handleVoicesChanged);
    startSpeaking();
  }, 500);

  return () => {
    cancelled = true;
    if (timeoutId) clearTimeout(timeoutId);
    synth.removeEventListener('voiceschanged', handleVoicesChanged);
    synth.cancel();
  };
}

export default function VoiceInterviewControls({
  question,
  answerText,
  onAnswerTextChange,
  onSubmitAnswer,
  isProcessing,
  answerLocked = false,
  completed,
  isPaused,
}) {
  const [mediaControls, dispatchMediaControl] = useReducer(videoControlsReducer, INITIAL_VIDEO_CONTROLS);
  const [voiceState, setVoiceState] = useState(VOICE_STATES.IDLE);
  const [isMuted, setIsMuted] = useState(false);
  const [finalizedTranscript, setFinalizedTranscript] = useState('');
  const [interimTranscript, setInterimTranscript] = useState('');
  const [transcriptionConfidence, setTranscriptionConfidence] = useState(null);
  const [errorMessage, setErrorMessage] = useState('');
  const recognitionRef = useRef(null);
  const silenceTimerRef = useRef(null);
  const latestTranscriptRef = useRef({ finalTranscript: '', provisionalTranscript: '', transcriptionConfidence: null });
  const submitOnEndRef = useRef(false);
  const listeningRef = useRef(false);
  const recognitionErrorRef = useRef(false);
  const answerTextRef = useRef(answerText);
  const submitAnswerRef = useRef(onSubmitAnswer);
  const answerChangeRef = useRef(onAnswerTextChange);
  const beginListeningRef = useRef(null);

  answerTextRef.current = answerText;
  submitAnswerRef.current = onSubmitAnswer;
  answerChangeRef.current = onAnswerTextChange;

  useEffect(() => {
    dispatchMediaControl({ type: isPaused ? 'PAUSE' : 'RESUME' });
  }, [isPaused]);

  function clearSilenceTimer() {
    if (silenceTimerRef.current) window.clearTimeout(silenceTimerRef.current);
    silenceTimerRef.current = null;
  }

  function toggleMicrophone() {
    if (mediaControls.microphoneEnabled) {
      dispatchMediaControl({ type: 'MICROPHONE_OFF' });
      stopListening();
      return;
    }
    if (completed || isPaused || isProcessing || answerLocked) return;
    dispatchMediaControl({ type: 'MICROPHONE_ON' });
    startListening(true);
  }

  function submitRecognizedTranscript(transcript, confidence, confirmedByCandidate) {
    const requiresClarification = requiresTranscriptionClarification(confidence);
    answerChangeRef.current(transcript);
    if (requiresClarification && !confirmedByCandidate) {
      setVoiceState(VOICE_STATES.CLARIFICATION);
      setErrorMessage('The transcript confidence is low. Review or correct the text before submitting it.');
      return;
    }

    setVoiceState(VOICE_STATES.PROCESSING);
    setErrorMessage('');
    const metadata = {
      recognition_source: !speechSupported || !latestTranscriptRef.current.finalTranscript
        ? 'manual_text_fallback'
        : 'browser_speech_recognition',
      transcription_confidence: confidence,
      clarification_required: false,
      transcription_uncertain: requiresClarification,
      candidate_confirmed_transcript: confirmedByCandidate,
      filler_markers: !speechSupported || !latestTranscriptRef.current.finalTranscript
        ? []
        : findTranscriptFillerMarkers(transcript),
    };
    Promise.resolve(submitAnswerRef.current(transcript, metadata, true)).catch((error) => {
      setVoiceState(VOICE_STATES.ERROR);
      setErrorMessage(error.message || 'The answer could not be processed. Your transcript is still available to retry.');
    });
  }

  function startListening(explicitEnable = false) {
    if (completed || isPaused || isProcessing || answerLocked || listeningRef.current) return;
    if (!mediaControls.microphoneEnabled && !explicitEnable) return;
    const Recognition = getSpeechRecognitionConstructor(window);
    if (!Recognition) {
      setVoiceState(VOICE_STATES.ERROR);
      setErrorMessage('Speech recognition is unavailable in this browser. Use the text answer box instead.');
      return;
    }

    setErrorMessage('');
    setInterimTranscript('');
    setFinalizedTranscript('');
    setTranscriptionConfidence(null);
    latestTranscriptRef.current = { finalTranscript: '', provisionalTranscript: '', transcriptionConfidence: null };
    submitOnEndRef.current = false;
    const recognition = new Recognition();
    recognition.lang = 'en-US';
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;
    recognition.onstart = () => {
      listeningRef.current = true;
      recognitionErrorRef.current = false;
      setVoiceState(VOICE_STATES.LISTENING);
    };
    recognition.onresult = (event) => {
      const transcript = readTranscriptResults(event.results);
      latestTranscriptRef.current = transcript;
      setFinalizedTranscript(transcript.finalTranscript);
      setInterimTranscript(transcript.provisionalTranscript);
      setTranscriptionConfidence(transcript.transcriptionConfidence);
      if (transcript.transcript) answerChangeRef.current(transcript.transcript);
      clearSilenceTimer();
      if (transcript.finalTranscript) {
        silenceTimerRef.current = window.setTimeout(() => {
          submitOnEndRef.current = Boolean(latestTranscriptRef.current.finalTranscript);
          recognition.stop();
        }, 850);
      }
    };
    recognition.onerror = (event) => {
      listeningRef.current = false;
      recognitionErrorRef.current = true;
      dispatchMediaControl({ type: 'MICROPHONE_OFF' });
      clearSilenceTimer();
      setVoiceState(VOICE_STATES.ERROR);
      const messages = {
        'not-allowed': 'Microphone permission was denied. Allow microphone access or use the text answer box.',
        'service-not-allowed': 'Browser speech recognition is blocked. Use the text answer box.',
        'audio-capture': 'No microphone was found. Connect a microphone or use the text answer box.',
        network: 'Speech recognition lost its network connection. Your transcript is retained; retry or use text.',
        'no-speech': 'No speech was detected. Retry when ready or use the text answer box.',
        aborted: 'Listening stopped. Your transcript is retained.',
      };
      setErrorMessage(messages[event.error] || `Speech recognition failed (${event.error || 'unknown error'}). Your transcript is retained.`);
    };
    recognition.onend = () => {
      listeningRef.current = false;
      clearSilenceTimer();
      if (recognitionErrorRef.current) {
        recognitionErrorRef.current = false;
        return;
      }
      if (submitOnEndRef.current) {
        submitOnEndRef.current = false;
        const { finalTranscript, transcriptionConfidence: confidence } = latestTranscriptRef.current;
        if (finalTranscript) submitRecognizedTranscript(finalTranscript, confidence, false);
        else setVoiceState(VOICE_STATES.IDLE);
      } else {
        const latest = latestTranscriptRef.current;
        if (!latest.finalTranscript && latest.provisionalTranscript) {
          setErrorMessage('Speech stopped before the browser finalized those words. Review or correct the provisional transcript before submitting.');
        }
        setVoiceState((current) => [VOICE_STATES.ERROR, VOICE_STATES.CLARIFICATION].includes(current)
          ? current
          : VOICE_STATES.IDLE);
      }
    };
    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch (error) {
      listeningRef.current = false;
      dispatchMediaControl({ type: 'MICROPHONE_OFF' });
      setVoiceState(VOICE_STATES.ERROR);
      setErrorMessage(error.name === 'NotAllowedError'
        ? 'Microphone permission was denied. Allow microphone access or use the text answer box.'
        : 'Could not start the microphone. Retry or use the text answer box.');
    }
  }
  beginListeningRef.current = startListening;

  useEffect(() => {
    if (!question || completed) return undefined;
    setInterimTranscript('');
    setFinalizedTranscript('');
    setTranscriptionConfidence(null);
    setErrorMessage('');
    if (isPaused) {
      window.speechSynthesis?.cancel();
      clearSilenceTimer();
      if (recognitionRef.current) {
        submitOnEndRef.current = false;
        listeningRef.current = false;
        recognitionRef.current.stop();
        recognitionRef.current = null;
      }
      setVoiceState(VOICE_STATES.IDLE);
      return undefined;
    }
    const questionText = question.question_text;
    if (isMuted) {
      setVoiceState(VOICE_STATES.IDLE);
      if (mediaControls.microphoneEnabled) beginListeningRef.current?.();
      return () => {
        window.speechSynthesis?.cancel();
        clearSilenceTimer();
      };
    }
    if (!('speechSynthesis' in window) || typeof SpeechSynthesisUtterance === 'undefined') {
      setVoiceState(VOICE_STATES.IDLE);
      setErrorMessage('Question audio is unavailable in this browser. Read the question above, then use the microphone or type your answer.');
      return undefined;
    }
    const cancelSpeech = speak(
      questionText,
      () => {
        if (mediaControls.microphoneEnabled) beginListeningRef.current?.();
        else setVoiceState(VOICE_STATES.IDLE);
      },
      {
        onStart: () => setVoiceState(VOICE_STATES.SPEAKING),
        onError: () => {
          setVoiceState(VOICE_STATES.ERROR);
          setErrorMessage('Question audio could not play. Use “Listen” to answer or read the question above.');
        },
      },
    );
    return () => {
      cancelSpeech();
      clearSilenceTimer();
      if (recognitionRef.current) {
        submitOnEndRef.current = false;
        listeningRef.current = false;
        recognitionRef.current.onend = null;
        recognitionRef.current.stop();
        recognitionRef.current = null;
      }
    };
  }, [question?.interaction_id, completed, isMuted, isPaused]);

  useEffect(() => {
    const releaseOnPageHide = () => {
      listeningRef.current = false;
      recognitionRef.current?.stop();
      recognitionRef.current = null;
      window.speechSynthesis?.cancel();
      dispatchMediaControl({ type: 'MICROPHONE_OFF' });
    };
    window.addEventListener('pagehide', releaseOnPageHide);
    return () => {
      window.removeEventListener('pagehide', releaseOnPageHide);
      clearSilenceTimer();
      releaseOnPageHide();
    };
  }, []);

  useEffect(() => {
    if (!completed) return;
    submitOnEndRef.current = false;
    listeningRef.current = false;
    recognitionRef.current?.stop();
    recognitionRef.current = null;
    window.speechSynthesis?.cancel();
    dispatchMediaControl({ type: 'MICROPHONE_OFF' });
    setVoiceState(VOICE_STATES.COMPLETED);
  }, [completed]);

  function stopListening() {
    clearSilenceTimer();
    submitOnEndRef.current = false;
    listeningRef.current = false;
    recognitionRef.current?.stop();
    setVoiceState(VOICE_STATES.IDLE);
  }

  function interruptAndListen() {
    window.speechSynthesis?.cancel();
    setVoiceState(VOICE_STATES.IDLE);
    startListening();
  }

  function confirmTranscript() {
    const transcript = answerTextRef.current.trim();
    if (transcript) submitRecognizedTranscript(transcript, transcriptionConfidence, true);
  }

  const stateLabel = {
    idle: 'Ready',
    speaking: 'Interviewer speaking',
    listening: 'Listening',
    processing: (question?.is_intro || question?.question_order === 0) ? 'Saving introduction...' : 'Evaluating transcript',
    clarification: 'Transcript needs review',
    error: 'Voice input unavailable',
    completed: 'Interview complete',
  }[voiceState];
  const speechSupported = Boolean(getSpeechRecognitionConstructor(window));
  const synthesisSupported = 'speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined';
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm" aria-label="Voice answer controls">
      <div className="space-y-3 p-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-700">
          {voiceState === VOICE_STATES.LISTENING ? <Mic className="h-4 w-4 text-rose-400" /> : <Headphones className="h-4 w-4 text-sky-300" />}
          <span>{isPaused ? 'Paused' : stateLabel}</span>
          {voiceState === VOICE_STATES.LISTENING && <span className="h-2 w-2 rounded-full bg-rose-500 animate-pulse" aria-hidden="true" />}
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={toggleMicrophone} disabled={isProcessing || answerLocked || (completed && !mediaControls.microphoneEnabled) || (isPaused && !mediaControls.microphoneEnabled)} className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold disabled:opacity-50 ${mediaControls.microphoneEnabled ? 'bg-rose-700 text-white' : 'bg-sky-700 text-white'}`}>
              {mediaControls.microphoneEnabled ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
              {mediaControls.microphoneEnabled ? 'Turn microphone off' : 'Enable microphone'}
            </button>
          {voiceState === VOICE_STATES.LISTENING && (
            <button onClick={stopListening} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-semibold text-slate-100">
              <MicOff className="h-3.5 w-3.5" /> Stop listening
            </button>
          )}
          {voiceState === VOICE_STATES.SPEAKING && (
            <button onClick={interruptAndListen} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700">
              <VolumeX className="h-3.5 w-3.5" /> Interrupt & listen
            </button>
          )}
          {question && !completed && synthesisSupported && (
            <button onClick={() => {
              setVoiceState(VOICE_STATES.SPEAKING);
              speak(question.question_text, () => setVoiceState(VOICE_STATES.IDLE));
            }} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700">
              <Volume2 className="h-3.5 w-3.5" /> Repeat question
            </button>
          )}
          {synthesisSupported && (
            <button disabled={isPaused || completed} onClick={() => {
              const nextMuted = !isMuted;
              if (nextMuted) window.speechSynthesis.cancel();
              setIsMuted(nextMuted);
            }} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-semibold text-slate-100 disabled:opacity-50">
              {isMuted ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5" />}
              {isMuted ? 'Unmute interviewer' : 'Mute interviewer'}
            </button>
          )}
          {voiceState === VOICE_STATES.ERROR && speechSupported && (
            <button onClick={() => { setVoiceState(VOICE_STATES.IDLE); setErrorMessage(''); startListening(); }} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700">
              <RotateCcw className="h-3.5 w-3.5" /> Retry microphone
            </button>
          )}
        </div>
      </div>

      {errorMessage && (
        <div role="status" className="flex gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          <AlertCircle className="h-4 w-4 flex-shrink-0" /> <span>{errorMessage}</span>
        </div>
      )}

          <div className="rounded-xl border border-slate-700 bg-slate-950 p-3 space-y-1">
        <p className="text-[10px] font-bold uppercase text-slate-500">Finalized speech</p>
        <p className="min-h-5 whitespace-pre-wrap text-sm text-slate-100">{finalizedTranscript || 'Final recognized words will appear here.'}</p>
        {interimTranscript && (
          <p className="text-sm italic text-slate-400"><span className="text-[10px] font-bold uppercase not-italic">Provisional: </span>{interimTranscript}</p>
        )}
        <p className="text-[10px] text-slate-400">The editable transcript is below. Mic starts off each time the room opens.</p>
        <p className="text-[10px] text-slate-500">
          {transcriptionConfidence == null
            ? 'Browser transcription confidence is unavailable; review the text before submitting.'
            : `ASR transcription confidence: ${Math.round(transcriptionConfidence * 100)}% (not a pronunciation score).`}
        </p>
      </div>

      <textarea
        value={answerText}
        onChange={(event) => answerChangeRef.current(event.target.value)}
        disabled={isProcessing || answerLocked || completed || isPaused}
        rows={4}
        placeholder="Live transcript appears here. You can correct it before submitting."
        className="w-full resize-y rounded-xl border border-slate-700 bg-slate-950 p-3 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-sky-500 disabled:opacity-60"
        aria-label="Editable spoken answer transcript"
      />

      {answerText.trim() && ![VOICE_STATES.LISTENING, VOICE_STATES.SPEAKING, VOICE_STATES.PROCESSING].includes(voiceState) && !completed && (
        <button onClick={confirmTranscript} disabled={isProcessing || answerLocked || isPaused} className={`rounded-lg px-3 py-2 text-xs font-semibold text-white disabled:opacity-50 ${voiceState === VOICE_STATES.CLARIFICATION ? 'bg-amber-600' : 'bg-slate-800'}`}>
          {voiceState === VOICE_STATES.CLARIFICATION ? 'Confirm or edit transcript and continue' : speechSupported ? 'Submit transcript' : 'Submit typed answer'}
        </button>
      )}

      </div>
    </section>
  );
}