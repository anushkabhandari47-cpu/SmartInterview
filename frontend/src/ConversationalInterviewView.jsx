import React, { useState, useEffect, useRef } from 'react';
import {
  Brain, CheckCircle2, AlertCircle, Clock, BookOpen, Sparkles, Download,
  RefreshCw, LogOut, TrendingUp, FileText, AlertTriangle, Lightbulb,
  GraduationCap, FolderGit2, ArrowLeft, Play, History, Gauge, User, Award, Target,
  Shield, Database, Users, Trash2, Search, Layers, FilePlus, ChevronRight, Activity, Check, BarChart3,
  Terminal, Code, Mic, MicOff, Camera, CameraOff, Volume2, VolumeX, Maximize2, Minimize2,
  PhoneOff, Pause, RotateCcw, MessageSquare, ListFilter, ArrowRight, ShieldCheck, Video, HelpCircle,
  X, Send, MoreHorizontal, Monitor,
} from 'lucide-react';
import InterviewerAvatar from './InterviewerAvatar';
import VoiceInterviewControls from './VoiceInterviewControls';
import { selectFemaleEnglishVoice } from './voiceInterview';
import { requestCandidateCamera, releaseMediaStream, cameraErrorMessage } from './videoMedia';
import './components/InterviewRoomPremium.css';

export default function ConversationalInterviewView({
  session,
  currentQuestion,
  answerText,
  setAnswerText,
  answerMode,
  setAnswerMode,
  timerSeconds,
  formatTime,
  submittingAnswer,
  handleSubmitAnswer,
  evaluation,
  handleNextQuestion,
  interviewPaused,
  handleToggleInterviewPause,
  handleExitInterviewRoom,
  handleStreakDecision,
  handleAnswerModeChange,
  interviewError = '',
  handleRetryQuestion,
  // Setup Lobby Props
  hasResume,
  profileLoading,
  profileLoadError,
  resumePractice,
  setResumePractice,
  selectedInterviewSubject,
  setSelectedInterviewSubject,
  selectedInterviewUnit,
  setSelectedInterviewUnit,
  selectedInterviewSources,
  setSelectedInterviewSources,
  interviewSubjects,
  handleStartInterview,
  loading,
  answerBoxRef,
  // Results
  recommendations,
  handleDownloadReport,
  reportDownloading,
  ResultsPanel,
  difficultyClass,
  candidateName = 'Candidate',
}) {
  const [showTranscriptDrawer, setShowTranscriptDrawer] = useState(false);
  const [showSidePanel, setShowSidePanel] = useState(true);
  const [sidePanelTab, setSidePanelTab] = useState('conversation');
  const [showCaptions, setShowCaptions] = useState(true);
  const [showMenuPopover, setShowMenuPopover] = useState(false);
  const [showCorrectAnswerModal, setShowCorrectAnswerModal] = useState(false);
  const [candidateCameraOn, setCandidateCameraOn] = useState(false);
  const [candidateStream, setCandidateStream] = useState(null);
  const [cameraLoading, setCameraLoading] = useState(false);
  const [cameraError, setCameraError] = useState('');
  const [isInterviewerSpeaking, setIsInterviewerSpeaking] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [showExitConfirm, setShowExitConfirm] = useState(false);
  const [availableVoices, setAvailableVoices] = useState([]);
  const [selectedVoiceName, setSelectedVoiceName] = useState(() => {
    try {
      return localStorage.getItem('smartinterview_voice_name') || '';
    } catch {
      return '';
    }
  });

  const candidateVideoRef = useRef(null);
  const containerRef = useRef(null);
  const menuRef = useRef(null);

  // Close three-dots menu when clicking outside
  useEffect(() => {
    function handleClickOutside(event) {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setShowMenuPopover(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // 1. Manage Candidate Webcam Feed
  async function toggleCandidateCamera() {
    if (candidateCameraOn) {
      if (candidateStream) releaseMediaStream(candidateStream);
      setCandidateStream(null);
      setCandidateCameraOn(false);
      return;
    }
    setCameraLoading(true);
    setCameraError('');
    try {
      const stream = await requestCandidateCamera();
      setCandidateStream(stream);
      setCandidateCameraOn(true);
      const [track] = stream.getVideoTracks();
      if (track) {
        track.onended = () => {
          setCandidateStream(null);
          setCandidateCameraOn(false);
        };
      }
    } catch (err) {
      setCameraError(cameraErrorMessage(err));
    } finally {
      setCameraLoading(false);
    }
  }

  useEffect(() => {
    if (candidateVideoRef.current && candidateStream) {
      candidateVideoRef.current.srcObject = candidateStream;
    }
  }, [candidateStream, candidateCameraOn]);

  // Clean up candidate stream on unmount
  useEffect(() => {
    return () => {
      if (candidateStream) releaseMediaStream(candidateStream);
    };
  }, [candidateStream]);

  // 2. Load browser speechSynthesis voices (handles async voiceschanged)
  useEffect(() => {
    if (!('speechSynthesis' in window)) return undefined;
    const synth = window.speechSynthesis;
    const loadVoices = () => {
      const voices = synth.getVoices() || [];
      if (voices.length > 0) {
        setAvailableVoices(voices);
        setSelectedVoiceName((prev) => {
          if (prev && voices.some((v) => v.name === prev)) return prev;
          const female = selectFemaleEnglishVoice(voices);
          const nextName = female?.name || voices[0]?.name || '';
          try {
            if (nextName) localStorage.setItem('smartinterview_voice_name', nextName);
          } catch {}
          return nextName;
        });
      }
    };
    loadVoices();
    synth.addEventListener?.('voiceschanged', loadVoices);
    return () => {
      synth.removeEventListener?.('voiceschanged', loadVoices);
    };
  }, []);

  const activeVoice =
    availableVoices.find((v) => v.name === selectedVoiceName) ||
    selectFemaleEnglishVoice(availableVoices) ||
    availableVoices[0] ||
    null;

  function handleVoiceChange(voiceName) {
    setSelectedVoiceName(voiceName);
    try {
      localStorage.setItem('smartinterview_voice_name', voiceName);
    } catch {}
  }

  // 2b. Text-to-Speech for Interviewer Question (explicitly assigns female voice)
  function speakQuestion(text) {
    if (!('speechSynthesis' in window) || typeof SpeechSynthesisUtterance === 'undefined' || !text) return;
    const synth = window.speechSynthesis;
    synth.cancel();
    const voices = availableVoices.length > 0 ? availableVoices : (synth.getVoices() || []);
    const chosenVoice =
      voices.find((v) => v.name === selectedVoiceName) ||
      selectFemaleEnglishVoice(voices) ||
      voices[0] ||
      null;
    const utterance = new SpeechSynthesisUtterance(text);
    if (chosenVoice) {
      utterance.voice = chosenVoice;
      utterance.lang = chosenVoice.lang || 'en-US';
    } else {
      utterance.lang = 'en-US';
    }
    utterance.rate = 0.98;
    utterance.pitch = 1.02;
    utterance.onstart = () => setIsInterviewerSpeaking(true);
    utterance.onend = () => setIsInterviewerSpeaking(false);
    utterance.onerror = () => setIsInterviewerSpeaking(false);
    synth.speak(utterance);
  }

  // Cancel speech on unmount or question change (VoiceInterviewControls handles auto-speak in voice mode)
  useEffect(() => {
    return () => {
      if ('speechSynthesis' in window) window.speechSynthesis.cancel();
      setIsInterviewerSpeaking(false);
    };
  }, [currentQuestion?.interaction_id, answerMode, isMuted, interviewPaused]);

  // 3. Fullscreen toggle
  function toggleFullscreen() {
    if (!document.fullscreenElement) {
      containerRef.current?.requestFullscreen?.().catch(() => {});
      setIsFullscreen(true);
    } else {
      document.exitFullscreen?.().catch(() => {});
      setIsFullscreen(false);
    }
  }

  // 4. Determine Female Interviewer Visual State
  const interviewerState = submittingAnswer || loading
    ? 'thinking'
    : isInterviewerSpeaking
    ? 'speaking'
    : answerMode === 'voice' && !interviewPaused && !evaluation
    ? 'listening'
    : 'idle';

  const isIntro = currentQuestion?.is_intro || currentQuestion?.question_order === 0;
  const totalQuestions = session?.total_questions || 20;
  const currentQNum = Math.min((session?.answered_questions || 0) + 1, totalQuestions);
  const progressPercent = Math.round(((session?.answered_questions || 0) / totalQuestions) * 100);

  // =========================================================================
  // VIEW A: PRE-INTERVIEW LOBBY (DEVICE CHECK & SETUP)
  // =========================================================================
  if (!session) {
    return (
      <div className="max-w-5xl mx-auto space-y-6 animate-fadeIn py-2">
        {/* Top Header Card */}
        <div className="bg-gradient-to-r from-teal-900 via-slate-900 to-indigo-950 text-white p-6 sm:p-8 rounded-3xl shadow-xl relative overflow-hidden">
          <div className="absolute -right-16 -top-16 w-64 h-64 bg-teal-500/15 rounded-full blur-3xl pointer-events-none" />
          <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
            <div>
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 backdrop-blur-md border border-white/20 text-xs font-semibold tracking-wide text-teal-200 mb-3">
                <Sparkles className="w-3.5 h-3.5 text-teal-300" />
                <span>Virtual Technical Interview Room</span>
              </div>
              <h1 className="text-2xl sm:text-3xl font-black tracking-tight text-white">
                Technical Video Interview
              </h1>
              <p className="text-sm text-slate-300 mt-2 max-w-xl leading-relaxed">
                Connect with our AI Technical Interviewer in a realistic video-call assessment.
                Questions adapt automatically based on your real-time responses and knowledge mastery.
              </p>
            </div>

            <div className="flex items-center gap-4">
              <div className="bg-white/10 backdrop-blur-md border border-white/15 px-4 py-3 rounded-2xl text-center">
                <span className="block text-xl font-bold text-white">Up to 20</span>
                <span className="text-[11px] font-medium text-teal-200 uppercase tracking-wider">Questions</span>
              </div>
              <div className="bg-white/10 backdrop-blur-md border border-white/15 px-4 py-3 rounded-2xl text-center">
                <span className="block text-xl font-bold text-white">Adaptive</span>
                <span className="text-[11px] font-medium text-teal-200 uppercase tracking-wider">Evaluation</span>
              </div>
            </div>
          </div>
        </div>

        {/* Setup Grid: Left Preview + Right Configuration */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left Preview Column (5 cols) */}
          <div className="lg:col-span-5 space-y-4">
            <div className="bg-white/90 backdrop-blur-xl border border-slate-200 rounded-3xl p-5 shadow-lg shadow-slate-900/5">
              <div className="aspect-video rounded-2xl overflow-hidden bg-slate-950 relative border border-slate-800 shadow-inner flex items-center justify-center">
                {candidateStream ? (
                  <video ref={candidateVideoRef} autoPlay muted playsInline className="w-full h-full object-cover transform -scale-x-100" />
                ) : (
                  <div className="text-center p-6 space-y-3">
                    <div className="w-12 h-12 rounded-full bg-teal-900/40 border border-teal-400/30 flex items-center justify-center mx-auto text-teal-300">
                      <Video className="w-6 h-6" />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-slate-200">Camera Check (Optional)</p>
                      <p className="text-xs text-slate-400 mt-1 max-w-xs">
                        Turn on your camera for a full real-world online video interview simulation.
                      </p>
                    </div>
                  </div>
                )}
                {/* Overlay Toggle Button */}
                <div className="absolute bottom-3 right-3">
                  <button
                    type="button"
                    onClick={toggleCandidateCamera}
                    disabled={cameraLoading}
                    className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900/80 backdrop-blur-md border border-white/20 text-xs font-semibold text-white shadow-lg hover:bg-slate-800 transition-all disabled:opacity-50"
                  >
                    {candidateCameraOn ? <CameraOff className="w-3.5 h-3.5 text-rose-400" /> : <Camera className="w-3.5 h-3.5 text-emerald-400" />}
                    <span>{candidateCameraOn ? 'Turn Off' : 'Check Camera'}</span>
                  </button>
                </div>
              </div>
              {cameraError && (
                <p className="mt-2 text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded-xl p-2.5 flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 flex-shrink-0" />
                  <span>{cameraError}</span>
                </p>
              )}

              {/* Ready Checklist */}
              <div className="mt-4 pt-4 border-t border-slate-100 space-y-2">
                <div className="flex items-center gap-2 text-xs text-slate-600 font-medium">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500 flex-shrink-0" />
                  <span>Sarah (Lead AI Interviewer) is online and ready</span>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-600 font-medium">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500 flex-shrink-0" />
                  <span>Speech-to-Text & Typed Answer modes supported</span>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-600 font-medium">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500 flex-shrink-0" />
                  <span>Instant transparent rubric scoring & model answers</span>
                </div>
              </div>
            </div>
          </div>

          {/* Right Configuration Column (7 cols) */}
          <div className="lg:col-span-7 bg-white/90 backdrop-blur-xl border border-slate-200 rounded-3xl p-6 sm:p-7 shadow-lg shadow-slate-900/5 flex flex-col justify-between">
            <div className="space-y-5">
              <div>
                <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
                  <ListFilter className="w-5 h-5 text-teal-600" />
                  <span>Interview Configuration</span>
                </h3>
                <p className="text-xs text-slate-500 mt-1">
                  Customize the subjects and knowledge sources for your upcoming session.
                </p>
              </div>

              {/* Resume Practice Toggle */}
              <label className={`flex items-start gap-3 rounded-2xl border p-4 transition-all cursor-pointer ${
                hasResume ? 'border-teal-200 bg-teal-50/50 hover:bg-teal-50' : 'border-slate-200 bg-slate-50 opacity-75'
              }`}>
                <input
                  type="checkbox"
                  checked={resumePractice}
                  disabled={!hasResume || profileLoading}
                  onChange={(e) => setResumePractice(e.target.checked)}
                  className="mt-1 h-4 w-4 rounded border-teal-300 text-teal-600 focus:ring-teal-500"
                />
                <div>
                  <span className="block text-sm font-bold text-slate-900">
                    Resume-Based Practice
                  </span>
                  <span className="block text-xs text-slate-600 mt-0.5">
                    Generate interview questions aligned with your uploaded resume experience and projects.
                  </span>
                  {!hasResume && !profileLoading && (
                    <span className="inline-block mt-2 text-[11px] font-semibold text-amber-700 bg-amber-100/70 px-2.5 py-0.5 rounded-full">
                      No resume uploaded yet — questions will use the knowledge base.
                    </span>
                  )}
                </div>
              </label>

              {/* Interview Subjects Fieldset */}
              <fieldset className="rounded-2xl border border-slate-200 bg-white p-4 space-y-3">
                <legend className="px-2 text-xs font-bold uppercase tracking-wider text-teal-700">
                  Select Knowledge Subjects
                </legend>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <label className={`flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-xs font-semibold cursor-pointer transition-all border ${
                    selectedInterviewSubject.includes('ALL')
                      ? 'bg-teal-600 text-white border-teal-600 shadow-md shadow-teal-600/20'
                      : 'bg-teal-50/60 text-slate-700 border-teal-100 hover:bg-teal-100/60'
                  }`}>
                    <input
                      type="checkbox"
                      checked={selectedInterviewSubject.includes('ALL')}
                      onChange={(e) => {
                        setSelectedInterviewSubject(e.target.checked ? ['ALL'] : []);
                        setSelectedInterviewUnit('');
                        setSelectedInterviewSources([]);
                      }}
                      className="sr-only"
                    />
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>All Indexed Subjects</span>
                  </label>

                  {interviewSubjects.map((subject) => {
                    const isSelected = !selectedInterviewSubject.includes('ALL') && selectedInterviewSubject.includes(subject.code);
                    return (
                      <label
                        key={subject.code}
                        className={`flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-xs font-semibold cursor-pointer transition-all border ${
                          isSelected
                            ? 'bg-teal-600 text-white border-teal-600 shadow-md shadow-teal-600/20'
                            : 'bg-white text-slate-700 border-slate-200 hover:border-teal-200 hover:bg-teal-50/30'
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={(e) => {
                            const next = e.target.checked
                              ? [...selectedInterviewSubject.filter((c) => c !== 'ALL'), subject.code]
                              : selectedInterviewSubject.filter((c) => c !== subject.code);
                            setSelectedInterviewSubject(next);
                            setSelectedInterviewUnit('');
                            setSelectedInterviewSources([]);
                          }}
                          className="sr-only"
                        />
                        <span className="w-2 h-2 rounded-full bg-current opacity-70" />
                        <span className="truncate">{subject.name}</span>
                      </label>
                    );
                  })}
                </div>
              </fieldset>

              {/* Single Subject Unit Filter */}
              {selectedInterviewSubject.length === 1 && selectedInterviewSubject[0] !== 'ALL' &&
                interviewSubjects.find((s) => s.code === selectedInterviewSubject[0])?.eligible_units?.length > 0 && (
                <div className="flex items-center gap-3">
                  <label className="text-xs font-semibold text-slate-700">Target Unit:</label>
                  <select
                    value={selectedInterviewUnit}
                    onChange={(e) => setSelectedInterviewUnit(e.target.value)}
                    className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-teal-500"
                  >
                    <option value="">All Units</option>
                    {interviewSubjects.find((s) => s.code === selectedInterviewSubject[0]).eligible_units.map((unit) => (
                      <option key={unit} value={unit}>Unit {unit}</option>
                    ))}
                  </select>
                </div>
              )}
            </div>

            {/* Launch Button */}
            <div className="pt-6 mt-6 border-t border-slate-100 flex items-center justify-between gap-4">
              <span className="text-xs text-slate-500">
                Ensure your audio is turned on before joining.
              </span>
              <button
                type="button"
                onClick={handleStartInterview}
                disabled={loading || selectedInterviewSubject.length === 0}
                className="px-6 py-3.5 rounded-2xl bg-gradient-to-r from-teal-600 via-teal-700 to-indigo-700 text-white font-bold text-sm shadow-xl shadow-teal-600/25 hover:shadow-teal-600/40 hover:scale-[1.02] active:scale-[0.98] transition-all flex items-center gap-2.5 disabled:opacity-50 disabled:pointer-events-none"
              >
                {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4 fill-white" />}
                <span>{loading ? 'Connecting Room...' : 'Join Video Interview'}</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // =========================================================================
  // VIEW B: POST-INTERVIEW COMPLETED / TERMINATED
  // =========================================================================
  if (!currentQuestion && (session.status === 'completed' || session.status === 'terminated')) {
    return (
      <div className="max-w-4xl mx-auto space-y-6 animate-fadeIn py-4">
        {/* Meeting Complete Header */}
        <div className="bg-gradient-to-r from-teal-900 via-slate-900 to-indigo-950 text-white p-7 rounded-3xl shadow-xl text-center relative overflow-hidden">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 text-xs font-semibold mb-3">
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>Interview Concluded Successfully</span>
          </div>
          <h2 className="text-2xl sm:text-3xl font-black">Official Technical Assessment Report</h2>
          <p className="text-sm text-slate-300 mt-1 max-w-lg mx-auto">
            Your conversational interview has concluded. Detailed rubric scores, benchmark feedback, and personalized study paths are generated below.
          </p>
        </div>

        {/* Existing ResultsPanel */}
        {ResultsPanel && (
          <ResultsPanel
            recommendations={recommendations}
            onDownload={() => handleDownloadReport(session?.id)}
            downloading={reportDownloading}
          />
        )}
      </div>
    );
  }

  // =========================================================================
  // VIEW C: REALISTIC CENTRAL VIDEO-INTERVIEW LAYOUT (MOCKUP MATCHING)
  // Female Interviewer as Main Focus, Question INSIDE Video, Answer Box Directly Below
  // =========================================================================
  return (
    <div
      ref={containerRef}
      className="interview-room-enter w-full min-w-0 h-full max-h-full box-border flex flex-col justify-between rounded-xl sm:rounded-2xl bg-[#F8FAF5] shadow-md border border-[#91AD89]/30 p-2 sm:p-3 gap-2.5 overflow-hidden select-none text-[#35483D]"
    >
      {/* 1. TOP INTERVIEW ROOM HEADER */}
      <header className="shrink-0 bg-white/95 backdrop-blur-md text-[#35483D] rounded-xl sm:rounded-2xl px-3 sm:px-4 py-2 flex items-center justify-between shadow-sm border border-[#91AD89]/25 gap-2">
        {/* Left: SmartInterview Brand + Subject + Stage + Progress */}
        <div className="flex items-center gap-2 min-w-0">
          <div className="w-7 h-7 rounded-lg bg-[#E9E3F4] border border-[#C9BDE5]/60 flex items-center justify-center shrink-0">
            <Sparkles className="w-3.5 h-3.5 text-[#405448]" />
          </div>
          <span className="font-extrabold text-xs sm:text-sm tracking-tight text-[#35483D] shrink-0">SmartInterview</span>
          <span className="text-[#91AD89]/60 font-light text-xs">|</span>
          <div className="flex items-center gap-1.5 text-[#405448] font-medium text-xs min-w-0">
            <span className="px-2 py-0.5 rounded-full bg-[#E9E3F4]/70 text-[#405448] text-[10px] font-bold shrink-0">
              {isIntro ? 'Warm-up' : `Q${currentQNum}`}
            </span>
            {currentQuestion?.topic && (
              <span className="text-[#405448]/85 truncate max-w-[180px] sm:max-w-[260px]">{currentQuestion.topic}</span>
            )}
          </div>
        </div>

        {/* Right: Panel Toggle + Time Left Countdown */}
        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => setShowSidePanel((prev) => !prev)}
            className={`hidden lg:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-[11px] font-semibold transition-colors ${
              showSidePanel
                ? 'bg-[#E9E3F4] border-[#C9BDE5] text-[#405448]'
                : 'bg-[#F8FAF5] border-[#91AD89]/30 text-[#405448] hover:bg-[#E9E3F4]/50'
            }`}
            title={showSidePanel ? 'Collapse conversation panel' : 'Expand conversation panel'}
          >
            <MessageSquare className="w-3.5 h-3.5" />
            <span>{showSidePanel ? 'Hide Panel' : 'Conversation'}</span>
          </button>

          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#F8FAF5] border border-[#91AD89]/30 text-[#405448] text-xs font-semibold shrink-0">
            <Clock className="w-3.5 h-3.5 text-[#91AD89]" />
            <span>{formatTime(timerSeconds)}</span>
          </div>
        </div>
      </header>

      {/* 2. MAIN 70/30 STAGE + CONVERSATION PANEL */}
      <div className={`flex-1 min-h-[200px] grid gap-2.5 overflow-hidden ${showSidePanel ? 'grid-cols-1 lg:grid-cols-[7fr_3fr]' : 'grid-cols-1'}`}>
        {/* LEFT (~70%): FULL-SIZE AVA STAGE + FLOATING CANDIDATE PiP */}
        <section className="relative min-h-[240px] rounded-xl sm:rounded-2xl overflow-hidden shadow-md border border-[#91AD89]/35 bg-[#E8D8C8]/30">
          <InterviewerAvatar
            state={interviewerState}
            interviewerName="Ava"
            roleTitle="AI Interviewer"
            isOnline={!interviewPaused}
            thinkingMessage={
              isIntro
                ? 'Saving introduction & preparing Question 1...'
                : 'Analyzing technical response & evaluating key concepts...'
            }
            onSpeakQuestion={() => {
              if (currentQuestion?.question_text) {
                speakQuestion(currentQuestion.question_text);
              }
            }}
            isSpeakingQuestion={isInterviewerSpeaking}
            onTogglePause={handleToggleInterviewPause}
            isPaused={interviewPaused}
          />

          {/* FLOATING CANDIDATE WEBCAM PiP (Bottom-Right, ~32-36% width, max 400px, 4:3) */}
          <div className="absolute bottom-3 right-3 z-20 w-[34%] min-w-[210px] max-w-[400px] aspect-[4/3] rounded-xl sm:rounded-2xl overflow-hidden border-2 border-[#F8FAF5] shadow-xl bg-[#F8FAF5] group transition-all">
            {candidateCameraOn && candidateStream ? (
              <video
                ref={candidateVideoRef}
                autoPlay
                muted
                playsInline
                className="w-full h-full object-cover transform -scale-x-100"
              />
            ) : (
              <div className="w-full h-full flex flex-col items-center justify-center bg-gradient-to-br from-[#F8FAF5] to-[#E8D8C8]/50 text-[#35483D] p-3 text-center">
                <div className="w-10 h-10 rounded-full bg-[#E9E3F4] border-2 border-[#C9BDE5] flex items-center justify-center text-[#405448] font-bold text-sm mb-1 shadow-sm">
                  {candidateName.charAt(0).toUpperCase()}
                </div>
                <span className="text-[11px] font-semibold text-[#405448]">Camera Off</span>
              </div>
            )}

            {/* Candidate Tile Badge */}
            <div className="absolute bottom-1.5 left-1.5 right-1.5 flex items-center justify-between px-2 py-0.5 rounded-lg bg-[#F8FAF5]/95 border border-[#91AD89]/30 text-[10px] text-[#35483D] shadow-sm">
              <span className="truncate font-semibold">{candidateName} (You)</span>
              <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${answerMode === 'voice' ? 'bg-[#91AD89]' : 'bg-[#C9BDE5]'}`} />
            </div>

            {/* Quick Camera Toggle */}
            <button
              type="button"
              onClick={toggleCandidateCamera}
              className="absolute top-1.5 right-1.5 p-1.5 rounded-lg bg-[#F8FAF5]/95 text-[#405448] border border-[#91AD89]/35 shadow-sm hover:bg-[#E9E3F4] transition-colors"
              title={candidateCameraOn ? 'Turn camera off' : 'Turn camera on'}
            >
              {candidateCameraOn ? <CameraOff className="w-3.5 h-3.5" /> : <Camera className="w-3.5 h-3.5" />}
            </button>
          </div>

          {/* CLEAN BOTTOM QUESTION CAPTION OVERLAY (Below Ava's face, clear of enlarged bottom-right PiP) */}
          {showCaptions && currentQuestion && (
            <div className="absolute bottom-14 left-3 right-[37%] z-20 pointer-events-none flex justify-start">
              <div className="pointer-events-auto max-w-2xl w-full bg-[#F8FAF5]/95 backdrop-blur-md rounded-xl px-4 py-2.5 border border-[#91AD89]/50 shadow-md flex items-start gap-3">
                <div className="min-w-0 flex-1">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-[#405448] mb-0.5">
                    {isIntro ? 'Warm-up · Introduction' : `Question ${currentQNum}`}
                  </p>
                  <p className="text-[#35483D] text-xs sm:text-sm font-medium leading-relaxed break-words">
                    {currentQuestion.question_text}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    if (currentQuestion?.question_text) {
                      speakQuestion(currentQuestion.question_text);
                    }
                  }}
                  className={`p-2 rounded-lg border transition-colors shrink-0 ${
                    isInterviewerSpeaking
                      ? 'bg-[#B8D8C2] border-[#405448]/40 text-[#35483D]'
                      : 'bg-white border-[#91AD89]/40 text-[#405448] hover:bg-[#E9E3F4]'
                  }`}
                  title="Listen to question spoken aloud"
                >
                  <Volume2 className={`w-4 h-4 ${isInterviewerSpeaking ? 'animate-pulse' : ''}`} />
                </button>
              </div>
            </div>
          )}

          {/* PAUSED OVERLAY */}
          {interviewPaused && (
            <div className="absolute inset-0 z-40 rounded-xl sm:rounded-2xl bg-[#F8FAF5]/85 backdrop-blur-md flex flex-col items-center justify-center text-[#35483D] space-y-2.5 p-4">
              <div className="w-12 h-12 rounded-full bg-[#E9E3F4] border border-[#C9BDE5] flex items-center justify-center text-[#405448]">
                <Pause className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-bold text-[#35483D]">Interview Session Paused</h3>
              <p className="text-xs text-[#405448]/80 max-w-sm text-center">
                Timer and assessment are paused. Press Resume when you are ready to continue.
              </p>
              <button
                type="button"
                onClick={handleToggleInterviewPause}
                className="px-5 py-2 rounded-xl bg-[#405448] hover:bg-[#35483D] text-[#F8FAF5] font-bold text-xs shadow-sm transition-all"
              >
                Resume Interview
              </button>
            </div>
          )}
        </section>

        {/* RIGHT (~30%): DEDICATED CONVERSATION & TRANSCRIPT PANEL */}
        {showSidePanel && (
          <aside
            aria-label="Conversation and transcript panel"
            className="hidden lg:flex flex-col rounded-xl sm:rounded-2xl bg-white/95 border border-[#91AD89]/30 shadow-sm overflow-hidden min-h-0"
          >
            {/* Panel Tabs */}
            <div className="shrink-0 flex items-center justify-between px-3 py-2 border-b border-[#91AD89]/20 bg-[#F8FAF5]/80">
              <div className="flex items-center gap-1 bg-[#E9E3F4]/50 p-0.5 rounded-lg border border-[#C9BDE5]/40">
                <button
                  type="button"
                  onClick={() => setSidePanelTab('conversation')}
                  className={`px-2.5 py-1 rounded-md text-[11px] font-bold transition-colors ${
                    sidePanelTab === 'conversation'
                      ? 'bg-[#405448] text-[#F8FAF5] shadow-sm'
                      : 'text-[#405448] hover:bg-white/60'
                  }`}
                >
                  Conversation
                </button>
                <button
                  type="button"
                  onClick={() => setSidePanelTab('transcript')}
                  className={`px-2.5 py-1 rounded-md text-[11px] font-bold transition-colors ${
                    sidePanelTab === 'transcript'
                      ? 'bg-[#405448] text-[#F8FAF5] shadow-sm'
                      : 'text-[#405448] hover:bg-white/60'
                  }`}
                >
                  Transcript
                </button>
              </div>
              <span className="text-[10px] font-semibold text-[#405448]/70">
                {session?.interactions?.length || 0} turns
              </span>
            </div>

            {/* Scrollable Panel Body */}
            <div className="flex-1 overflow-y-auto p-3.5 space-y-3 text-xs sm:text-[13px]">
              {sidePanelTab === 'conversation' ? (
                <>
                  {/* Current Question */}
                  {currentQuestion && (
                    <div className="p-3 rounded-xl bg-[#F8FAF5] border border-[#91AD89]/35 space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="text-[11px] font-bold uppercase tracking-wider text-[#405448]">
                          Ava · {isIntro ? 'Warm-up' : `Question ${currentQNum}`}
                        </span>
                      </div>
                      <p className="text-[#35483D] font-medium leading-relaxed">
                        {currentQuestion.question_text}
                      </p>
                    </div>
                  )}

                  {/* Candidate Current Answer / Transcript (only when actual data exists) */}
                  {answerText?.trim() && (
                    <div className="p-3 rounded-xl bg-[#E9E3F4]/55 border border-[#C9BDE5]/70 space-y-1.5">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-[#405448]">
                        {candidateName} (Current)
                      </span>
                      <p className="text-[#35483D] leading-relaxed whitespace-pre-wrap">
                        {answerText}
                      </p>
                    </div>
                  )}
                </>
              ) : (
                /* Transcript Tab */
                <div className="space-y-3">
                  {Array.isArray(session?.interactions) && session.interactions.length > 0 ? (
                    session.interactions.map((item, idx) => (
                      <div key={item.interaction_id || idx} className="space-y-1.5 pb-2.5 border-b border-[#91AD89]/20 last:border-none">
                        <p className="text-xs font-bold text-[#405448]">
                          Ava: <span className="font-normal text-[#35483D]">{item.question_text}</span>
                        </p>
                        {item.answer_text && (
                          <p className="text-xs font-bold text-[#405448]">
                            {candidateName}: <span className="font-normal text-[#35483D]">{item.answer_text}</span>
                          </p>
                        )}
                      </div>
                    ))
                  ) : (
                    <p className="text-xs text-[#405448]/75 text-center py-6">
                      Transcript will appear here as you progress through the interview.
                    </p>
                  )}
                </div>
              )}
            </div>
          </aside>
        )}
      </div>

      {/* 3. ANSWER CARD DIRECTLY BELOW QUESTION CAPTION */}
      <section className="shrink-0 bg-white/95 backdrop-blur-xl border border-[#91AD89]/30 rounded-xl sm:rounded-2xl p-2.5 sm:p-3 shadow-sm space-y-2">
        {/* Error Alert with Graceful Retry */}
        {interviewError && (
          <div className="p-2.5 rounded-xl bg-rose-50 border border-rose-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-rose-800 text-xs animate-fadeIn">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-3.5 h-3.5 text-rose-600 shrink-0" />
              <span>{interviewError}</span>
            </div>
            {handleRetryQuestion && (
              <button
                type="button"
                onClick={handleRetryQuestion}
                disabled={submittingAnswer}
                className="px-3 py-1 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-bold text-xs shadow-sm transition-all flex items-center justify-center gap-1.5 shrink-0"
              >
                <RotateCcw className="w-3 h-3" />
                <span>Retry Loading Question</span>
              </button>
            )}
          </div>
        )}

        {/* TYPING MODE ANSWER INPUT */}
        {answerMode === 'text' && (
          <div className="space-y-2.5">
            <div className="relative">
              <textarea
                id="interview-answer-input"
                ref={answerBoxRef}
                rows={3}
                value={answerText}
                onChange={(e) => setAnswerText(e.target.value)}
                onKeyDown={(e) => {
                  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                    e.preventDefault();
                    if (!submittingAnswer && answerText.trim() && !interviewPaused && !evaluation) {
                      handleSubmitAnswer();
                    }
                  }
                }}
                disabled={submittingAnswer || interviewPaused || Boolean(evaluation)}
                placeholder={
                  isIntro
                    ? "Type your introduction here (e.g. My name is Alex, I am a backend software engineer...)"
                    : "Type your answer here... (Ctrl+Enter to submit)"
                }
                className="w-full rounded-xl bg-white border-2 border-[#91AD89]/60 focus:border-[#405448] focus:ring-2 focus:ring-[#91AD89]/30 focus:outline-none p-3 pr-9 text-[#35483D] text-xs sm:text-sm placeholder:text-[#405448]/60 resize-none leading-relaxed min-h-[68px] max-h-[110px] overflow-y-auto transition-all disabled:bg-[#F8FAF5] disabled:opacity-60"
              />
              <div className="absolute top-3 right-3 text-[#91AD89]">
                <Code className="w-4 h-4" />
              </div>
            </div>

            <div className="flex items-center justify-between gap-3 pt-1">
              <div className="flex items-center gap-2 text-xs text-[#405448]/80 font-medium">
                <span>{answerText.length} characters</span>
                {isIntro && (
                  <span className="px-2 py-0.5 rounded-full bg-[#E9E3F4] text-[#405448] text-[11px] font-semibold">
                    Intro warm-up
                  </span>
                )}
              </div>

              <button
                type="button"
                onClick={() => handleSubmitAnswer()}
                disabled={submittingAnswer || !answerText.trim() || interviewPaused || Boolean(evaluation)}
                className="px-5 py-2 rounded-xl bg-[#405448] hover:bg-[#35483D] focus:outline-none focus:ring-2 focus:ring-[#91AD89] text-[#F8FAF5] font-semibold text-xs sm:text-sm shadow-sm flex items-center gap-2 transition-all disabled:opacity-45 disabled:pointer-events-none"
              >
                {submittingAnswer ? (
                  <>
                    <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                    <span>{isIntro ? 'Saving Intro...' : 'Evaluating...'}</span>
                  </>
                ) : (
                  <>
                    <Send className="w-3.5 h-3.5" />
                    <span>Submit Answer</span>
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {/* VOICE MODE ANSWER INPUT */}
        {session && currentQuestion && answerMode === 'voice' && (
          <VoiceInterviewControls
            question={currentQuestion}
            answerText={answerText}
            onAnswerTextChange={setAnswerText}
            onSubmitAnswer={handleSubmitAnswer}
            isProcessing={submittingAnswer || loading}
            answerLocked={Boolean(evaluation)}
            completed={['completed', 'terminated'].includes(session.status)}
            isPaused={interviewPaused}
          />
        )}
      </section>

      {/* 4. POST-SUBMISSION STATUS / BANNER */}
      {evaluation && !isIntro && (
        <div className="shrink-0 bg-[#E9E3F4]/70 text-[#35483D] rounded-xl sm:rounded-2xl px-3 sm:px-4 py-2 shadow-sm border border-[#C9BDE5] flex items-center justify-between gap-2 animate-fadeIn">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-7 h-7 rounded-lg bg-[#B8D8C2]/60 border border-[#91AD89]/40 flex items-center justify-center shrink-0">
              <Sparkles className="w-4 h-4 text-[#405448]" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="font-bold text-xs sm:text-sm text-[#35483D]">Answer Evaluated</span>
                <span className="text-[10px] sm:text-xs px-2 py-0.5 rounded-full bg-[#B8D8C2]/60 text-[#35483D] border border-[#91AD89]/40 font-bold">
                  Score: {Math.round(evaluation.overall_score)}%
                </span>
              </div>
              <p className="text-[10px] text-[#405448]/80 truncate hidden sm:block">
                View benchmark answer or proceed to next question.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setShowCorrectAnswerModal(true)}
              className="px-3 py-1.5 rounded-lg bg-[#F8FAF5] hover:bg-white text-[#405448] border border-[#91AD89]/40 font-bold text-xs shadow-sm transition-all flex items-center gap-1.5"
            >
              <Sparkles className="w-3.5 h-3.5 text-[#405448]" />
              <span>View Correct Answer</span>
            </button>

            <button
              type="button"
              onClick={handleNextQuestion}
              disabled={loading}
              className="px-3.5 py-1.5 rounded-lg bg-[#405448] hover:bg-[#35483D] text-[#F8FAF5] font-semibold text-xs transition-all flex items-center gap-1.5 shadow-sm"
            >
              <span>{loading ? 'Loading...' : 'Next Question'}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* 5. STREAK DECISION MODAL (If 5 weak consecutive answers) */}
      {evaluation?.transparent_rubric?.streak_decision?.decision === 'pending' && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 space-y-2">
          <p className="text-xs font-bold text-amber-950">
            Five consecutive answers fell below benchmark criteria. Do you wish to continue practice or conclude the interview?
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => handleStreakDecision('continue')}
              disabled={loading}
              className="flex-1 py-1.5 rounded-lg bg-teal-700 text-white text-xs font-bold shadow-sm"
            >
              Continue Practice
            </button>
            <button
              type="button"
              onClick={() => handleStreakDecision('end')}
              disabled={loading}
              className="flex-1 py-1.5 rounded-lg border border-rose-300 bg-white text-rose-700 text-xs font-bold"
            >
              Conclude Interview
            </button>
          </div>
        </div>
      )}

      {/* 6. COMPACT INTERVIEW CONTROLS DOCK */}
      <nav aria-label="Interview controls" className="shrink-0 relative z-30">
        <div className="bg-white/95 backdrop-blur-md text-[#35483D] rounded-full px-4 sm:px-6 py-1.5 shadow-md flex items-center justify-between max-w-lg mx-auto border border-[#91AD89]/30">
          <div className="flex items-center gap-2.5 sm:gap-3 mx-auto sm:mx-0">
            {/* Candidate Mic Toggle Button */}
            <button
              type="button"
              onClick={() => {
                if (answerMode === 'voice') {
                  setIsMuted(!isMuted);
                } else {
                  handleAnswerModeChange('voice');
                  setIsMuted(false);
                }
              }}
              disabled={submittingAnswer || !currentQuestion || session?.status !== 'in_progress'}
              className={`w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center transition-all border disabled:opacity-40 disabled:pointer-events-none ${
                answerMode === 'voice' && !isMuted
                  ? 'bg-[#B8D8C2] text-[#35483D] border-[#91AD89] ring-2 ring-[#91AD89]/40'
                  : isMuted
                  ? 'bg-rose-50 text-rose-700 border-rose-300'
                  : 'bg-[#F8FAF5] text-[#405448] border-[#91AD89]/30 hover:bg-[#E9E3F4]'
              }`}
              title={answerMode === 'voice' && !isMuted ? 'Microphone On (Click to Mute)' : 'Microphone Off (Click to Unmute)'}
            >
              {answerMode === 'voice' && !isMuted ? <Mic className="w-4 h-4 text-[#35483D]" /> : <MicOff className="w-4 h-4" />}
            </button>

            {/* Candidate Camera Toggle Button */}
            <button
              type="button"
              onClick={toggleCandidateCamera}
              disabled={cameraLoading}
              className={`w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center transition-all border disabled:opacity-40 disabled:pointer-events-none ${
                candidateCameraOn
                  ? 'bg-[#B8D8C2] text-[#35483D] border-[#91AD89] ring-2 ring-[#91AD89]/40'
                  : 'bg-[#F8FAF5] text-[#405448] border-[#91AD89]/30 hover:bg-[#E9E3F4]'
              }`}
              title={candidateCameraOn ? 'Camera On (Click to Turn Off)' : 'Camera Off (Click to Turn On)'}
            >
              {candidateCameraOn ? <Camera className="w-4 h-4 text-[#35483D]" /> : <CameraOff className="w-4 h-4" />}
            </button>

            {/* End Call Button */}
            <button
              type="button"
              onClick={() => setShowExitConfirm(true)}
              className="w-10 h-10 sm:w-11 sm:h-11 rounded-full bg-rose-600 hover:bg-rose-700 text-white flex items-center justify-center shadow-sm transition-transform hover:scale-105 active:scale-95"
              title="End Interview Call"
            >
              <PhoneOff className="w-4 h-4" />
            </button>

            {/* Captions Toggle Button */}
            <button
              type="button"
              onClick={() => setShowCaptions((prev) => !prev)}
              className={`w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center transition-all border ${
                showCaptions
                  ? 'bg-[#E9E3F4] text-[#405448] border-[#C9BDE5]'
                  : 'bg-[#F8FAF5] text-[#405448]/60 border-[#91AD89]/30 hover:bg-[#E9E3F4]'
              }`}
              title={showCaptions ? 'Hide Captions' : 'Show Captions'}
            >
              <MessageSquare className="w-4 h-4" />
            </button>

            {/* Mode Button (Typing vs Voice) */}
            <button
              type="button"
              onClick={() => handleAnswerModeChange(answerMode === 'voice' ? 'text' : 'voice')}
              disabled={submittingAnswer || !currentQuestion}
              className={`w-9 h-9 sm:w-10 sm:h-10 rounded-full flex items-center justify-center transition-all border disabled:opacity-40 disabled:pointer-events-none ${
                answerMode === 'voice'
                  ? 'bg-[#E9E3F4] text-[#405448] border-[#C9BDE5] ring-2 ring-[#C9BDE5]/50'
                  : 'bg-[#F8FAF5] text-[#405448] border-[#91AD89]/30 hover:bg-[#E9E3F4]'
              }`}
              title={answerMode === 'voice' ? 'Mode: Voice (Click for Typing mode)' : 'Mode: Typing (Click for Voice mode)'}
            >
              {answerMode === 'voice' ? <Mic className="w-4 h-4 text-[#405448]" /> : <Monitor className="w-4 h-4 text-[#405448]" />}
            </button>

            {/* Three Dots Button (...) */}
            <div className="relative" ref={menuRef}>
              <button
                type="button"
                onClick={() => setShowMenuPopover(!showMenuPopover)}
                className={`w-9 h-9 sm:w-10 sm:h-10 rounded-full bg-[#F8FAF5] hover:bg-[#E9E3F4] text-[#405448] border border-[#91AD89]/30 flex items-center justify-center relative transition-all ${
                  evaluation ? 'ring-2 ring-[#C9BDE5]' : ''
                }`}
                title="More Options / View Correct Answer"
              >
                <MoreHorizontal className="w-4 h-4" />
                {evaluation && (
                  <>
                    <span className="absolute -top-1 -right-1 w-3 h-3 bg-[#405448] rounded-full animate-ping" />
                    <span className="absolute -top-1 -right-1 w-3 h-3 bg-[#405448] rounded-full flex items-center justify-center text-[7px] font-black text-white">✓</span>
                  </>
                )}
              </button>

              {/* Three Dots Popover Menu */}
              {showMenuPopover && (
                <div className="absolute bottom-12 left-1/2 -translate-x-1/2 w-72 rounded-2xl bg-[#F8FAF5] border border-[#91AD89]/40 shadow-xl p-2.5 z-50 text-left animate-fadeIn text-[#35483D]">
                  {evaluation && !isIntro && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowMenuPopover(false);
                        setShowCorrectAnswerModal(true);
                      }}
                      className="w-full text-left px-3.5 py-2.5 rounded-xl bg-[#405448] hover:bg-[#35483D] text-[#F8FAF5] font-bold text-xs flex items-center gap-2.5 shadow-sm transition-all mb-1.5"
                    >
                      <Sparkles className="w-4 h-4 text-[#B8D8C2] shrink-0" />
                      <div className="min-w-0">
                        <div className="leading-tight">View Correct Answer</div>
                        <div className="text-[10px] text-[#E8D8C8] font-normal">Benchmark & rubric scores</div>
                      </div>
                    </button>
                  )}

                  {/* Voice Setting & Test Speech Preview */}
                  <div className="px-2.5 py-2 mb-1.5 rounded-xl bg-white border border-[#91AD89]/25 space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-bold text-[#405448] flex items-center gap-1.5">
                        <Volume2 className="w-3.5 h-3.5 text-[#91AD89]" />
                        Interviewer Voice
                      </span>
                      <button
                        type="button"
                        onClick={() => speakQuestion("Hello, I am Ava, your AI interviewer. Let's begin.")}
                        className="px-2 py-0.5 rounded-md bg-[#E9E3F4] hover:bg-[#C9BDE5]/50 text-[#405448] text-[10px] font-bold transition-colors"
                      >
                        Test Voice
                      </button>
                    </div>
                    {availableVoices.length > 0 ? (
                      <select
                        value={activeVoice?.name || ''}
                        onChange={(e) => handleVoiceChange(e.target.value)}
                        className="w-full text-[11px] bg-[#F8FAF5] border border-[#91AD89]/30 rounded-lg px-2 py-1 text-[#35483D] focus:outline-none focus:ring-1 focus:ring-[#91AD89]"
                      >
                        {availableVoices.map((v) => (
                          <option key={v.name} value={v.name}>
                            {v.name} ({v.lang})
                          </option>
                        ))}
                      </select>
                    ) : (
                      <p className="text-[10px] text-[#405448]/70">Loading browser voices...</p>
                    )}
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      setShowMenuPopover(false);
                      setShowTranscriptDrawer(true);
                    }}
                    className="w-full text-left px-3 py-2 rounded-xl text-[#35483D] hover:bg-[#E9E3F4]/60 text-xs font-semibold flex items-center gap-2.5 transition-colors"
                  >
                    <MessageSquare className="w-4 h-4 text-[#405448] shrink-0" />
                    <span>Full Meeting Transcript</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setShowMenuPopover(false);
                      handleToggleInterviewPause();
                    }}
                    className="w-full text-left px-3 py-2 rounded-xl text-[#35483D] hover:bg-[#E9E3F4]/60 text-xs font-semibold flex items-center gap-2.5 transition-colors"
                  >
                    {interviewPaused ? <Play className="w-4 h-4 text-[#405448] shrink-0" /> : <Pause className="w-4 h-4 text-[#405448] shrink-0" />}
                    <span>{interviewPaused ? 'Resume Interview' : 'Pause Interview'}</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setShowMenuPopover(false);
                      toggleFullscreen();
                    }}
                    className="w-full text-left px-3 py-2 rounded-xl text-[#35483D] hover:bg-[#E9E3F4]/60 text-xs font-semibold flex items-center gap-2.5 transition-colors"
                  >
                    {isFullscreen ? <Minimize2 className="w-4 h-4 text-purple-400 shrink-0" /> : <Maximize2 className="w-4 h-4 text-purple-400 shrink-0" />}
                    <span>{isFullscreen ? 'Exit Fullscreen' : 'Enter Fullscreen'}</span>
                  </button>
                </div>
              )}
            </div>
          </div>

          {/* Right: Time Left Countdown */}
          <div className="hidden sm:flex items-center gap-2 text-purple-200 pl-3 border-l border-white/15">
            <Clock className="w-4 h-4 text-purple-300" />
            <div className="text-right">
              <div className="text-[8px] uppercase font-bold text-slate-400 leading-none">Time Left</div>
              <div className="text-xs font-extrabold text-white leading-tight font-mono">{formatTime(timerSeconds)}</div>
            </div>
          </div>
        </div>
      </nav>

      {/* 7. CORRECT MODEL ANSWER & RUBRIC MODAL */}
      {showCorrectAnswerModal && evaluation && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-md animate-fadeIn">
          <div className="bg-[#1e1b38] border border-purple-400/40 rounded-3xl max-w-2xl w-full p-6 shadow-2xl text-white space-y-5 max-h-[90vh] overflow-y-auto">
            {/* Modal Header */}
            <div className="flex items-center justify-between pb-3 border-b border-white/15">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-purple-600/30 border border-purple-400/40 flex items-center justify-center">
                  <Sparkles className="w-4 h-4 text-purple-300" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-white">Benchmark Correct Model Answer</h3>
                  <p className="text-xs text-purple-300 font-medium">
                    {currentQuestion?.topic || 'Technical Assessment'} · Question {currentQNum}
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => setShowCorrectAnswerModal(false)}
                className="p-1.5 rounded-xl text-slate-400 hover:text-white hover:bg-white/10 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Question Prompt */}
            <div className="p-3.5 rounded-2xl bg-white/5 border border-white/10 space-y-1">
              <p className="text-[10px] font-bold uppercase tracking-wider text-purple-300">Question</p>
              <p className="text-sm text-slate-100 font-medium">{currentQuestion?.question_text}</p>
            </div>

            {/* Benchmark Model Answer */}
            {evaluation.correct_answer && (
              <div className="p-4 rounded-2xl bg-emerald-950/40 border border-emerald-400/40 space-y-2">
                <div className="flex items-center gap-2 text-emerald-300 font-bold text-xs uppercase tracking-wider">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  <span>Official Correct / Benchmark Answer</span>
                </div>
                <div className="text-xs sm:text-sm text-slate-100 leading-relaxed whitespace-pre-wrap pl-1 font-mono bg-black/20 p-3 rounded-xl border border-white/5">
                  {evaluation.correct_answer}
                </div>
              </div>
            )}

            {/* Candidate's Submitted Answer */}
            <div className="p-3.5 rounded-2xl bg-white/5 border border-white/10 space-y-1.5">
              <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Your Submitted Answer</p>
              <p className="text-xs text-slate-200 leading-relaxed max-h-32 overflow-y-auto whitespace-pre-wrap pl-1">
                {evaluation.candidate_answer || answerText || 'No response recorded'}
              </p>
            </div>

            {/* Score & Rubric Breakdown */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-center">
              <div className="p-2.5 rounded-xl bg-purple-950/60 border border-purple-400/30">
                <span className="block text-[10px] font-bold text-purple-300 uppercase">Overall</span>
                <span className="text-lg font-black text-white">{Math.round(evaluation.overall_score)}%</span>
              </div>
              <div className="p-2.5 rounded-xl bg-purple-950/60 border border-purple-400/30">
                <span className="block text-[10px] font-bold text-purple-300 uppercase">Semantic</span>
                <span className="text-lg font-black text-white">{Math.round(evaluation.semantic_score)}%</span>
              </div>
              <div className="p-2.5 rounded-xl bg-purple-950/60 border border-purple-400/30">
                <span className="block text-[10px] font-bold text-purple-300 uppercase">Concepts</span>
                <span className="text-lg font-black text-white">{Math.round(evaluation.concept_score)}%</span>
              </div>
              <div className="p-2.5 rounded-xl bg-purple-950/60 border border-purple-400/30">
                <span className="block text-[10px] font-bold text-purple-300 uppercase">Clarity</span>
                <span className="text-lg font-black text-white">{Math.round(evaluation.clarity_score)}%</span>
              </div>
            </div>

            {/* Feedback */}
            {evaluation.feedback && (
              <div className="p-3.5 rounded-2xl bg-purple-950/40 border border-purple-400/20 space-y-1">
                <p className="text-[10px] font-bold uppercase tracking-wider text-purple-300">Interviewer Feedback</p>
                <p className="text-xs text-slate-200 leading-relaxed">{evaluation.feedback}</p>
              </div>
            )}

            {/* Modal Actions */}
            <div className="pt-2 flex items-center justify-end gap-3">
              <button
                type="button"
                onClick={() => setShowCorrectAnswerModal(false)}
                className="px-4 py-2.5 rounded-xl bg-white/10 hover:bg-white/15 text-white font-semibold text-xs border border-white/20 transition-all"
              >
                Close
              </button>
              <button
                type="button"
                onClick={() => {
                  setShowCorrectAnswerModal(false);
                  handleNextQuestion();
                }}
                disabled={loading}
                className="px-6 py-2.5 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white font-bold text-xs shadow-lg shadow-purple-600/30 transition-all flex items-center gap-2 disabled:opacity-50"
              >
                <span>{loading ? 'Formulating Next Question...' : 'Proceed to Next Question'}</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 8. SLIDE-OVER MEETING TRANSCRIPT DRAWER */}
      {showTranscriptDrawer && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/60 backdrop-blur-sm animate-fadeIn">
          <div className="bg-white w-full max-w-lg h-full shadow-2xl border-l border-slate-200 flex flex-col justify-between">
            {/* Drawer Header */}
            <div className="p-5 border-b border-slate-200 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <MessageSquare className="w-5 h-5 text-teal-600" />
                <h3 className="text-base font-extrabold text-slate-900">Meeting Transcript Protocol</h3>
              </div>
              <button
                type="button"
                onClick={() => setShowTranscriptDrawer(false)}
                className="p-1.5 rounded-xl text-slate-400 hover:text-slate-800 hover:bg-slate-100 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Transcript Timeline Content */}
            <div className="p-5 overflow-y-auto space-y-4 flex-1">
              <div className="flex items-center justify-between text-xs font-bold text-slate-500 pb-2 border-b border-slate-100">
                <span>Recorded Rounds</span>
                <span>{session?.interactions?.length || 0} rounds</span>
              </div>

              {session?.interactions && session.interactions.length > 0 ? (
                session.interactions.map((interaction, idx) => (
                  <div key={interaction.id || idx} className="p-4 rounded-2xl bg-slate-50 border border-slate-200 text-xs space-y-2.5">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-teal-800">
                        Round {interaction.question_order ?? idx + 1}: {interaction.topic || 'Assessment'}
                      </span>
                      {interaction.overall_score != null && (
                        <span className="font-extrabold px-2 py-0.5 rounded-md bg-teal-100 text-teal-800">
                          {Math.round(interaction.overall_score)}%
                        </span>
                      )}
                    </div>
                    <div className="p-2.5 rounded-xl bg-white border border-slate-200 text-slate-800">
                      <span className="block font-bold text-[10px] uppercase text-slate-400 mb-0.5">Sarah (Interviewer)</span>
                      {interaction.question_text}
                    </div>
                    <div className="p-2.5 rounded-xl bg-teal-50/50 border border-teal-100 text-slate-800">
                      <span className="block font-bold text-[10px] uppercase text-teal-600 mb-0.5">{candidateName}</span>
                      {interaction.candidate_answer || <span className="italic text-slate-400">No response recorded</span>}
                    </div>
                    {interaction.feedback && (
                      <p className="text-[11px] text-slate-600 bg-amber-50/70 p-2 rounded-lg border border-amber-100">
                        <span className="font-semibold text-amber-800">Interviewer Note: </span>
                        {interaction.feedback}
                      </p>
                    )}
                  </div>
                ))
              ) : (
                <div className="text-center py-12 text-slate-400 space-y-2">
                  <MessageSquare className="w-8 h-8 mx-auto text-teal-300 opacity-60" />
                  <p className="text-xs font-medium">No answered rounds recorded yet.</p>
                  <p className="text-[11px] text-slate-400 max-w-xs mx-auto">
                    As you submit answers to the interviewer, each question, candidate response, and evaluation will appear here in chronological order.
                  </p>
                </div>
              )}
            </div>

            {/* Drawer Footer */}
            <div className="p-4 border-t border-slate-200 bg-slate-50 text-right">
              <button
                type="button"
                onClick={() => setShowTranscriptDrawer(false)}
                className="px-5 py-2.5 rounded-xl bg-slate-900 text-white text-xs font-bold hover:bg-slate-800 transition-all"
              >
                Close Transcript
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 7. CONFIRM END INTERVIEW MODAL */}
      {showExitConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/75 backdrop-blur-md animate-fadeIn">
          <div className="bg-white rounded-3xl p-6 max-w-md w-full shadow-2xl border border-slate-200 space-y-4">
            <div className="w-12 h-12 rounded-2xl bg-rose-50 border border-rose-200 flex items-center justify-center text-rose-600 mx-auto">
              <PhoneOff className="w-6 h-6" />
            </div>
            <div className="text-center space-y-1">
              <h3 className="text-lg font-bold text-slate-900">End Interview Call?</h3>
              <p className="text-xs text-slate-500">
                Are you sure you want to conclude this interview session? Your answered questions will be saved and your final evaluation report will be generated.
              </p>
            </div>
            <div className="flex gap-3 pt-2">
              <button
                type="button"
                onClick={() => setShowExitConfirm(false)}
                className="flex-1 py-2.5 rounded-xl border border-slate-200 font-semibold text-slate-700 text-xs hover:bg-slate-50 transition-all"
              >
                Return to Call
              </button>
              <button
                type="button"
                onClick={() => {
                  setShowExitConfirm(false);
                  handleExitInterviewRoom();
                }}
                className="flex-1 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-700 font-bold text-white text-xs shadow-md shadow-rose-600/30 transition-all"
              >
                End & Exit
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
