import React, { useState, useEffect, useRef, lazy, Suspense } from 'react';
import {
  Terminal, Code, Play, CheckCircle2, XCircle, AlertCircle, Clock, Sparkles,
  Filter, ChevronRight, ArrowLeft, RefreshCw, Layers, Award, Target,
  HelpCircle, Check, Send, RotateCcw, FileCode, Zap, Cpu, History
} from 'lucide-react';
import {
  getCodingQuestionsApi,
  getCodingQuestionApi,
  startCodingSessionApi,
  getCodingSessionApi,
  saveCodingSessionApi,
  abandonCodingSessionApi,
  runCodeApi,
  submitCodeApi,
  getCodingSubmissionsApi,
  getCodingStatsApi,
} from './api';
import { createInterviewPresenceHandler } from './interviewPresence';

const DIFFICULTY_BADGES = {
  easy: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  medium: 'bg-amber-100 text-amber-800 border-amber-200',
  hard: 'bg-rose-100 text-rose-800 border-rose-200',
};

const CodingEditor = lazy(() => import('./CodingEditor'));

export default function CodingInterviewSection({ resumeSessionRequest, onResumeHandled }) {
  const SUPPORTED_LANGUAGES = ['python', 'java'];
  const [viewMode, setViewMode] = useState('catalog'); // 'catalog', 'workspace', 'submissions'
  const [questions, setQuestions] = useState([]);
  const [stats, setStats] = useState(null);
  const [submissions, setSubmissions] = useState([]);
  const [loading, setLoading] = useState(false);

  // Selected question in workspace
  const [selectedQuestion, setSelectedQuestion] = useState(null);
  const [codingSession, setCodingSession] = useState(null);
  const [isSavingSession, setIsSavingSession] = useState(false);
  const [sessionSaveState, setSessionSaveState] = useState('saved');
  const [code, setCode] = useState('');
  const [language, setLanguage] = useState('python');
  const [activeSideTab, setActiveSideTab] = useState('scenario'); // 'scenario', 'task', 'examples', 'hints'
  const [activeBottomTab, setActiveBottomTab] = useState('testcases'); // 'testcases', 'run_output', 'judge'

  // Execution states
  const [isRunning, setIsRunning] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [runResult, setRunResult] = useState(null);
  const [submitResult, setSubmitResult] = useState(null);
  const [presenceMessage, setPresenceMessage] = useState('');

  // Filters
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [difficultyFilter, setDifficultyFilter] = useState('ALL');
  const [unitFilter, setUnitFilter] = useState('ALL');
  const [errorMessage, setErrorMessage] = useState('');
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    loadCatalogAndStats();
  }, []);

  useEffect(() => {
    if (viewMode !== 'workspace' || !codingSession?.id || codingSession.status === 'completed') return undefined;
    const saveTimer = setTimeout(() => {
      setIsSavingSession(true);
      setSessionSaveState('saving');
      saveCodingSessionApi(codingSession.id, { language, code })
        .then((saved) => {
          setCodingSession(saved);
          setSessionSaveState('saved');
        })
        .catch((err) => {
          console.error('Failed to save coding session:', err);
          setSessionSaveState('error');
        })
        .finally(() => setIsSavingSession(false));
    }, 600);
    return () => clearTimeout(saveTimer);
  }, [code, codingSession?.id, codingSession?.status, language, viewMode]);

  useEffect(() => {
    if (viewMode !== 'workspace' || !selectedQuestion || !codingSession?.id || codingSession.status !== 'in_progress') return undefined;
    const handlePresenceChange = createInterviewPresenceHandler(
      () => setPresenceMessage('You left the coding interview. Your answers and score are unchanged.'),
      () => setPresenceMessage('Welcome back to the coding interview. Your answers and score are unchanged.'),
    );
    const handleVisibilityChange = () => handlePresenceChange(document.hidden);
    const handleWindowBlur = () => handlePresenceChange(true);
    const handleWindowFocus = () => handlePresenceChange(false);
    document.addEventListener('visibilitychange', handleVisibilityChange);
    window.addEventListener('blur', handleWindowBlur);
    window.addEventListener('focus', handleWindowFocus);
    handleVisibilityChange(document.hidden);

    return () => {
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      window.removeEventListener('blur', handleWindowBlur);
      window.removeEventListener('focus', handleWindowFocus);
    };
  }, [viewMode, selectedQuestion, codingSession?.id, codingSession?.status]);

  async function loadCatalogAndStats() {
    setLoading(true);
    setErrorMessage('');
    try {
      const [qs, st, subs] = await Promise.all([
        getCodingQuestionsApi(),
        getCodingStatsApi(),
        getCodingSubmissionsApi(),
      ]);
      setQuestions(Array.isArray(qs) ? qs : []);
      setStats(st);
      setSubmissions(Array.isArray(subs) ? subs : []);
    } catch (err) {
      console.error('Failed to load coding data:', err);
      setErrorMessage(err.message || 'Failed to load coding challenges. Please check backend connection.');
    } finally {
      setLoading(false);
    }
  }

  async function handleOpenQuestion(questionId, sessionId = null) {
    setLoading(true);
    setPresenceMessage('');
    try {
      const [detail, session] = await Promise.all([
        getCodingQuestionApi(questionId),
        sessionId ? getCodingSessionApi(sessionId) : startCodingSessionApi(questionId),
      ]);
      if (session.question_id !== detail.id) {
        throw new Error('The saved coding session does not match this scenario.');
      }
      setSelectedQuestion(detail);
      setCodingSession(session);
      setSessionSaveState('saved');
      setLanguage(session.language || 'python');
      setCode(session.code ?? detail.starter_code?.[session.language] ?? detail.starter_code?.python ?? '');
      setRunResult(null);
      setSubmitResult(null);
      setActiveSideTab('scenario');
      setActiveBottomTab('testcases');
      setViewMode('workspace');
    } catch (err) {
      alert('Failed to load challenge details: ' + err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!resumeSessionRequest?.questionId) return undefined;
    let active = true;
    handleOpenQuestion(resumeSessionRequest.questionId, resumeSessionRequest.sessionId).finally(() => {
      if (active) onResumeHandled?.();
    });
    return () => {
      active = false;
    };
  }, [resumeSessionRequest]);

  async function persistCurrentSession() {
    if (!codingSession?.id || codingSession.status === 'completed') return true;
    setIsSavingSession(true);
    setSessionSaveState('saving');
    try {
      const saved = await saveCodingSessionApi(codingSession.id, { language, code });
      setCodingSession(saved);
      setSessionSaveState('saved');
      return true;
    } catch (err) {
      console.error('Failed to save coding session:', err);
      setSessionSaveState('error');
      alert('Your coding session could not be saved: ' + err.message);
      return false;
    } finally {
      setIsSavingSession(false);
    }
  }

  async function handleReturnToCatalog() {
    if (!(await persistCurrentSession())) return;
    setViewMode('catalog');
    setSelectedQuestion(null);
    loadCatalogAndStats();
  }

  async function handleAbandonSession() {
    if (!codingSession?.id || codingSession.status === 'completed') return;
    if (!window.confirm('Abandon this coding interview? Its saved draft will remain in Interview History.')) return;
    if (!(await persistCurrentSession())) return;
    try {
      const abandoned = await abandonCodingSessionApi(codingSession.id);
      setCodingSession(abandoned);
      setViewMode('catalog');
      setSelectedQuestion(null);
      await loadCatalogAndStats();
    } catch (err) {
      setSessionSaveState('error');
      alert('The interview was not abandoned: ' + err.message);
    }
  }

  function handleLanguageSwitch(newLang) {
    if (!SUPPORTED_LANGUAGES.includes(newLang)) return;
    setLanguage(newLang);
    if (selectedQuestion?.starter_code?.[newLang]) {
      const currentStarter = selectedQuestion.starter_code?.[language] || '';
      if (!code.trim() || code.trim() === currentStarter.trim()) {
        setCode(selectedQuestion.starter_code[newLang]);
      }
    }
  }

  function handleResetCode() {
    if (!selectedQuestion) return;
    if (window.confirm('Reset code back to initial scenario template? Your current edits will be discarded.')) {
      setCode(selectedQuestion.starter_code?.[language] || '');
      setRunResult(null);
    }
  }

  async function handleRunSampleTests() {
    if (!selectedQuestion || !code.trim()) return;
    setIsRunning(true);
    setActiveBottomTab('run_output');
    try {
      const res = await runCodeApi(selectedQuestion.id, {
        language,
        code,
        session_id: codingSession?.id,
      });
      setRunResult(res);
      if (codingSession) {
        setCodingSession((current) => ({
          ...current,
          status: res.session_status || current.status,
          run_count: res.session_run_count ?? current.run_count,
        }));
      }
    } catch (err) {
      setRunResult({ error: err.message, results: [] });
    } finally {
      setIsRunning(false);
    }
  }

  async function handleSubmitSolution() {
    if (!selectedQuestion || !code.trim()) return;
    setIsSubmitting(true);
    setActiveBottomTab('judge');
    try {
      const res = await submitCodeApi(selectedQuestion.id, {
        language,
        code,
        session_id: codingSession?.id,
      });
      setSubmitResult(res);
      setSessionSaveState('saved');
      if (codingSession?.id) {
        setCodingSession((current) => ({ ...current, status: res.session_status || current.status }));
        getCodingSessionApi(codingSession.id).then(setCodingSession).catch((err) => {
          console.error('Failed to refresh coding session:', err);
        });
      }
      // Refresh questions and stats in background
      getCodingQuestionsApi().then((qs) => setQuestions(Array.isArray(qs) ? qs : []));
      getCodingStatsApi().then((st) => setStats(st));
      getCodingSubmissionsApi().then((subs) => setSubmissions(Array.isArray(subs) ? subs : []));
    } catch (err) {
      alert('Submission failed: ' + err.message);
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleNextCodingQuestion() {
    if (!submitResult || submitResult.total_tests <= 0 || submitResult.passed_tests * 5 < submitResult.total_tests * 4) return;
    const currentIndex = questions.findIndex((question) => question.id === selectedQuestion?.id);
    const nextQuestion = currentIndex >= 0 ? questions[currentIndex + 1] : null;
    if (nextQuestion) {
      await handleOpenQuestion(nextQuestion.id);
    } else {
      await handleReturnToCatalog();
    }
  }

  const categories = ['ALL', ...Array.from(new Set(questions.map((q) => q.category).filter(Boolean)))];

  const filteredQuestions = questions.filter((q) => {
    const matchesCat = categoryFilter === 'ALL' || q.category === categoryFilter;
    const matchesUnit = unitFilter === 'ALL' || q.unit_number === Number(unitFilter);
    const matchesDiff = difficultyFilter === 'ALL' || q.difficulty.toLowerCase() === difficultyFilter.toLowerCase();
    const normalizedSearch = searchQuery.trim().toLowerCase();
    const searchableText = [
      q.search_text,
      q.title,
      q.scenario_title,
      q.scenario_description,
      q.category,
      q.source_topic,
      ...(q.keywords || []),
      ...(q.tags || []),
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase();
    const matchesSearch = !normalizedSearch || searchableText.includes(normalizedSearch);
    return matchesCat && matchesDiff && matchesUnit && matchesSearch;
  });

  const units = ['ALL', ...Array.from(new Set(questions.map((question) => question.unit_number).filter(Boolean))).sort()];

  return (
    <div className="space-y-6">
      {presenceMessage && (
        <div role="status" aria-live="polite" className="rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-sky-900">
          {presenceMessage}
          <button type="button" className="ml-3 font-semibold underline" onClick={() => setPresenceMessage('')}>Dismiss</button>
        </div>
      )}
      {/* Top Section Header */}
      <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2.5">
            <div className="w-10 h-10 rounded-xl bg-indigo-600 flex items-center justify-center text-white shadow-md">
              <Terminal className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-slate-900">Scenario-Based Coding Interviews</h2>
              <p className="text-xs text-slate-500">
                Solve realistic engineering problems with production backstories, constraints, and automated execution testing.
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center space-x-2">
          <button
            onClick={handleReturnToCatalog}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold transition-all flex items-center space-x-1.5 ${
              viewMode === 'catalog'
                ? 'bg-indigo-600 text-white shadow-sm'
                : 'bg-slate-100 hover:bg-slate-200 text-slate-700'
            }`}
          >
            <Layers className="w-4 h-4" />
            <span>Scenario Catalog</span>
          </button>
          <button
            onClick={async () => {
              if (!(await persistCurrentSession())) return;
              setViewMode('submissions');
              loadCatalogAndStats();
            }}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold transition-all flex items-center space-x-1.5 ${
              viewMode === 'submissions'
                ? 'bg-indigo-600 text-white shadow-sm'
                : 'bg-slate-100 hover:bg-slate-200 text-slate-700'
            }`}
          >
            <History className="w-4 h-4" />
            <span>My Submissions ({submissions.length})</span>
          </button>
          <button
            onClick={loadCatalogAndStats}
            title="Refresh questions"
            className="p-2 bg-slate-100 hover:bg-slate-200 text-slate-600 rounded-xl transition-all"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* VIEW 1: SCENARIO CATALOG */}
      {viewMode === 'catalog' && (
        <div className="space-y-6">
          {errorMessage && (
            <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-900 flex items-center justify-between">
              <div className="flex items-center space-x-2 text-xs">
                <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
                <span>{errorMessage}</span>
              </div>
              <button
                onClick={loadCatalogAndStats}
                className="px-3 py-1 bg-rose-600 hover:bg-rose-700 text-white rounded-lg text-xs font-semibold"
              >
                Retry
              </button>
            </div>
          )}

          {/* Quick Stats Grid */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white/80 backdrop-blur-xl p-4 rounded-2xl shadow-sm border border-white/60">
              <div className="w-8 h-8 rounded-xl bg-indigo-100 text-indigo-700 flex items-center justify-center mb-2">
                <Code className="w-4 h-4" />
              </div>
              <p className="text-2xl font-black text-slate-900">{stats?.total_questions ?? questions.length}</p>
              <p className="text-xs text-slate-500 font-semibold">Available Scenarios</p>
            </div>
            <div className="bg-white/80 backdrop-blur-xl p-4 rounded-2xl shadow-sm border border-white/60">
              <div className="w-8 h-8 rounded-xl bg-emerald-100 text-emerald-700 flex items-center justify-center mb-2">
                <CheckCircle2 className="w-4 h-4" />
              </div>
              <p className="text-2xl font-black text-slate-900">{stats?.solved_count ?? 0}</p>
              <p className="text-xs text-slate-500 font-semibold">Solved Challenges</p>
            </div>
            <div className="bg-white/80 backdrop-blur-xl p-4 rounded-2xl shadow-sm border border-white/60">
              <div className="w-8 h-8 rounded-xl bg-sky-100 text-sky-700 flex items-center justify-center mb-2">
                <Target className="w-4 h-4" />
              </div>
              <p className="text-2xl font-black text-slate-900">{stats?.average_score ?? 0}%</p>
              <p className="text-xs text-slate-500 font-semibold">Average Score</p>
            </div>
            <div className="bg-white/80 backdrop-blur-xl p-4 rounded-2xl shadow-sm border border-white/60">
              <div className="w-8 h-8 rounded-xl bg-amber-100 text-amber-700 flex items-center justify-center mb-2">
                <Award className="w-4 h-4" />
              </div>
              <p className="text-2xl font-black text-slate-900">{stats?.completion_rate ?? 0}%</p>
              <p className="text-xs text-slate-500 font-semibold">Track Completion</p>
            </div>
          </div>

          {/* Filtering Bar */}
          <div className="bg-white/80 backdrop-blur-xl p-4 rounded-2xl shadow-sm border border-white/60 space-y-3">
            <div className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3">
              <input
                type="text"
                placeholder="Search by title, topic, tags, or keywords..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="flex-1 px-4 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs focus:ring-2 focus:ring-indigo-500 focus:outline-none"
              />
              <div className="flex items-center space-x-2">
                <span className="text-xs font-semibold text-slate-500">Difficulty:</span>
                {['ALL', 'Easy', 'Medium', 'Hard'].map((diff) => (
                  <button
                    key={diff}
                    onClick={() => setDifficultyFilter(diff)}
                    className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-all ${
                      difficultyFilter === diff
                        ? 'bg-slate-800 text-white'
                        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                    }`}
                  >
                    {diff}
                  </button>
                ))}
              </div>
            </div>

            {/* DAA Topic Pills */}
            <div className="flex items-center space-x-1.5 overflow-x-auto pt-1 pb-1">
              <span className="text-xs font-semibold text-slate-400 mr-1 flex items-center space-x-1">
                <Filter className="w-3 h-3" />
                <span>Topic:</span>
              </span>
              {categories.map((cat) => (
                <button
                  key={cat}
                  onClick={() => setCategoryFilter(cat)}
                  className={`px-3 py-1 rounded-full text-xs font-medium whitespace-nowrap transition-all ${
                    categoryFilter === cat
                      ? 'bg-indigo-100 text-indigo-800 font-bold border border-indigo-200'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200 border border-transparent'
                  }`}
                >
                  {cat}
                </button>
              ))}
            </div>
            <div className="flex items-center gap-2 pt-1">
              <span className="text-xs font-semibold text-slate-400">Unit:</span>
              <select
                aria-label="Filter by DAA unit"
                value={unitFilter}
                onChange={(event) => setUnitFilter(event.target.value === 'ALL' ? 'ALL' : Number(event.target.value))}
                className="px-2.5 py-1 bg-slate-100 border border-slate-200 rounded-lg text-xs text-slate-700"
              >
                {units.map((unit) => <option key={unit} value={unit}>{unit === 'ALL' ? 'All units' : `Unit ${unit}`}</option>)}
              </select>
            </div>
          </div>

          {/* Question Grid */}
          {loading && questions.length === 0 ? (
            <div className="p-12 text-center text-slate-400 bg-white/80 rounded-2xl">
              <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-indigo-500" />
              <p className="text-xs font-semibold">Loading Scenario Coding Challenges...</p>
            </div>
          ) : filteredQuestions.length === 0 ? (
            <div className="p-12 text-center text-slate-500 bg-white/80 rounded-2xl border border-white/60">
              <AlertCircle className="w-8 h-8 mx-auto mb-2 text-slate-400" />
              <p className="text-sm font-bold text-slate-700">No matching scenarios found</p>
              <p className="text-xs text-slate-400 mt-1">Try resetting the difficulty or category filter.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {filteredQuestions.map((q) => {
                const diffCls = DIFFICULTY_BADGES[q.difficulty?.toLowerCase()] || 'bg-slate-100 text-slate-700';
                return (
                  <div
                    key={q.id}
                    className="bg-white/80 backdrop-blur-xl p-5 rounded-2xl shadow-sm border border-white/60 hover:shadow-md hover:border-indigo-200 transition-all flex flex-col justify-between"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2 mb-2">
                        <div className="flex items-center space-x-2">
                          <span className={`text-[10px] font-extrabold uppercase px-2 py-0.5 rounded-full border ${diffCls}`}>
                            {q.difficulty}
                          </span>
                          <span className="text-[11px] font-semibold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded-full">
                            {q.category}
                          </span>
                          <span className="text-[10px] font-semibold text-slate-500">Unit {q.unit_number}</span>
                        </div>
                        {q.session_in_progress ? (
                          <span className="inline-flex items-center space-x-1 text-xs font-bold text-sky-700 bg-sky-50 px-2.5 py-0.5 rounded-full border border-sky-200">
                            <Clock className="w-3.5 h-3.5" />
                            <span>In Progress</span>
                          </span>
                        ) : q.solved ? (
                          <span className="inline-flex items-center space-x-1 text-xs font-bold text-emerald-700 bg-emerald-50 px-2.5 py-0.5 rounded-full border border-emerald-200">
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>Solved</span>
                          </span>
                        ) : q.submission_count > 0 ? (
                          <span className="inline-flex items-center space-x-1 text-xs font-bold text-amber-700 bg-amber-50 px-2 py-0.5 rounded-full border border-amber-200">
                            <span>Attempted{q.best_score != null ? ` · Best ${Math.round(q.best_score)}%` : ''}</span>
                          </span>
                        ) : (
                          <span className="text-[11px] text-slate-400">Unattempted</span>
                        )}
                      </div>

                      <h3 className="text-base font-bold text-slate-900 group-hover:text-indigo-600 transition-colors">
                        {q.title}
                      </h3>
                      <p className="text-xs font-semibold text-slate-500 mt-0.5 flex items-center space-x-1">
                        <Cpu className="w-3.5 h-3.5 text-indigo-500" />
                        <span>{q.category}</span>
                      </p>
                      <p className="text-xs text-slate-600 mt-2 line-clamp-2">{q.scenario_description}</p>

                      <div className="flex flex-wrap gap-1 mt-3">
                        {(q.tags || []).map((t, idx) => (
                          <span key={idx} className="text-[10px] font-mono bg-slate-100 text-slate-600 px-2 py-0.5 rounded-md">
                            #{t}
                          </span>
                        ))}
                      </div>
                    </div>

                    <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between">
                      <span className="text-[11px] text-slate-400">
                        {q.submission_count > 0
                          ? `${q.submission_count} attempt${q.submission_count > 1 ? 's' : ''}`
                          : q.session_in_progress
                          ? 'In progress · 0 submissions'
                          : '0 attempts'}
                      </span>
                      <button
                        onClick={() => handleOpenQuestion(q.id)}
                        className="inline-flex items-center space-x-1.5 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold rounded-xl shadow-sm transition-all"
                      >
                        <span>
                          {q.session_in_progress ? 'Continue Interview' : q.solved ? 'Review / Re-solve' : 'Start Interview'}
                        </span>
                        <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* VIEW 2: INTERACTIVE CODING WORKSPACE */}
      {viewMode === 'workspace' && selectedQuestion && (
        <div className="space-y-4">
          {/* Workspace Action Navigation Bar */}
          <div className="bg-white/80 backdrop-blur-xl px-5 py-3 rounded-2xl shadow-sm border border-white/60 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center space-x-3">
              <button
                onClick={handleReturnToCatalog}
                className="inline-flex items-center space-x-1 text-xs font-semibold text-slate-600 hover:text-slate-900 bg-slate-100 hover:bg-slate-200 px-3 py-1.5 rounded-lg transition-colors"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>All Scenarios</span>
              </button>
              <div>
                <div className="flex items-center space-x-2">
                  <h3 className="font-bold text-slate-900 text-sm">{selectedQuestion.title}</h3>
                  <span
                    className={`text-[10px] font-extrabold uppercase px-2 py-0.5 rounded-full border ${
                      DIFFICULTY_BADGES[selectedQuestion.difficulty?.toLowerCase()] || 'bg-slate-100 text-slate-700'
                    }`}
                  >
                    {selectedQuestion.difficulty}
                  </span>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700">
                    Unit {selectedQuestion.unit_number} · {selectedQuestion.source_topic || selectedQuestion.category}
                  </span>
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">
                    {sessionSaveState === 'saving' ? 'Saving…' : sessionSaveState === 'error' ? 'Save failed' : 'Saved'}
                    {' · '}{codingSession?.status === 'completed'
                      ? 'Completed'
                      : codingSession?.status === 'abandoned'
                      ? 'Abandoned'
                      : `In progress · ${codingSession?.run_count || 0} runs`}
                  </span>
                </div>
                <p className="text-[11px] text-slate-500">Scenario: {selectedQuestion.scenario_title}</p>
              </div>
            </div>

            {sessionSaveState === 'error' && (
              <div role="alert" className="px-4 py-2 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs">
                Draft save failed. Your latest edits are not confirmed as persisted. Returning to the catalog will retry the save.
              </div>
            )}

            <div className="flex items-center space-x-2">
              {/* Language Selector */}
              <div className="flex items-center bg-slate-100 p-0.5 rounded-xl border border-slate-200">
                {SUPPORTED_LANGUAGES.filter((supportedLanguage) => selectedQuestion.starter_code?.[supportedLanguage] || supportedLanguage === 'python' || supportedLanguage === 'java').map((supportedLanguage) => (
                  <button
                    key={supportedLanguage}
                    onClick={() => handleLanguageSwitch(supportedLanguage)}
                    className={`px-3 py-1 text-xs font-bold rounded-lg transition-all ${
                      language === supportedLanguage ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                      {supportedLanguage === 'java' ? 'Java' : 'Python'}
                  </button>
                ))}
              </div>

              {codingSession?.status === 'in_progress' && (
                <button
                  onClick={handleAbandonSession}
                  className="px-3 py-1.5 bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 rounded-xl text-xs font-semibold"
                >
                  Abandon Interview
                </button>
              )}

              {/* Reset code button */}
              <button
                onClick={handleResetCode}
                title="Reset code boilerplate"
                className="px-2.5 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold flex items-center space-x-1"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Reset</span>
              </button>

              {/* Run Sample Tests */}
              <button
                onClick={handleRunSampleTests}
                disabled={isRunning || isSubmitting || !code.trim() || codingSession?.status === 'completed'}
                className="px-4 py-1.5 bg-slate-800 hover:bg-slate-900 text-white rounded-xl text-xs font-semibold flex items-center space-x-1.5 shadow-sm transition-all disabled:opacity-50"
              >
                <Play className="w-3.5 h-3.5 fill-white" />
                <span>{isRunning ? 'Running Tests...' : 'Run Sample Tests'}</span>
              </button>

              {/* Submit Final Solution */}
              <button
                onClick={handleSubmitSolution}
                disabled={isRunning || isSubmitting || !code.trim() || codingSession?.status === 'completed'}
                className="px-4 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-semibold flex items-center space-x-1.5 shadow-sm transition-all disabled:opacity-50"
              >
                <Send className="w-3.5 h-3.5" />
                <span>{isSubmitting ? 'Evaluating...' : 'Submit Solution'}</span>
              </button>
            </div>
          </div>
          <p className="px-1 text-[11px] text-slate-500">Browser-reported page visibility or focus changes only show a notification. No clipboard or activity data is collected, and your answers and score are unaffected. Java runs locally without strong sandbox isolation.</p>

          {/* Dual Panel Layout: Left Spec / Right Editor & Results */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
            {/* LEFT PANEL: Scenario Spec & Requirements (5 cols) */}
            <div className="lg:col-span-5 bg-white/80 backdrop-blur-xl rounded-2xl shadow-sm border border-white/60 overflow-hidden flex flex-col h-[750px]">
              {/* Tab Header */}
              <div className="flex border-b border-slate-200 bg-slate-50/70 px-3 pt-2 space-x-1 overflow-x-auto">
                {[
                  { id: 'scenario', label: 'Scenario Context', icon: Cpu },
                  { id: 'task', label: 'Engineering Task', icon: Code },
                  { id: 'examples', label: 'Examples', icon: FileCode },
                  { id: 'hints', label: 'Hints & Tips', icon: HelpCircle },
                ].map((t) => {
                  const Icon = t.icon;
                  const active = activeSideTab === t.id;
                  return (
                    <button
                      key={t.id}
                      onClick={() => setActiveSideTab(t.id)}
                      className={`flex items-center space-x-1.5 px-3 py-2 text-xs font-bold rounded-t-xl transition-all border-b-2 whitespace-nowrap ${
                        active
                          ? 'border-indigo-600 text-indigo-700 bg-white shadow-xs'
                          : 'border-transparent text-slate-500 hover:text-slate-800'
                      }`}
                    >
                      <Icon className="w-3.5 h-3.5" />
                      <span>{t.label}</span>
                    </button>
                  );
                })}
              </div>

              {/* Spec Tab Content */}
              <div className="p-5 flex-1 overflow-y-auto space-y-4 text-xs text-slate-700 leading-relaxed">
                {activeSideTab === 'scenario' && (
                  <div className="space-y-4">
                    <div className="p-3.5 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-950 space-y-1">
                      <p className="font-bold flex items-center space-x-1.5 text-xs text-indigo-800">
                        <Sparkles className="w-3.5 h-3.5" />
                        <span>Production Scenario Background</span>
                      </p>
                      <p className="text-xs text-indigo-900 leading-relaxed">
                        {selectedQuestion.scenario_description}
                      </p>
                      {selectedQuestion.assumptions && (
                        <p className="text-[10px] text-indigo-800 pt-1">
                          Exercise assumptions: {selectedQuestion.assumptions}
                        </p>
                      )}
                    </div>

                    <div>
                      <h4 className="font-bold text-slate-900 mb-1.5 uppercase tracking-wider text-[11px]">System Constraints</h4>
                      <ul className="space-y-1.5 pl-4 list-disc text-slate-600 font-mono text-[11px]">
                        {(selectedQuestion.constraints || []).map((c, i) => (
                          <li key={i}>{c}</li>
                        ))}
                      </ul>
                    </div>

                    <div>
                      <h4 className="font-bold text-slate-900 mb-1.5 uppercase tracking-wider text-[11px]">Entry Function</h4>
                      <p className="p-2.5 rounded-lg bg-slate-100 font-mono text-slate-800 font-bold">
                        {selectedQuestion.entry_point}(...)
                      </p>
                    </div>
                  </div>
                )}

                {activeSideTab === 'task' && (
                  <div className="space-y-3">
                    <h4 className="font-bold text-slate-900 text-xs">Task Specification</h4>
                    {selectedQuestion.expected_complexity && (
                      <div className="rounded-xl bg-sky-50 border border-sky-200 p-3 text-sky-950">
                        <p className="font-bold text-[11px] mb-1">Expected Complexity</p>
                        <p className="font-mono text-[11px]">{selectedQuestion.expected_complexity}</p>
                      </div>
                    )}
                    <div className="whitespace-pre-wrap font-sans text-slate-700 leading-relaxed bg-slate-50 p-4 rounded-xl border border-slate-200">
                      {selectedQuestion.task_description}
                    </div>
                  </div>
                )}

                {activeSideTab === 'examples' && (
                  <div className="space-y-3">
                    <h4 className="font-bold text-slate-900 text-xs">Example Walkthroughs</h4>
                    {(selectedQuestion.examples || []).map((ex, idx) => (
                      <div key={idx} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                        <p className="font-bold text-slate-800 text-[11px]">Example #{idx + 1}</p>
                        <div className="font-mono text-[11px] space-y-1">
                          <p className="text-slate-600">
                            <span className="font-bold text-slate-800">Input: </span>
                            {ex.input}
                          </p>
                          <p className="text-indigo-700">
                            <span className="font-bold text-slate-800">Output: </span>
                            {ex.output}
                          </p>
                        </div>
                        {ex.explanation && (
                          <p className="text-[11px] text-slate-500 italic border-t border-slate-200 pt-1.5 mt-1">
                            💡 {ex.explanation}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {activeSideTab === 'hints' && (
                  <div className="space-y-3">
                    <h4 className="font-bold text-slate-900 text-xs">Engineering Hints & Strategy</h4>
                    {(!selectedQuestion.hints || selectedQuestion.hints.length === 0) ? (
                      <p className="text-slate-400">No hints for this challenge. Think about edge cases and constraints!</p>
                    ) : (
                      selectedQuestion.hints.map((h, i) => (
                        <div key={i} className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 flex items-start space-x-2">
                          <HelpCircle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
                          <p className="text-xs leading-relaxed">{h}</p>
                        </div>
                      ))
                    )}
                  </div>
                )}
              </div>
            </div>

            {/* RIGHT PANEL: Code Editor + Test Console (7 cols) */}
            <div className="lg:col-span-7 space-y-4">
              {/* Code Editor Box */}
              <div className="bg-slate-950 rounded-2xl shadow-md border border-slate-800 overflow-hidden">
                <div className="bg-slate-900 px-4 py-2.5 border-b border-slate-800 flex items-center justify-between">
                  <div className="flex items-center space-x-2">
                    <div className="flex space-x-1.5">
                      <div className="w-3 h-3 rounded-full bg-rose-500/80" />
                      <div className="w-3 h-3 rounded-full bg-amber-500/80" />
                      <div className="w-3 h-3 rounded-full bg-emerald-500/80" />
                    </div>
                    <span className="text-xs font-mono font-bold text-slate-400 ml-2">
                      solution.{language === 'python' ? 'py' : 'java'}
                    </span>
                  </div>
                  <div className="flex items-center space-x-2 text-[11px] font-mono text-slate-400">
                    <span>Tab = 4 spaces</span>
                    <span>•</span>
                    <span>{code.split('\n').length} lines</span>
                  </div>
                </div>

                <div className="p-3">
                  <Suspense fallback={<div className="h-[420px] bg-slate-950" />}>
                    <CodingEditor code={code} language={language} onChange={setCode} />
                  </Suspense>
                </div>
              </div>

              {/* Bottom Console / Judge Panel */}
              <div className="bg-white/90 backdrop-blur-xl rounded-2xl shadow-sm border border-white/60 overflow-hidden">
                {/* Console Tabs */}
                <div className="flex border-b border-slate-200 bg-slate-50 px-4 pt-2 space-x-2">
                  <button
                    onClick={() => setActiveBottomTab('testcases')}
                    className={`flex items-center space-x-1.5 px-3 py-2 text-xs font-bold rounded-t-xl transition-all border-b-2 ${
                      activeBottomTab === 'testcases'
                        ? 'border-indigo-600 text-indigo-700 bg-white'
                        : 'border-transparent text-slate-500 hover:text-slate-800'
                    }`}
                  >
                    <FileCode className="w-3.5 h-3.5" />
                    <span>Sample Test Cases ({selectedQuestion.test_cases?.length || 0})</span>
                  </button>

                  <button
                    onClick={() => setActiveBottomTab('run_output')}
                    className={`flex items-center space-x-1.5 px-3 py-2 text-xs font-bold rounded-t-xl transition-all border-b-2 ${
                      activeBottomTab === 'run_output'
                        ? 'border-indigo-600 text-indigo-700 bg-white'
                        : 'border-transparent text-slate-500 hover:text-slate-800'
                    }`}
                  >
                    <Play className="w-3.5 h-3.5" />
                    <span>Test Run Output</span>
                    {runResult && (
                      <span
                        className={`ml-1 text-[10px] px-1.5 py-0.2 rounded-full font-bold ${
                          runResult.error
                            ? 'bg-rose-100 text-rose-700'
                            : runResult.results?.every((r) => r.passed)
                            ? 'bg-emerald-100 text-emerald-700'
                            : 'bg-amber-100 text-amber-700'
                        }`}
                      >
                        {runResult.error
                          ? 'Error'
                          : `${runResult.results?.filter((r) => r.passed).length}/${runResult.results?.length}`}
                      </span>
                    )}
                  </button>

                  <button
                    onClick={() => setActiveBottomTab('judge')}
                    className={`flex items-center space-x-1.5 px-3 py-2 text-xs font-bold rounded-t-xl transition-all border-b-2 ${
                      activeBottomTab === 'judge'
                        ? 'border-indigo-600 text-indigo-700 bg-white'
                        : 'border-transparent text-slate-500 hover:text-slate-800'
                    }`}
                  >
                    <Award className="w-3.5 h-3.5" />
                    <span>Submission Results</span>
                    {submitResult && (
                      <span className="ml-1 text-[10px] px-2 py-0.2 rounded-full font-bold bg-indigo-100 text-indigo-800">
                        {submitResult.score}%
                      </span>
                    )}
                  </button>
                </div>

                {/* Console Content */}
                <div className="p-4 min-h-[220px] max-h-[340px] overflow-y-auto text-xs">
                  {/* TAB 1: Sample Test Cases Spec */}
                  {activeBottomTab === 'testcases' && (
                    <div className="space-y-3">
                      <div className="flex items-center justify-between mb-1">
                        <p className="text-xs font-semibold text-slate-600">
                          These public test cases are executed when you click <strong>Run Sample Tests</strong>.
                        </p>
                        <button
                          onClick={handleRunSampleTests}
                          disabled={isRunning || !code.trim() || codingSession?.status === 'completed'}
                          className="px-3 py-1 bg-slate-800 hover:bg-slate-900 text-white font-semibold rounded-lg text-xs inline-flex items-center space-x-1 disabled:opacity-50"
                        >
                          <Play className="w-3 h-3 fill-white" />
                          <span>Run Now</span>
                        </button>
                      </div>

                      {(selectedQuestion.test_cases || []).map((tc, idx) => (
                        <div key={idx} className="p-3 rounded-xl bg-slate-50 border border-slate-200 font-mono text-[11px] space-y-1">
                          <p className="font-bold text-slate-800">{tc.name || `Test Case #${idx + 1}`}</p>
                          <p className="text-slate-600">
                            <span className="font-bold text-slate-700">Input: </span>
                            {JSON.stringify(tc.input)}
                          </p>
                          <p className="text-emerald-700">
                            <span className="font-bold text-slate-700">Expected: </span>
                            {JSON.stringify(tc.expected)}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* TAB 2: Run Output */}
                  {activeBottomTab === 'run_output' && (
                    <div>
                      {isRunning ? (
                        <div className="py-8 text-center text-slate-500">
                          <RefreshCw className="w-5 h-5 animate-spin mx-auto mb-2 text-indigo-600" />
                          <p className="font-semibold">{language === 'java' ? 'Compiling and running Java locally...' : 'Executing Python in a sandboxed container...'}</p>
                        </div>
                      ) : !runResult ? (
                        <div className="py-8 text-center text-slate-400">
                          <Play className="w-6 h-6 mx-auto mb-2 text-slate-300" />
                          <p>Click "Run Sample Tests" to execute your solution against sample scenarios.</p>
                        </div>
                      ) : runResult.error ? (
                        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-900 space-y-2">
                          <p className="font-bold flex items-center space-x-1 text-rose-800">
                            <XCircle className="w-4 h-4 text-rose-600" />
                            <span>Execution Error / Traceback</span>
                          </p>
                          <pre className="font-mono text-xs whitespace-pre-wrap bg-white/70 p-3 rounded-lg border border-rose-200">
                            {runResult.error}
                          </pre>
                        </div>
                      ) : (
                        <div className="space-y-3">
                          <div className="flex items-center justify-between pb-2 border-b border-slate-100">
                            <span className="font-bold text-slate-800">
                              Results:{' '}
                              <span
                                className={
                                  runResult.results.every((r) => r.passed) ? 'text-emerald-600' : 'text-amber-600'
                                }
                              >
                                {runResult.results.filter((r) => r.passed).length} / {runResult.results.length} Passed
                              </span>
                            </span>
                            <span className="text-[11px] text-slate-400">
                              Avg time:{' '}
                              {Math.round(
                                (runResult.results.reduce((a, b) => a + (b.duration_ms || 0), 0) /
                                  runResult.results.length) *
                                  10
                              ) / 10}
                              ms
                            </span>
                          </div>

                          {runResult.results.map((r, i) => (
                            <div
                              key={i}
                              className={`p-3 rounded-xl border ${
                                r.passed ? 'bg-emerald-50/60 border-emerald-200' : 'bg-rose-50/60 border-rose-200'
                              } space-y-1.5`}
                            >
                              <div className="flex items-center justify-between">
                                <span className="font-bold text-slate-800 flex items-center space-x-1.5 font-mono text-xs">
                                  {r.passed ? (
                                    <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                                  ) : (
                                    <XCircle className="w-4 h-4 text-rose-600" />
                                  )}
                                  <span>{r.name}</span>
                                </span>
                                <span className="text-[10px] font-mono text-slate-500">{r.duration_ms}ms</span>
                              </div>

                              <div className="font-mono text-[11px] pl-5 space-y-0.5">
                                <p className="text-slate-600">
                                  <span className="font-bold text-slate-700">Expected: </span>
                                  {JSON.stringify(r.expected)}
                                </p>
                                <p className={r.passed ? 'text-emerald-800 font-bold' : 'text-rose-800 font-bold'}>
                                  <span className="font-bold text-slate-700">Actual: </span>
                                  {JSON.stringify(r.actual)}
                                </p>
                                {r.error && (
                                  <pre className="text-rose-700 whitespace-pre-wrap bg-white p-2 rounded border border-rose-200 mt-1">
                                    {r.error}
                                  </pre>
                                )}
                                {r.stdout && (
                                  <pre className="text-slate-500 whitespace-pre-wrap bg-slate-100 p-1.5 rounded mt-1 text-[10px]">
                                    Console stdout: {r.stdout}
                                  </pre>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {/* TAB 3: Submission Results */}
                  {activeBottomTab === 'judge' && (
                    <div>
                      {isSubmitting ? (
                        <div className="py-8 text-center text-slate-500">
                          <RefreshCw className="w-5 h-5 animate-spin mx-auto mb-2 text-indigo-600" />
                          <p className="font-semibold">Evaluating against sample and hidden edge-case suites...</p>
                        </div>
                      ) : !submitResult ? (
                        <div className="py-8 text-center text-slate-400">
                          <Award className="w-6 h-6 mx-auto mb-2 text-slate-300" />
                          <p>Submit to run the complete sample and hidden test suite.</p>
                        </div>
                      ) : (
                        <div className="space-y-4">
                          {/* Score Hero Banner */}
                          <div className="p-4 rounded-xl bg-gradient-to-r from-indigo-50 to-sky-50 border border-indigo-200 flex flex-col sm:flex-row items-center justify-between gap-3">
                            <div className="flex items-center space-x-3">
                              <div
                                className={`w-12 h-12 rounded-xl flex items-center justify-center font-black text-lg ${
                                  submitResult.score === 100
                                    ? 'bg-emerald-600 text-white shadow-md'
                                    : submitResult.score >= 60
                                    ? 'bg-amber-500 text-white'
                                    : 'bg-rose-500 text-white'
                                }`}
                              >
                                {Math.round(submitResult.score)}%
                              </div>
                              <div>
                                <h4 className="font-bold text-slate-900 text-sm">
                                  {submitResult.score === 100
                                    ? 'Accepted - All Test Cases Passed!'
                                    : submitResult.score >= 60
                                    ? 'Partially Solved'
                                    : 'Submission Failed'}
                                </h4>
                                <p className="text-xs text-slate-500">
                                  {submitResult.passed_tests} of {submitResult.total_tests} test cases resolved · Avg time {submitResult.execution_time_ms}ms
                                </p>
                              </div>
                            </div>

                            <span
                              className={`px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider ${
                                submitResult.status === 'passed'
                                  ? 'bg-emerald-100 text-emerald-800'
                                  : submitResult.status === 'partially_passed'
                                  ? 'bg-amber-100 text-amber-800'
                                  : 'bg-rose-100 text-rose-800'
                              }`}
                            >
                              {submitResult.status.replace('_', ' ')}
                            </span>
                          </div>

                          {/* Rubric Breakdown */}
                          {submitResult.rubric && (
                            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                              <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-center">
                                <p className="text-[10px] font-bold text-slate-400 uppercase">Functional Tests</p>
                                <p className="text-sm font-black text-slate-800">{submitResult.rubric.correctness}</p>
                              </div>
                              <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-center">
                                <p className="text-[10px] font-bold text-slate-400 uppercase">Hidden Edge Tests</p>
                                <p className="text-sm font-black text-slate-800">{submitResult.rubric.edge_cases}</p>
                              </div>
                              <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-center">
                                <p className="text-[10px] font-bold text-slate-400 uppercase">Observed Runtime</p>
                                <p className="text-sm font-black text-slate-800">{submitResult.rubric.performance}</p>
                              </div>
                              <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-center">
                                <p className="text-[10px] font-bold text-slate-400 uppercase">Complexity</p>
                                <p className="text-sm font-black text-slate-800">{submitResult.rubric.complexity}</p>
                              </div>
                            </div>
                          )}

                          {/* Test-based evaluation feedback */}
                          <div className="p-4 rounded-xl bg-white border border-slate-200 space-y-1.5">
                            <p className="font-bold text-slate-900 text-xs flex items-center space-x-1.5">
                              <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
                              <span>Test-Based Feedback</span>
                            </p>
                            <p className="text-xs text-slate-700 leading-relaxed">{submitResult.feedback}</p>
                          </div>

                          {/* Test Cases Results List */}
                          <div className="space-y-1.5">
                            <p className="font-bold text-slate-800 text-[11px] uppercase tracking-wider">Test Suite Breakdown</p>
                            {(submitResult.test_results || []).map((tr, idx) => (
                              <div
                                key={idx}
                                className={`px-3 py-2 rounded-lg border text-[11px] flex items-center justify-between ${
                                  tr.passed ? 'bg-emerald-50/50 border-emerald-200' : 'bg-rose-50/50 border-rose-200'
                                }`}
                              >
                                <div className="flex items-center space-x-2">
                                  {tr.passed ? (
                                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
                                  ) : (
                                    <XCircle className="w-3.5 h-3.5 text-rose-600 flex-shrink-0" />
                                  )}
                                  <span className="font-mono font-semibold text-slate-800">{tr.name}</span>
                                  {tr.is_hidden && (
                                    <span className="text-[10px] font-bold px-1.5 py-0.2 bg-slate-200 text-slate-700 rounded">
                                      Hidden
                                    </span>
                                  )}
                                </div>
                                <span className="font-mono text-slate-400 text-[10px]">{tr.duration_ms}ms</span>
                              </div>
                            ))}
                          </div>
                          {submitResult.total_tests > 0 && submitResult.passed_tests * 5 >= submitResult.total_tests * 4 && (
                            <div className="flex items-center justify-between gap-3 border-t border-slate-200 pt-3">
                              <p className="text-xs font-semibold text-emerald-800">Progression threshold met: {submitResult.passed_tests}/{submitResult.total_tests} tests passed.</p>
                              <button onClick={handleNextCodingQuestion} disabled={loading} className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50">
                                {questions.findIndex((question) => question.id === selectedQuestion.id) < questions.length - 1 ? 'Next Question' : 'Finish Track'}
                                <ChevronRight className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* VIEW 3: SUBMISSIONS HISTORY */}
      {viewMode === 'submissions' && (
        <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-slate-900 text-base">Your Coding Submissions History</h3>
            <span className="text-xs text-slate-400">{submissions.length} total attempts</span>
          </div>

          {submissions.length === 0 ? (
            <div className="py-12 text-center text-slate-400">
              <History className="w-8 h-8 mx-auto mb-2 text-slate-300" />
              <p className="text-sm font-semibold">No submissions recorded yet</p>
              <p className="text-xs text-slate-400 mt-1">Pick a scenario from the catalog and test your code!</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-400 uppercase tracking-wider">
                    <th className="py-2.5 px-3">Scenario Challenge</th>
                    <th className="py-2.5 px-3">Difficulty</th>
                    <th className="py-2.5 px-3">Language</th>
                    <th className="py-2.5 px-3">Tests Passed</th>
                    <th className="py-2.5 px-3">Score</th>
                    <th className="py-2.5 px-3">Status</th>
                    <th className="py-2.5 px-3">Submitted At</th>
                    <th className="py-2.5 px-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {submissions.map((s) => (
                    <tr key={s.id} className="hover:bg-slate-50/70 transition-colors">
                      <td className="py-3 px-3">
                        <p className="font-bold text-slate-900">{s.question_title}</p>
                        <p className="text-[11px] text-slate-400">{s.scenario_title}</p>
                      </td>
                      <td className="py-3 px-3">
                        <span
                          className={`text-[10px] font-extrabold uppercase px-2 py-0.5 rounded-full border ${
                            DIFFICULTY_BADGES[s.difficulty?.toLowerCase()] || 'bg-slate-100 text-slate-700'
                          }`}
                        >
                          {s.difficulty}
                        </span>
                      </td>
                      <td className="py-3 px-3 font-mono uppercase text-slate-600">{s.language}</td>
                      <td className="py-3 px-3">
                        {s.passed_tests} / {s.total_tests}
                      </td>
                      <td className="py-3 px-3">
                        <span
                          className={`text-xs font-black px-2.5 py-0.5 rounded-lg ${
                            s.score === 100
                              ? 'bg-emerald-100 text-emerald-800'
                              : s.score >= 50
                              ? 'bg-amber-100 text-amber-800'
                              : 'bg-rose-100 text-rose-800'
                          }`}
                        >
                          {Math.round(s.score)}%
                        </span>
                      </td>
                      <td className="py-3 px-3">
                        <span className="font-semibold capitalize text-slate-700">{s.status.replace('_', ' ')}</span>
                      </td>
                      <td className="py-3 px-3 text-slate-400">
                        {s.created_at ? new Date(s.created_at).toLocaleString() : '—'}
                      </td>
                      <td className="py-3 px-3 text-right">
                        <button
                          onClick={() => handleOpenQuestion(s.question_id)}
                          className="px-3 py-1 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-semibold rounded-lg text-xs transition-colors"
                        >
                          Open Challenge
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
