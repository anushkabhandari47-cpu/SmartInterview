import React, { useReducer, useState, useEffect, useRef } from 'react';
import {
  Brain, CheckCircle2, AlertCircle, Clock, BookOpen, Sparkles, UploadCloud, Download,
  RefreshCw, LogOut, TrendingUp, FileText, AlertTriangle, Lightbulb,
  GraduationCap, FolderGit2, ArrowLeft, Play, History, Gauge, User, Award, Target,
  Shield, Database, Users, Trash2, Search, Layers, FilePlus, ChevronRight, Activity, Check, BarChart3,
  Terminal, Code, Mic,
} from 'lucide-react';
import {
  loginApi, registerApi, requestRegisterCodeApi, verifyRegistrationCodeApi, resendRegistrationCodeApi,
  forgotPasswordApi, verifyResetCodeApi, resetPasswordApi, getMeApi,
  uploadResumeApi, getProfileApi, getInterviewsApi, getInterviewStatsApi,
  startInterviewApi, updateInterviewModeApi, getNextQuestionApi, submitAnswerApi, getEvaluationApi,
  getSessionApi, getLearnerMasteryApi, getRecommendationsApi, getInterviewReportApi, decideInterviewStreakApi,
  getAdminOverviewApi, getAdminUsersApi, createAdminUserInterviewApi, getAdminWeakTopicsApi, getAdminRagStatusApi, getIndexedInterviewSubjectsApi,
  createAdminSubjectApi, uploadAdminSyllabusApi, deleteAdminDocumentApi, rebuildAdminRagIndexApi, fetchAdminLoginsApi,
} from './api';
import CodingInterviewSection from './CodingInterviewSection';
import VoiceInterviewControls from './VoiceInterviewControls';
import CandidateCameraPreview from './CandidateCameraPreview';
import SourceReferences from './SourceReferenceList';
import ConversationalInterviewView from './ConversationalInterviewView';
import LandingPage from './components/LandingPage';
import './components/AuthSplitPanel.css';
import { useAppPageAnimations } from './components/AppPageAnimations';
import './components/OtpVerificationCard.css';
import OtpInputGroup from './components/OtpInputGroup';

import './components/AppTheme.css';
import { INITIAL_INTERVIEW_ROOM_STATE, interviewRoomReducer } from './interviewRoomState';
import { createInterviewPresenceHandler } from './interviewPresence';


const DIFFICULTY_COLORS = {
  beginner: 'bg-emerald-100 text-emerald-800',
  easy: 'bg-sky-100 text-sky-800',
  medium: 'bg-amber-100 text-amber-800',
  hard: 'bg-rose-100 text-rose-800',
};
function difficultyClass(d) {
  return DIFFICULTY_COLORS[(d || '').toLowerCase()] || 'bg-slate-100 text-slate-700';
}

function InterviewSourcePicker({ subject, selectedSourceIds, onChange }) {
  if (!subject || subject.code === 'ALL' || !subject.sources?.length) return null;
  const selected = new Set(selectedSourceIds);
  return (
    <fieldset className="min-w-56 rounded-lg border border-slate-200 bg-white px-3 py-2">
      <legend className="px-1 text-xs font-semibold text-slate-600">Interview sources</legend>
      <div className="flex max-h-28 flex-col gap-1 overflow-y-auto">
        {subject.sources.map((source) => (
          <label key={source.id} className="flex items-center gap-2 text-xs text-slate-700">
            <input type="checkbox" checked={selected.has(source.id)}
              onChange={(event) => onChange(event.target.checked
                ? [...selected, source.id].sort((left, right) => left - right)
                : [...selected].filter((sourceId) => sourceId !== source.id))} />
            <span>{source.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [activeTab, setActiveTab] = useState('landing');
  const [loading, setLoading] = useState(false);

  const [authMode, setAuthMode] = useState('login');
  const [authForm, setAuthForm] = useState({ name: '', email: '', password: '', confirmPassword: '', code: '' });
  const [authError, setAuthError] = useState('');
  const [authSuccess, setAuthSuccess] = useState('');
  const [resetEmail, setResetEmail] = useState('');
  const [otpAnimState, setOtpAnimState] = useState('idle'); // 'idle' | 'error' | 'success'
  const [otpSuccessReplayKey, setOtpSuccessReplayKey] = useState(0);
  const [resendCooldown, setResendCooldown] = useState(0);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const t = setTimeout(() => setResendCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearTimeout(t);
  }, [resendCooldown]);

  // Candidate state
  const [profile, setProfile] = useState(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileLoadError, setProfileLoadError] = useState('');
  const [resumeUploading, setResumeUploading] = useState(false);
  const [resumeMessage, setResumeMessage] = useState('');

  const [stats, setStats] = useState(null);
  const [history, setHistory] = useState([]);
  const [resumeCodingRequest, setResumeCodingRequest] = useState(null);
  const [interviewSubjects, setInterviewSubjects] = useState([]);
  const [selectedInterviewSubject, setSelectedInterviewSubject] = useState(['ALL']);
  const [selectedInterviewUnit, setSelectedInterviewUnit] = useState('');
  const [selectedInterviewSources, setSelectedInterviewSources] = useState([]);
  const [resumePractice, setResumePractice] = useState(false);

  const [interviewRoom, dispatchInterviewRoom] = useReducer(interviewRoomReducer, INITIAL_INTERVIEW_ROOM_STATE);
  const { session, currentQuestion, answerText, timerSeconds, answerMode, evaluation, paused: interviewPaused } = interviewRoom;
  const setSession = (value) => dispatchInterviewRoom({ type: 'SET_SESSION', value });
  const setCurrentQuestion = (value) => dispatchInterviewRoom({ type: 'SET_QUESTION', value });
  const setAnswerText = (value) => dispatchInterviewRoom({ type: 'SET_ANSWER', value });
  const setTimerSeconds = (value) => dispatchInterviewRoom({ type: 'SET_TIMER', value });
  const setAnswerMode = (value) => dispatchInterviewRoom({ type: 'SET_ANSWER_MODE', value });
  const setEvaluation = (value) => dispatchInterviewRoom({ type: 'SET_EVALUATION', value });
  const setInterviewPaused = (value) => dispatchInterviewRoom({ type: 'SET_PAUSED', value });
  const [submittingAnswer, setSubmittingAnswer] = useState(false);
  const [interviewError, setInterviewError] = useState('');
  const [timerActive, setTimerActive] = useState(false);
  const [interviewPresenceMessage, setInterviewPresenceMessage] = useState('');
  const [recommendations, setRecommendations] = useState(null);
  const [reportDownloading, setReportDownloading] = useState(false);
  const [learnerProfile, setLearnerProfile] = useState(null);
  const answerBoxRef = useRef(null);
  const appMainRef = useRef(null);
  useAppPageAnimations(appMainRef, activeTab);

  // Admin state
  const [adminOverview, setAdminOverview] = useState(null);
  const [adminUsers, setAdminUsers] = useState([]);
  const [adminLogins, setAdminLogins] = useState([]);
  const [adminWeakTopics, setAdminWeakTopics] = useState([]);
  const [adminRagStatus, setAdminRagStatus] = useState([]);
  const [selectedSubject, setSelectedSubject] = useState('CN');
  const [newSubject, setNewSubject] = useState({ name: '', code: '', description: '' });
  const [creatingSubject, setCreatingSubject] = useState(false);
  const [showSubjectForm, setShowSubjectForm] = useState(false);
  const [adminSearchQuery, setAdminSearchQuery] = useState('');
  const [uploadingSyllabus, setUploadingSyllabus] = useState(false);
  const [uploadUnitNumber, setUploadUnitNumber] = useState('');
  const [syllabusUploadResult, setSyllabusUploadResult] = useState(null);
  const [rebuildingRag, setRebuildingRag] = useState(false);
  const [adminNotice, setAdminNotice] = useState('');
  const [adminInterviewUser, setAdminInterviewUser] = useState('');
  const [adminInterviewSubjects, setAdminInterviewSubjects] = useState(['ALL']);
  const [adminInterviewResume, setAdminInterviewResume] = useState(false);
  const [adminInterviewMode, setAdminInterviewMode] = useState('text');
  const [adminInterviewCount, setAdminInterviewCount] = useState(10);
  const [adminInterviewDifficulty, setAdminInterviewDifficulty] = useState('beginner');
  const [adminInterviewQuestionType, setAdminInterviewQuestionType] = useState('conceptual');
  const [adminInterviewNotice, setAdminInterviewNotice] = useState('');
  const [adminInterviewSaving, setAdminInterviewSaving] = useState(false);

  const isAdmin = user?.role === 'admin';
  const hasResume = profile?.resume_status === 'uploaded' || Boolean(profile?.resume_filename || profile?.resume_uploaded_at);

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (token) {
      getMeApi()
        .then((u) => {
          setUser(u);
          if (u.role === 'admin') {
            setActiveTab('admin-overview');
            loadAdminAll();
          } else {
            loadAll().then((loadedProfile) => {
              if (loadedProfile) setActiveTab(loadedProfile.resume_status === 'uploaded' || loadedProfile.resume_filename ? 'dashboard' : 'resume');
              else setActiveTab('dashboard');
            });
          }
        })
        .catch(() => {
          localStorage.removeItem('token');
          setUser(null);
        });
    }
  }, []);

  useEffect(() => {
    let interval = null;
    if (timerActive) interval = setInterval(() => dispatchInterviewRoom({ type: 'TICK' }), 1000);
    return () => clearInterval(interval);
  }, [timerActive]);

  useEffect(() => {
    if (isAdmin || activeTab !== 'interview' || session?.status !== 'in_progress') return undefined;
    const handlePresenceChange = createInterviewPresenceHandler(
      () => setInterviewPresenceMessage('You left the interview page. Your answers and score are unchanged.'),
      () => setInterviewPresenceMessage('Welcome back to the interview. Your answers and score are unchanged.'),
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
  }, [activeTab, isAdmin, session?.status]);

  async function loadAll() {
    const [loadedProfile] = await Promise.all([loadProfile(), loadStats(), loadHistory(), loadMastery(), loadInterviewSubjects()]);
    return loadedProfile;
  }
  async function loadInterviewSubjects() {
    try {
      const subjects = await getIndexedInterviewSubjectsApi();
      setInterviewSubjects(Array.isArray(subjects) ? subjects : []);
    } catch (e) { console.error(e); }
  }

  useEffect(() => {
    if (!isAdmin && activeTab === 'interview' && session?.status !== 'in_progress') {
      loadInterviewSubjects();
    }
  }, [activeTab, isAdmin, session?.status]);
  async function loadProfile() {
    setProfileLoading(true);
    setProfileLoadError('');
    try {
      const loadedProfile = await getProfileApi();
      setProfile(loadedProfile);
      return loadedProfile;
    } catch (e) {
      console.error('Failed to load candidate profile:', e);
      setProfileLoadError(e.message || 'Could not load your saved resume status.');
      return null;
    } finally {
      setProfileLoading(false);
    }
  }
  async function loadStats() {
    try { setStats(await getInterviewStatsApi()); } catch (e) { console.error(e); }
  }
  async function loadHistory() {
    try { const h = await getInterviewsApi(); setHistory(Array.isArray(h) ? h : []); } catch (e) { console.error(e); }
  }
  async function loadMastery() {
    try { const m = await getLearnerMasteryApi(); if (m) setLearnerProfile(m); } catch (e) { console.error(e); }
  }

  // Admin Data Loaders
  async function loadAdminAll() {
    await Promise.all([
      loadAdminOverview(),
      loadAdminUsers(),
      loadAdminLogins(),
      loadAdminWeakTopics(),
      loadAdminRagStatus(),
      loadInterviewSubjects(),
    ]);
  }
  async function loadAdminOverview() {
    try { setAdminOverview(await getAdminOverviewApi()); } catch (e) { console.error(e); }
  }
  async function loadAdminUsers() {
    try { setAdminUsers(await getAdminUsersApi()); } catch (e) { console.error(e); }
  }
  async function loadAdminLogins() {
    try { setAdminLogins(await fetchAdminLoginsApi()); } catch (e) { console.error(e); }
  }
  async function loadAdminWeakTopics() {
    try { setAdminWeakTopics(await getAdminWeakTopicsApi()); } catch (e) { console.error(e); }
  }
  async function loadAdminRagStatus() {
    try {
      const subjects = await getAdminRagStatusApi();
      setAdminRagStatus(subjects);
      setSelectedSubject((current) => subjects.some((subject) => subject.subject_code === current)
        ? current
        : subjects[0]?.subject_code || '');
    } catch (e) { console.error(e); }
  }

  function switchAuthMode(mode) {
    setAuthMode(mode);
    setAuthError('');
    setAuthSuccess('');
    setAuthForm((prev) => ({ ...prev, password: '', confirmPassword: '', code: '' }));
  }

  async function handleAuth(e) {
    if (e) e.preventDefault();
    if (loading) return;
    setAuthError('');
    setAuthSuccess('');
    setLoading(true);
    try {
      if (authMode === 'login') {
        const data = await loginApi(authForm.email, authForm.password);
        localStorage.setItem('token', data.access_token);
        setUser(data.user);
        setAuthForm({ name: '', email: '', password: '', confirmPassword: '', code: '' });
        setAuthMode('login');
        if (data.user.role === 'admin') {
          setActiveTab('admin-overview');
          await loadAdminAll();
        } else {
          const loadedProfile = await loadAll();
          setActiveTab(loadedProfile
            ? (loadedProfile.resume_status === 'uploaded' || loadedProfile.resume_filename ? 'dashboard' : 'resume')
            : 'dashboard');
          if (data.user?.is_first_login || data.welcome_email_sent) {
            setResumeMessage(`🎉 Welcome to SmartInterview, ${data.user.name}! We've dispatched a welcome guide to your email. Upload your resume or start an interview!`);
          }
        }
      } else if (authMode === 'register') {
        if (!authForm.name.trim()) throw new Error('Please enter your full name.');
        if (!authForm.email.trim()) throw new Error('Please enter a valid email address.');
        if (!authForm.password || authForm.password.length < 6) throw new Error('Password must be at least 6 characters long.');
        if (authForm.confirmPassword && authForm.password !== authForm.confirmPassword) {
          throw new Error('Passwords do not match.');
        }
        const res = await requestRegisterCodeApi(authForm.name.trim(), authForm.email.trim(), authForm.password);
        setResetEmail(authForm.email.trim());
        setAuthMode('verify-register');
        setOtpAnimState('idle');
        setResendCooldown(30);
        setAuthForm((prev) => ({ ...prev, password: '', confirmPassword: '', code: '' }));
        setAuthSuccess(res.message || `We sent a 6-digit verification code to ${authForm.email.trim()}.`);
      } else if (authMode === 'verify-register') {
        if (!authForm.code || authForm.code.trim().length !== 6) {
          throw new Error('Please enter the complete 6-digit verification code.');
        }
        const data = await verifyRegistrationCodeApi(resetEmail || authForm.email.trim(), authForm.code.trim());
        localStorage.setItem('token', data.access_token);
        setOtpAnimState('success-radial');
        setTimeout(() => {
          setOtpAnimState('success');
          setTimeout(async () => {
            setUser(data.user);
            setAuthForm({ name: '', email: '', password: '', confirmPassword: '', code: '' });
            setAuthMode('login');
            setOtpAnimState('idle');
            const loadedProfile = await loadAll();
            setActiveTab(loadedProfile?.resume_status === 'uploaded' || loadedProfile?.resume_filename ? 'dashboard' : 'resume');
            setResumeMessage(`🎉 Hi ${data.user.name}, welcome to SmartInterview! Your account is verified and ready. A welcome message has been sent to your email from the SmartInterview team.`);
          }, 1800);
        }, 1250);
      } else if (authMode === 'forgot') {
        if (!authForm.email.trim()) throw new Error('Please enter your registered email address.');
        const res = await forgotPasswordApi(authForm.email.trim());
        setResetEmail(authForm.email.trim());
        setAuthMode('verify-reset');
        setOtpAnimState('idle');
        setResendCooldown(30);
        setAuthForm((prev) => ({ ...prev, code: '' }));
        setAuthSuccess(res.message || `A verification code was sent to ${authForm.email.trim()}.`);
      } else if (authMode === 'verify-reset') {
        if (!authForm.code || authForm.code.trim().length !== 6) {
          throw new Error('Please enter the complete 6-digit verification code.');
        }
        const res = await verifyResetCodeApi(resetEmail, authForm.code.trim());
        setOtpAnimState('success-radial');
        setTimeout(() => {
          setOtpAnimState('success');
          setTimeout(() => {
            setAuthMode('reset');
            setOtpAnimState('idle');
            setAuthForm((prev) => ({ ...prev, password: '', confirmPassword: '', code: '' }));
            setAuthSuccess(res.message || 'Verification code accepted. Please set your new password.');
          }, 1800);
        }, 1250);
      } else if (authMode === 'reset') {
        if (!authForm.password || authForm.password.length < 6) {
          throw new Error('Password must be at least 6 characters long.');
        }
        if (authForm.password !== authForm.confirmPassword) {
          throw new Error('Passwords do not match.');
        }
        const res = await resetPasswordApi(resetEmail, authForm.password);
        setAuthSuccess(res.message || 'Your password has been reset successfully! Please sign in.');
        setAuthMode('login');
        setAuthForm({ name: '', email: '', password: '', confirmPassword: '', code: '' });
      }
    } catch (err) {
      setAuthError(err.message || 'An error occurred during authentication.');
      if (authMode === 'verify-register' || authMode === 'verify-reset') {
        setOtpAnimState('error');
        setTimeout(() => setOtpAnimState('idle'), 2000);
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleResendRegisterCode() {
    setAuthError('');
    setAuthSuccess('');
    setLoading(true);
    try {
      const email = resetEmail || authForm.email.trim();
      const res = await resendRegistrationCodeApi(email);
      setOtpAnimState('idle');
      setResendCooldown(30);
      setAuthSuccess(res.message || `A new verification code was sent to ${email}.`);
    } catch (err) {
      setAuthError(err.message || 'Failed to resend code.');
    } finally {
      setLoading(false);
    }
  }

  async function handleResendResetCode() {
    setAuthError('');
    setAuthSuccess('');
    setLoading(true);
    try {
      const email = resetEmail || authForm.email.trim();
      const res = await forgotPasswordApi(email);
      setAuthSuccess(res.message || `A new reset code was sent to ${email}.`);
    } catch (err) {
      setAuthError(err.message || 'Failed to resend reset code.');
    } finally {
      setLoading(false);
    }
  }

  function handleLogout() {
    localStorage.removeItem('token');
    setUser(null); setProfile(null); dispatchInterviewRoom({ type: 'CLEAR' });
    setResumePractice(false);
    setProfileLoading(false); setProfileLoadError('');
    setEvaluation(null); setRecommendations(null); setHistory([]); setStats(null);
    setAdminOverview(null); setAdminUsers([]); setAdminWeakTopics([]); setAdminRagStatus([]);
    setActiveTab('dashboard'); setAuthMode('login'); setAuthError(''); setAuthSuccess('');
    setAuthForm({ name: '', email: '', password: '', confirmPassword: '', code: '' });
  }

  async function handleResumeUpload(e) {
    const input = e.currentTarget;
    const file = e.target.files?.[0];
    if (!file) return;
    setResumeUploading(true);
    setResumeMessage('');
    try {
      const res = await uploadResumeApi(file);
      setProfile(res.profile);
      setProfileLoadError('');
      setResumeMessage('Resume parsed successfully. Your profile is ready.');
      await loadAll();
      setActiveTab('dashboard');
    } catch (err) {
      setResumeMessage('Upload failed: ' + err.message);
    } finally {
      input.value = '';
      setResumeUploading(false);
    }
  }

  async function handleStartInterview() {
    setLoading(true);
    setInterviewError('');
    try {
      const res = await startInterviewApi({
        mode: 'text',
        resume_practice: resumePractice,
        subject: selectedInterviewSubject.length === 1 ? selectedInterviewSubject[0] : 'ALL',
        subjects: selectedInterviewSubject.length > 1 ? selectedInterviewSubject : null,
        unit_number: selectedInterviewSubject.length === 1 && selectedInterviewSubject[0] !== 'ALL' && selectedInterviewUnit ? Number(selectedInterviewUnit) : null,
        source_ids: selectedInterviewSubject.length === 1 && selectedInterviewSubject[0] !== 'ALL' && selectedInterviewSources.length
          ? selectedInterviewSources
          : null,
        difficulty: 'beginner',
        question_type: 'conceptual',
        include_intro: true,
      });
      setSession(res.session);
      setCurrentQuestion(res.question);
      setAnswerText(''); setAnswerMode('text'); setEvaluation(null); setRecommendations(null); setTimerSeconds(0); setTimerActive(true);
      setInterviewPaused(false);
      setActiveTab('interview');
    } catch (err) {
      alert('Error starting interview: ' + err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleConfigureUserInterview(event) {
    event.preventDefault();
    if (!adminInterviewUser || !adminInterviewSubjects.length) return;
    setAdminInterviewSaving(true);
    setAdminInterviewNotice('');
    try {
      const configured = await createAdminUserInterviewApi(Number(adminInterviewUser), {
        mode: adminInterviewMode,
        subject: adminInterviewSubjects.length === 1 ? adminInterviewSubjects[0] : 'ALL',
        subjects: adminInterviewSubjects.length > 1 ? adminInterviewSubjects : null,
        resume_practice: adminInterviewResume,
        question_type: adminInterviewResume ? 'resume_based' : adminInterviewQuestionType,
        difficulty: adminInterviewDifficulty,
        total_questions: Number(adminInterviewCount),
        include_intro: false,
      });
      setAdminInterviewNotice(`Interview “${configured.title}” was created for ${adminUsers.find((item) => String(item.id) === adminInterviewUser)?.name || 'the candidate'}.`);
      loadAdminUsers();
    } catch (error) {
      setAdminInterviewNotice(error.message || 'Could not configure this interview.');
    } finally {
      setAdminInterviewSaving(false);
    }
  }

  async function handleSubmitAnswer(answerOverride = null, speechMetadata = null, autoAdvance = false) {
    const submittedAnswer = (typeof answerOverride === 'string' ? answerOverride : answerText).trim();
    if (!submittedAnswer || !currentQuestion) return null;
    setSubmittingAnswer(true);
    setTimerActive(false);
    setInterviewError('');
    try {
      const isIntro = currentQuestion.is_intro || currentQuestion.question_order === 0;

      // 1. Save candidate answer immediately
      try {
        await submitAnswerApi(session.id, currentQuestion.interaction_id, submittedAnswer, timerSeconds, speechMetadata);
      } catch (submitErr) {
        // If already submitted in a previous attempt, proceed gracefully
        if (!submitErr.message?.includes('already has a submitted answer')) {
          throw submitErr;
        }
      }

      // 2. Introduction flow: fetch Question 1 immediately
      if (isIntro) {
        const [nextQ, updatedSession] = await Promise.all([
          getNextQuestionApi(session.id),
          getSessionApi(session.id).catch(() => null),
        ]);
        setCurrentQuestion(nextQ);
        setAnswerText('');
        setEvaluation(null);
        setTimerSeconds(0);
        setTimerActive(true);
        if (updatedSession) setSession(updatedSession);
        if (answerBoxRef.current) answerBoxRef.current.focus();
        return { completed: false };
      }

      // 3. Technical question evaluation
      const evalData = await getEvaluationApi(session.id, currentQuestion.interaction_id);
      setEvaluation(evalData);
      const updatedSession = await getSessionApi(session.id);
      setSession(updatedSession);
      loadProfile();
      loadMastery();
      if (updatedSession.status === 'completed' || updatedSession.status === 'terminated') {
        await finalizeSession(updatedSession);
        return { completed: true };
      }
      const streakDecision = evalData.transparent_rubric?.streak_decision;
      if (autoAdvance && answerMode === 'voice' && !streakDecision?.decision) {
        const nextQ = await getNextQuestionApi(session.id);
        setCurrentQuestion(nextQ);
        setAnswerText('');
        setEvaluation(null);
        setTimerSeconds(0);
        setTimerActive(true);
        setSession(await getSessionApi(session.id));
        return { completed: false };
      }
      return { completed: false, evaluation: evalData };
    } catch (err) {
      setTimerActive(true);
      setInterviewError(err.message || 'Error processing response. Please retry.');
      if (autoAdvance) throw err;
      return null;
    } finally {
      setSubmittingAnswer(false);
    }
  }

  async function handleRetryQuestion() {
    if (!session?.id) return;
    setSubmittingAnswer(true);
    setInterviewError('');
    try {
      const [nextQ, updatedSession] = await Promise.all([
        getNextQuestionApi(session.id),
        getSessionApi(session.id).catch(() => null),
      ]);
      setCurrentQuestion(nextQ);
      setAnswerText('');
      setEvaluation(null);
      setTimerSeconds(0);
      setTimerActive(true);
      if (updatedSession) setSession(updatedSession);
      if (answerBoxRef.current) answerBoxRef.current.focus();
    } catch (err) {
      setInterviewError('Retry failed: ' + (err.message || 'Could not load question. Please try again.'));
    } finally {
      setSubmittingAnswer(false);
    }
  }

  async function handleResumeInterview(sessionId) {
    setLoading(true);
    try {
      let savedSession = await getSessionApi(sessionId);
      if (savedSession.status !== 'in_progress') return;
      let nextQuestion = savedSession.current_question;
      let pendingEvaluation = null;
      if (!nextQuestion) {
        const pendingInteraction = [...(savedSession.interactions || [])].reverse().find(
          (interaction) => interaction.transparent_rubric?.streak_decision?.decision === 'pending',
        );
        if (pendingInteraction) {
          nextQuestion = {
            interaction_id: pendingInteraction.id,
            question_id: pendingInteraction.question_id,
            question_order: pendingInteraction.question_order,
            subject: pendingInteraction.subject,
            topic: pendingInteraction.topic,
            difficulty: pendingInteraction.difficulty,
            question_type: pendingInteraction.question_type,
            question_text: pendingInteraction.question_text,
            expected_concepts: pendingInteraction.expected_concepts || [],
            source_references: pendingInteraction.source_references || [],
            is_intro: false,
          };
          pendingEvaluation = await getEvaluationApi(sessionId, pendingInteraction.id);
        } else {
          nextQuestion = await getNextQuestionApi(sessionId);
          savedSession = await getSessionApi(sessionId);
        }
      }
      setSession(savedSession);
      setCurrentQuestion(nextQuestion);
      setAnswerText(pendingEvaluation?.candidate_answer || '');
      setAnswerMode(savedSession.mode === 'voice' ? 'voice' : 'text');
      setEvaluation(pendingEvaluation);
      setRecommendations(null);
      setTimerSeconds(0);
      setTimerActive(!pendingEvaluation);
      setInterviewPaused(false);
      setActiveTab('interview');
    } catch (err) {
      alert('Could not resume this interview: ' + err.message);
    } finally {
      setLoading(false);
    }
  }

  function handleToggleInterviewPause() {
    const nextPaused = !interviewPaused;
    setInterviewPaused(nextPaused);
    setTimerActive(!nextPaused);
  }

  async function handleAnswerModeChange(mode) {
    if (!session?.id || !currentQuestion || session.status !== 'in_progress' || mode === answerMode || submittingAnswer) return;
    const previousMode = answerMode;
    setAnswerMode(mode);
    try {
      setSession(await updateInterviewModeApi(session.id, mode));
    } catch (error) {
      console.error('Could not persist interview answer mode:', error);
      setAnswerMode(previousMode);
    }
  }

  async function handleExitInterviewRoom() {
    setTimerActive(false);
    setInterviewPaused(false);
    setInterviewError('');
    dispatchInterviewRoom({ type: 'CLEAR' });
    setEvaluation(null);
    setRecommendations(null);
    setActiveTab('history');
    await Promise.all([loadHistory(), loadStats()]);
  }

  async function finalizeSession(sess) {
    try { setRecommendations(await getRecommendationsApi(sess.id)); } catch (e) { console.error(e); }
    setTimerActive(false);
    setCurrentQuestion(null);
    setEvaluation(null);
    setAnswerText('');
    await Promise.all([loadStats(), loadHistory(), loadMastery()]);
  }

  async function handleDownloadReport(sessionId = null) {
    let targetId = null;
    if (typeof sessionId === 'number') {
      targetId = sessionId;
    } else if (typeof sessionId === 'string' && sessionId.trim() !== '' && !isNaN(Number(sessionId))) {
      targetId = Number(sessionId);
    } else if (session?.id) {
      targetId = session.id;
    }

    if (!targetId) {
      alert('No interview session selected to download report.');
      return;
    }

    setReportDownloading(true);
    try {
      const pdfBlob = await getInterviewReportApi(targetId);
      const blob = new Blob([pdfBlob], { type: 'application/pdf' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `smartinterview-report-${targetId}.pdf`);
      document.body.appendChild(link);
      link.click();
      setTimeout(() => {
        if (document.body.contains(link)) {
          document.body.removeChild(link);
        }
        window.URL.revokeObjectURL(url);
      }, 200);
    } catch (err) {
      alert('Error downloading interview report: ' + err.message);
    } finally {
      setReportDownloading(false);
    }
  }

  async function handleNextQuestion() {
    setLoading(true);
    try {
      const updatedSession = await getSessionApi(session.id);
      setSession(updatedSession);
      if (updatedSession.status === 'completed' || updatedSession.status === 'terminated') {
        await finalizeSession(updatedSession);
      } else {
        const nextQ = await getNextQuestionApi(session.id);
        setCurrentQuestion(nextQ);
        setAnswerText(''); setEvaluation(null); setTimerSeconds(0); setTimerActive(true);
        if (answerBoxRef.current) answerBoxRef.current.focus();
      }
    } catch (err) {
      const updatedSession = await getSessionApi(session.id);
      setSession(updatedSession);
      await finalizeSession(updatedSession);
    } finally {
      setLoading(false);
    }
  }

  async function handleStreakDecision(decision) {
    if (!session?.id || !evaluation?.interaction_id || submittingAnswer) return;
    setLoading(true);
    try {
      const updatedSession = await decideInterviewStreakApi(session.id, evaluation.interaction_id, decision);
      setSession(updatedSession);
      if (decision === 'end' || updatedSession.status !== 'in_progress') {
        await finalizeSession(updatedSession);
      } else {
        const nextQuestion = await getNextQuestionApi(session.id);
        setCurrentQuestion(nextQuestion);
        setAnswerText('');
        setEvaluation(null);
        setTimerSeconds(0);
        setTimerActive(true);
        setSession(await getSessionApi(session.id));
      }
    } catch (err) {
      alert('Could not save your decision: ' + err.message);
    } finally {
      setLoading(false);
    }
  }

  // --- Admin Action Handlers ---
  async function handleUploadSyllabusFile(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingSyllabus(true);
    setSyllabusUploadResult(null);
    setAdminNotice('');
    try {
      const res = await uploadAdminSyllabusApi(selectedSubject, file, uploadUnitNumber);
      setSyllabusUploadResult(res);
      setAdminNotice(`✅ ${res.message}`);
    } catch (err) {
      setAdminNotice(`❌ Upload failed: ${err.message}`);
    } finally {
      await loadAdminRagStatus();
      setUploadingSyllabus(false);
      e.target.value = '';
    }
  }

  async function handleDeleteDocument(subjectCode, filename) {
    if (!window.confirm(`Are you sure you want to delete '${filename}' from ${subjectCode} syllabus? The FAISS index will be synchronized.`)) {
      return;
    }
    setLoading(true);
    try {
      const res = await deleteAdminDocumentApi(subjectCode, filename);
      setAdminNotice(`✅ ${res.message}`);
      await loadAdminRagStatus();
    } catch (err) {
      setAdminNotice(`❌ Delete failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }

  async function handleRebuildRag(subjectCode) {
    if (!window.confirm(`Rebuild FAISS vector index for ${subjectCode}? Existing chunks will be re-embedded and synchronized.`)) {
      return;
    }
    setRebuildingRag(true);
    setAdminNotice('');
    try {
      const res = await rebuildAdminRagIndexApi(subjectCode);
      setAdminNotice(`✅ ${res.message}`);
      await loadAdminRagStatus();
    } catch (err) {
      setAdminNotice(`❌ Rebuild failed: ${err.message}`);
    } finally {
      setRebuildingRag(false);
    }
  }

  async function handleCreateSubject(e) {
    e.preventDefault();
    setCreatingSubject(true);
    setAdminNotice('');
    try {
      const created = await createAdminSubjectApi(newSubject);
      setNewSubject({ name: '', code: '', description: '' });
      setShowSubjectForm(false);
      setSelectedSubject(created.code);
      setAdminNotice(created.message);
      await loadAdminRagStatus();
    } catch (err) {
      setAdminNotice(`Subject creation failed: ${err.message}`);
    } finally {
      setCreatingSubject(false);
    }
  }

  function formatTime(secs) {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m}:${s.toString().padStart(2, '0')}`;
  }

  // --- Public Landing Page ---
if (!user && activeTab === 'landing') {
  return (
    <LandingPage
      onGetStarted={() => {
        setAuthMode('login');
        setActiveTab('login');
      }}
      onStartInterview={() => {
        setPostLoginAction('startInterview');
        setAuthMode('login');
        setActiveTab('login');
      }}
    />
  );
}
  // --- Auth View (Shared for Admin and Candidate) ---
  if (!user) {
    if (authMode === 'verify-register' || authMode === 'verify-reset') {
      const isResetVerify = authMode === 'verify-reset';
      const targetEmail = resetEmail || authForm.email || 'your email';
      const [localPart, domainPart] = targetEmail.includes('@') ? targetEmail.split('@') : [targetEmail, ''];
      const maskedEmail = domainPart
        ? `${localPart.slice(0, 2)}${'•'.repeat(Math.max(2, localPart.length - 2))}@${domainPart}`
        : targetEmail;
      const effectiveAnimState = loading ? 'loading' : otpAnimState;

      return (
        <div key={authMode} className="otp-v3-screen">
          {/* Floating translucent geometric shapes */}
          <div className="otp-v3-shape otp-v3-shape-sq-tl" aria-hidden="true" />
          <div className="otp-v3-shape otp-v3-shape-circle-mr" aria-hidden="true" />
          <div className="otp-v3-shape otp-v3-shape-sq-br" aria-hidden="true" />
          <div className="otp-v3-shape otp-v3-shape-dot-r" aria-hidden="true" />

          {/* Top metadata header */}
          <div className="otp-v3-meta-row">
            <div className="otp-v3-dots" aria-hidden="true">
              <span style={{ background: '#D9C7B7' }} />
              <span style={{ background: '#B9AED6' }} />
              <span style={{ background: '#B8D8C2' }} />
            </div>
            <span>OTP Verification v3 — Email</span>
            <span className="otp-v3-badge">SmartInterview</span>
          </div>

          <p className="otp-v3-kicker">MICRO UI 03 / 10</p>
          <h1 className="otp-v3-title">
            OTP Verification<span className="otp-v3-title-v3">v3</span>
          </h1>

          {/* Main glassmorphism card */}
          <div className={`otp-v3-card ${effectiveAnimState === 'error' ? 'is-error' : ''} ${otpAnimState === 'success' ? 'is-success' : ''}`}>
            <div className="otp-v3-card-notch" aria-hidden="true" />

            <h2 className="text-lg font-bold text-[#F5F5EF] text-center">Verify your email</h2>
            <p className="text-xs text-[#E4EBDD]/75 text-center mt-1 mb-5">
              Enter the 6-digit code we sent to <span className="font-semibold text-[#F5F5EF]">{maskedEmail}</span>.
            </p>

            {otpAnimState === 'success' ? (
              <div key={otpSuccessReplayKey} className="otp-v3-success-wrap">
                <svg className="otp-v3-ring-svg" viewBox="0 0 92 92" aria-hidden="true">
                  <circle className="otp-v3-ring-circle" cx="46" cy="46" r="40" />
                  <path className="otp-v3-check-path" d="M30 47 L41 58 L63 35" />
                </svg>
                <p className="mt-5 text-sm font-semibold text-[#B8D8C2]">Verified. You&apos;re all set.</p>
              </div>
            ) : (
              <form onSubmit={handleAuth} className="w-full flex flex-col items-center space-y-4">
                <OtpInputGroup
                  code={authForm.code || ''}
                  setCode={(c) => setAuthForm({ ...authForm, code: c })}
                  disabled={loading}
                  animState={effectiveAnimState}
                />

                {loading && (
                  <p className="text-xs font-medium text-[#B8D8C2] tracking-wide">Verifying...</p>
                )}

                {authError && !loading && (
                  <p className="text-xs font-medium text-rose-300 text-center" role="alert">
                    {authError || "That code isn't right. Try again."}
                  </p>
                )}

                {/* Email notification strip */}
                <div className="otp-v3-strip">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <div className="otp-v3-strip-icon" aria-hidden="true">
                      <Sparkles className="w-3.5 h-3.5" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-[10px] uppercase tracking-wider text-[#B8D8C2]/80 font-semibold">Email</p>
                      <p className="text-xs text-[#F5F5EF]/85 truncate">6-digit code sent to your inbox</p>
                    </div>
                  </div>
                  <button
                    type="submit"
                    disabled={loading || (authForm.code || '').length !== 6}
                    className="otp-v3-strip-pill disabled:opacity-45"
                  >
                    {loading ? '...' : 'Verify'}
                  </button>
                </div>

                {/* Resend section */}
                <div className="text-center text-xs text-[#E4EBDD]/70 pt-1">
                  Didn&apos;t receive the code?{' '}
                  {resendCooldown > 0 ? (
                    <span className="font-semibold text-[#F5F5EF]">Resend in {resendCooldown}s</span>
                  ) : (
                    <button
                      type="button"
                      onClick={isResetVerify ? async () => {
                        setAuthError(''); setAuthSuccess(''); setLoading(true);
                        try {
                          const res = await forgotPasswordApi(targetEmail);
                          setResendCooldown(30);
                          setAuthSuccess(res.message || `A new verification code was sent to ${targetEmail}.`);
                        } catch (err) { setAuthError(err.message || 'Could not resend code.'); }
                        finally { setLoading(false); }
                      } : handleResendRegisterCode}
                      disabled={loading}
                      className="font-semibold text-[#B8D8C2] hover:text-[#F5F5EF] underline underline-offset-2 disabled:opacity-50"
                    >
                      Resend
                    </button>
                  )}
                </div>
              </form>
            )}
          </div>

          {/* Small instructional text / Replay control below card */}
          {otpAnimState === 'success' ? (
            <button
              type="button"
              onClick={() => setOtpSuccessReplayKey((k) => k + 1)}
              className="mt-4 text-xs font-medium text-[#E4EBDD]/70 hover:text-[#F5F5EF] underline underline-offset-4 transition-colors"
            >
              Replay
            </button>
          ) : (
            <div className="mt-4 flex flex-col items-center gap-2">
              <p className="text-[11px] text-[#E4EBDD]/55 text-center">
                Type or paste the 6-digit verification code from your email.
              </p>
              <button
                type="button"
                onClick={() => switchAuthMode(isResetVerify ? 'forgot' : 'register')}
                className="text-[11px] text-[#B9AED6]/80 hover:text-[#F5F5EF] transition-colors"
              >
                {isResetVerify ? 'Use different email' : 'Edit registration details'}
              </button>
            </div>
          )}
        </div>
      );
    }

    const isRegister = authMode === 'register' || authMode === 'verify-register';
    const inputClass = 'auth-input w-full px-3.5 py-2.5 bg-white border border-[#91AD89]/40 rounded-xl text-sm text-[#35483D] focus:outline-none focus:ring-2 focus:ring-[#91AD89]';
    const labelClass = 'block text-xs font-semibold text-[#405448] uppercase tracking-wider mb-1';

    return (
      <div className="min-h-screen bg-gradient-to-br from-[#F8FAF5] via-[#E9E3F4]/40 to-[#B8D8C2]/40 flex items-center justify-center p-4 sm:p-6">
        <div className={`auth-split-container auth-split-enter w-full max-w-5xl min-h-[580px] rounded-3xl grid md:grid-cols-2 ${isRegister ? 'is-register' : ''}`}>
          {/* Login-side forms: login, forgot password, reset-code verification, and new password */}
          <div className="auth-form-panel auth-form-login p-8 sm:p-10 flex flex-col justify-center bg-[#F8FAF5]">
            <div className="auth-stagger auth-stagger-1 flex items-center space-x-2.5 mb-6">
              <div className="w-10 h-10 bg-[#405448] rounded-xl flex items-center justify-center shadow-sm">
                <Brain className="w-6 h-6 text-[#F8FAF5]" />
              </div>
              <div>
                <h1 className="text-xl font-bold text-[#405448]">{authMode === 'login' ? 'Login' : authMode === 'forgot' ? 'Forgot Password' : authMode === 'verify-reset' ? 'Verify Reset Code' : 'Create New Password'}</h1>
                <p className="text-xs text-[#35483D]/75">SmartInterview · AI-Powered Interview Practice</p>
              </div>
            </div>

            {authError && !isRegister && (
              <div role="alert" className="mb-4 p-3 bg-rose-50 border border-rose-200 rounded-xl flex items-start space-x-2">
                <AlertCircle className="w-4 h-4 text-rose-600 mt-0.5 flex-shrink-0" />
                <p className="text-sm text-rose-700">{authError}</p>
              </div>
            )}
            {authSuccess && !isRegister && (
              <div role="status" className="mb-4 p-3 bg-[#B8D8C2]/40 border border-[#91AD89] rounded-xl flex items-start space-x-2">
                <CheckCircle2 className="w-4 h-4 text-[#405448] mt-0.5 flex-shrink-0" />
                <p className="text-sm text-[#35483D]">{authSuccess}</p>
              </div>
            )}

            {authMode === 'login' && (
              <form onSubmit={handleAuth} className="space-y-4">
                <div className="auth-stagger auth-stagger-2">
                  <label className={labelClass}>Email Address</label>
                  <input type="email" required autoComplete="email" className={inputClass}
                    placeholder="alex@example.com or admin@..." value={authForm.email}
                    onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })} />
                </div>
                <div className="auth-stagger auth-stagger-3">
                  <div className="flex justify-between items-center mb-1">
                    <label className={labelClass}>Password</label>
                    <button type="button" onClick={() => switchAuthMode('forgot')} className="text-xs text-[#405448] hover:text-[#91AD89] font-semibold">Forgot Password?</button>
                  </div>
                  <input type="password" required autoComplete="current-password" className={inputClass}
                    placeholder="Enter your password" value={authForm.password}
                    onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })} />
                </div>
                <button type="submit" disabled={loading} className="auth-stagger auth-stagger-4 auth-submit-btn w-full mt-2 py-2.5 px-4 bg-[#405448] hover:bg-[#35483D] text-[#F8FAF5] font-semibold rounded-xl shadow-md text-sm disabled:opacity-50">
                  {loading ? 'Signing in...' : 'Sign In to SmartInterview'}
                </button>
                <div className="pt-3 border-t border-[#91AD89]/20 text-center">
                  <p className="text-sm text-[#35483D]/80">Don't have an account?{' '}
                    <button type="button" onClick={() => switchAuthMode('register')} className="font-bold text-[#405448] hover:text-[#91AD89] underline-offset-2 hover:underline">Create Account</button>
                  </p>
                </div>
              </form>
            )}

            {authMode === 'forgot' && (
              <form onSubmit={handleAuth} className="space-y-4">
                <p className="text-sm text-[#35483D]/80">Enter your registered email address. We'll send you a 6-digit password reset code.</p>
                <div>
                  <label className={labelClass}>Registered Email</label>
                  <input type="email" required autoComplete="email" className={inputClass} placeholder="alex@example.com"
                    value={authForm.email} onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })} />
                </div>
                <button type="submit" disabled={loading} className="auth-submit-btn w-full py-2.5 px-4 bg-[#405448] hover:bg-[#35483D] text-[#F8FAF5] font-semibold rounded-xl shadow-md text-sm disabled:opacity-50">
                  {loading ? 'Sending Code...' : 'Send Reset Code'}
                </button>
                <button type="button" onClick={() => switchAuthMode('login')} className="w-full text-sm font-semibold text-[#405448] hover:underline">Back to Sign In</button>
              </form>
            )}

            {authMode === 'verify-reset' && (
              <form onSubmit={handleAuth} className="space-y-4">
                <p className="text-sm text-[#35483D]/80 text-center">Enter the 6-digit reset code sent to <strong>{resetEmail}</strong>.</p>
                <OtpInputGroup code={authForm.code || ''} setCode={(code) => setAuthForm((prev) => ({ ...prev, code }))} disabled={loading} />
                <button type="submit" disabled={loading || (authForm.code || '').length !== 6} className="auth-submit-btn w-full py-2.5 px-4 bg-[#405448] hover:bg-[#35483D] text-[#F8FAF5] font-semibold rounded-xl shadow-md text-sm disabled:opacity-50">
                  {loading ? 'Verifying...' : 'Verify Reset Code'}
                </button>
                <div className="flex justify-between items-center text-xs">
                  <button type="button" onClick={handleResendResetCode} disabled={loading} className="font-semibold text-[#405448] disabled:opacity-50">Resend Code</button>
                  <button type="button" onClick={() => switchAuthMode('forgot')} className="text-[#35483D]/70">Use different email</button>
                </div>
              </form>
            )}

            {authMode === 'reset' && (
              <form onSubmit={handleAuth} className="space-y-4">
                <p className="text-sm text-[#35483D]/80">Set a new password for <strong>{resetEmail}</strong>.</p>
                <div>
                  <label className={labelClass}>New Password</label>
                  <input type="password" required minLength={6} autoComplete="new-password" className={inputClass} placeholder="Minimum 6 characters"
                    value={authForm.password} onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })} />
                </div>
                <div>
                  <label className={labelClass}>Confirm New Password</label>
                  <input type="password" required minLength={6} autoComplete="new-password" className={inputClass} placeholder="Re-enter new password"
                    value={authForm.confirmPassword} onChange={(e) => setAuthForm({ ...authForm, confirmPassword: e.target.value })} />
                </div>
                <button type="submit" disabled={loading} className="auth-submit-btn w-full py-2.5 px-4 bg-[#405448] hover:bg-[#35483D] text-[#F8FAF5] font-semibold rounded-xl shadow-md text-sm disabled:opacity-50">
                  {loading ? 'Saving...' : 'Save New Password & Sign In'}
                </button>
                <button type="button" onClick={() => switchAuthMode('login')} className="w-full text-sm font-semibold text-[#405448] hover:underline">Back to Sign In</button>
              </form>
            )}
          </div>

          {/* Register-side forms: registration and the requested six-digit OTP screen */}
          <div className="auth-form-panel auth-form-register p-8 sm:p-10 md:pl-28 md:pr-10 flex flex-col justify-center bg-[#F8FAF5]">
            <div className="auth-stagger auth-stagger-1 flex items-center space-x-2.5 mb-5">
              <div className="w-10 h-10 bg-[#405448] rounded-xl flex items-center justify-center shadow-sm">
                <Brain className="w-6 h-6 text-[#F8FAF5]" />
              </div>
              <div>
                <h2 className="text-xl font-bold text-[#405448]">{authMode === 'verify-register' ? 'Verify Your Email' : 'Register'}</h2>
                <p className="text-xs text-[#35483D]/75">{authMode === 'verify-register' ? 'Six-digit email verification' : 'Create your SmartInterview account'}</p>
              </div>
            </div>

            {authError && isRegister && (
              <div role="alert" className="mb-4 p-3 bg-rose-50 border border-rose-200 rounded-xl flex items-start space-x-2">
                <AlertCircle className="w-4 h-4 text-rose-600 mt-0.5 flex-shrink-0" />
                <p className="text-sm text-rose-700">{authError}</p>
              </div>
            )}
            {authSuccess && isRegister && (
              <div role="status" className="mb-4 p-3 bg-[#B8D8C2]/40 border border-[#91AD89] rounded-xl flex items-start space-x-2">
                <CheckCircle2 className="w-4 h-4 text-[#405448] mt-0.5 flex-shrink-0" />
                <p className="text-sm text-[#35483D]">{authSuccess}</p>
              </div>
            )}

            {authMode === 'register' && (
              <form onSubmit={handleAuth} className="space-y-3.5">
                <div className="auth-stagger auth-stagger-2">
                  <label className={labelClass}>Full Name</label>
                  <input type="text" required autoComplete="name" className={inputClass} placeholder="e.g. Alex Morgan" value={authForm.name}
                    onChange={(e) => setAuthForm({ ...authForm, name: e.target.value })} />
                </div>
                <div className="auth-stagger auth-stagger-3">
                  <label className={labelClass}>Email Address</label>
                  <input type="email" required autoComplete="email" className={inputClass} placeholder="alex@example.com" value={authForm.email}
                    onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })} />
                </div>
                <div className="auth-stagger auth-stagger-4">
                  <label className={labelClass}>Password</label>
                  <input type="password" required minLength={6} autoComplete="new-password" className={inputClass} placeholder="Minimum 6 characters" value={authForm.password}
                    onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })} />
                </div>
                <div className="auth-stagger auth-stagger-5">
                  <label className={labelClass}>Confirm Password</label>
                  <input type="password" required minLength={6} autoComplete="new-password" className={inputClass} placeholder="Re-enter password" value={authForm.confirmPassword}
                    onChange={(e) => setAuthForm({ ...authForm, confirmPassword: e.target.value })} />
                </div>
                <button type="submit" disabled={loading} className="auth-stagger auth-stagger-6 auth-submit-btn w-full mt-2 py-2.5 px-4 bg-[#405448] hover:bg-[#35483D] text-[#F8FAF5] font-semibold rounded-xl shadow-md text-sm disabled:opacity-50">
                  {loading ? 'Sending Verification Code...' : 'Create Account'}
                </button>
                <div className="pt-3 border-t border-[#91AD89]/20 text-center">
                  <p className="text-sm text-[#35483D]/80">Already have an account?{' '}
                    <button type="button" onClick={() => switchAuthMode('login')} className="font-bold text-[#405448] hover:text-[#91AD89] underline-offset-2 hover:underline">Sign In</button>
                  </p>
                </div>
              </form>
            )}

            {authMode === 'verify-register' && (
              <form onSubmit={handleAuth} className="space-y-4">
                <div className="text-center mb-2">
                  <div className="w-12 h-12 bg-[#B8D8C2]/50 rounded-full flex items-center justify-center mx-auto mb-2 text-[#405448]">
                    <Sparkles className="w-6 h-6" />
                  </div>
                  <p className="text-sm text-[#35483D]/80">Enter the six-digit code sent to <strong>{resetEmail || authForm.email}</strong> to activate your account.</p>
                </div>
                <div className="otp-card-enter otp-float">
                  <OtpInputGroup code={authForm.code || ''} setCode={(code) => setAuthForm((prev) => ({ ...prev, code }))} disabled={loading} />
                </div>
                <button type="submit" disabled={loading || (authForm.code || '').length !== 6} className="otp-verify-btn auth-submit-btn w-full mt-2 py-2.5 px-4 bg-[#405448] hover:bg-[#35483D] text-[#F8FAF5] font-semibold rounded-xl shadow-md transition-all text-sm disabled:opacity-50">
                  {loading ? 'Verifying & Activating...' : 'Verify & Activate Account'}
                </button>
                <div className="flex justify-between items-center pt-2 text-xs">
                  <button type="button" onClick={handleResendRegisterCode} disabled={loading} className="text-[#405448] hover:text-[#91AD89] font-semibold disabled:opacity-50">Resend Code</button>
                  <button type="button" onClick={() => switchAuthMode('register')} className="text-[#35483D]/70 hover:text-[#405448]">Edit Details</button>
                </div>
              </form>
            )}
          </div>

          {/* Animated diagonal welcome panel */}
          <div className="auth-welcome-panel hidden md:block text-[#F8FAF5]">
            <div className="auth-rotating-bg" />
            <div className="auth-welcome-layer auth-welcome-login">
              <div className="max-w-xs space-y-5 text-center">
                <div className="w-14 h-14 mx-auto rounded-2xl bg-[#F8FAF5]/15 backdrop-blur-sm border border-[#F8FAF5]/25 flex items-center justify-center">
                  <Sparkles className="w-7 h-7 text-[#E8D8C8]" />
                </div>
                <h2 className="text-3xl font-extrabold tracking-tight">WELCOME BACK!</h2>
                <p className="text-sm text-[#F8FAF5]/85 leading-relaxed">Sign in to continue your adaptive AI interviews, coding assessments, and personalized practice.</p>
              </div>
            </div>
            <div className="auth-welcome-layer auth-welcome-register">
              <div className="max-w-xs space-y-5 text-center">
                <div className="w-14 h-14 mx-auto rounded-2xl bg-[#F8FAF5]/15 backdrop-blur-sm border border-[#F8FAF5]/25 flex items-center justify-center">
                  <Sparkles className="w-7 h-7 text-[#E8D8C8]" />
                </div>
                <h2 className="text-3xl font-extrabold tracking-tight">{authMode === 'verify-register' ? 'ONE LAST STEP!' : 'WELCOME!'}</h2>
                <p className="text-sm text-[#F8FAF5]/85 leading-relaxed">{authMode === 'verify-register' ? 'Verify your email with the six-digit code to activate your account.' : 'Create your account to unlock adaptive AI interviews, voice and webcam practice, coding assessments, and personalized feedback.'}</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // --- Admin Navigation Tabs ---
  const adminTabs = [
    { id: 'admin-overview', label: 'Overview & Metrics', icon: Gauge },
    { id: 'admin-candidates', label: 'Candidates', icon: Users },
    { id: 'admin-logins', label: 'User Logins History', icon: History },
    { id: 'admin-analytics', label: 'Topic & Weak Answers', icon: TrendingUp },
    { id: 'admin-rag', label: 'Syllabus & RAG (CN, DAA, SE, WT)', icon: Database },
  ];

  // --- Candidate Navigation Tabs ---
  const candidateTabs = [
    { id: 'dashboard', label: 'Dashboard', icon: Gauge },
    { id: 'interview', label: 'Interview', icon: Sparkles },
    { id: 'coding', label: 'Coding Interview', icon: Terminal },
    { id: 'mastery', label: 'Mastery', icon: TrendingUp },
    { id: 'history', label: 'History', icon: History },
    { id: 'resume', label: 'Resume', icon: FileText },
  ];

  const currentTabs = isAdmin ? adminTabs : candidateTabs;
  const isLiveInterview = !isAdmin && activeTab === 'interview' && Boolean(currentQuestion) && session?.status === 'in_progress';

  return (
    <div className={`min-h-screen bg-gradient-to-br from-sky-50 via-slate-50 to-indigo-100 flex flex-col ${isLiveInterview ? 'h-screen overflow-hidden' : ''}`}>
      {interviewPresenceMessage && (
        <div role="status" aria-live="polite" className="fixed right-4 top-20 z-50 max-w-sm rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-sky-900 shadow-lg">
          {interviewPresenceMessage}
          <button type="button" className="ml-3 font-semibold underline" onClick={() => setInterviewPresenceMessage('')}>Dismiss</button>
        </div>
      )}
      {/* Universal Top Header */}
      <header className="bg-white/70 backdrop-blur-xl border-b border-white/60 sticky top-0 z-10 shrink-0">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className={`flex items-center justify-between ${isLiveInterview ? 'h-13 sm:h-14' : 'h-16'}`}>
            <div className="flex items-center space-x-3">
              <div className={`w-9 h-9 rounded-xl flex items-center justify-center shadow-md ${isAdmin ? 'bg-indigo-600' : 'bg-sky-600'}`}>
                {isAdmin ? <Shield className="w-5 h-5 text-white" /> : <Brain className="w-5 h-5 text-white" />}
              </div>
              <div>
                <span className="font-bold text-slate-900 hidden sm:inline">SmartInterview</span>
                {isAdmin && (
                  <span className="ml-2 text-[10px] font-extrabold uppercase px-2 py-0.5 bg-indigo-100 text-indigo-800 rounded-md">
                    Admin Portal
                  </span>
                )}
              </div>
            </div>
            <nav className="flex items-center space-x-1">
              {currentTabs.map((t) => {
                const Icon = t.icon;
                const active = activeTab === t.id;
                return (
                  <button key={t.id} onClick={() => setActiveTab(t.id)}
                    className={`flex items-center space-x-1.5 px-3 py-2 rounded-lg text-xs font-semibold transition-colors ${
                      active
                        ? (isAdmin ? 'bg-indigo-100 text-indigo-800' : 'bg-sky-100 text-sky-700')
                        : 'text-slate-500 hover:text-slate-800 hover:bg-slate-100'
                    }`}>
                    <Icon className="w-4 h-4" />
                    <span className="hidden md:inline">{t.label}</span>
                  </button>
                );
              })}
            </nav>
            <div className="flex items-center space-x-2">
              <div className="text-right hidden sm:block">
                <p className="text-xs font-bold text-slate-800">{user.name}</p>
                <p className="text-[10px] text-slate-400 font-mono">{user.email}</p>
              </div>
              <button onClick={handleLogout} title="Sign out"
                className="p-1.5 text-slate-400 hover:text-rose-600 rounded-lg transition-colors">
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      </header>

      <main ref={appMainRef} className={`flex-1 w-full mx-auto ${activeTab !== 'interview' && activeTab !== 'landing' ? 'app-rich-theme ' : ''}${
        isLiveInterview
          ? 'px-2 sm:px-4 py-1.5 sm:py-2 max-w-5xl h-[calc(100vh-3.5rem)] max-h-[calc(100vh-3.5rem)] flex flex-col overflow-hidden'
          : 'max-w-7xl px-4 sm:px-6 lg:px-8 py-6'
      }`}>

        {/* ========================================================================= */}
        {/* ADMIN VIEW 1: Overview & Metrics */}
        {/* ========================================================================= */}
        {isAdmin && activeTab === 'admin-overview' && (
          <div className="space-y-6">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold text-slate-900">System Performance & Candidate Activity</h2>
                <p className="text-xs text-slate-500">Live platform telemetry, candidate metrics, and system scores.</p>
              </div>
              <button onClick={loadAdminAll} className="inline-flex items-center space-x-1.5 text-xs font-semibold px-3 py-1.5 bg-white border border-slate-200 rounded-xl hover:bg-slate-50 text-slate-700">
                <RefreshCw className="w-3.5 h-3.5" /><span>Refresh Telemetry</span>
              </button>
            </div>

            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <StatCard icon={Users} label="Total Candidates" value={adminOverview?.total_candidates ?? 0} tone="sky" />
              <StatCard icon={Sparkles} label="Total Interviews" value={adminOverview?.total_interviews ?? 0} tone="indigo" />
              <StatCard icon={CheckCircle2} label="Completed Sessions" value={adminOverview?.completed_interviews ?? 0} tone="emerald" />
              <StatCard icon={Target} label="Platform Avg Score" value={`${adminOverview?.average_score ?? 0}%`} tone="amber" />
            </div>

            <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center space-x-2">
                  <Activity className="w-5 h-5 text-indigo-600" />
                  <h3 className="font-bold text-slate-900 text-sm">Recent Candidate Interviews</h3>
                </div>
                <span className="text-xs text-slate-400">Latest 25 Sessions</span>
              </div>

              {(!adminOverview?.recent_interviews || adminOverview.recent_interviews.length === 0) ? (
                <p className="text-sm text-slate-500 text-center py-6">No candidate interviews recorded yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-slate-400 uppercase tracking-wider">
                        <th className="py-2.5 px-3">Candidate</th>
                        <th className="py-2.5 px-3">Track / Subject</th>
                        <th className="py-2.5 px-3">Status</th>
                        <th className="py-2.5 px-3">Answered</th>
                        <th className="py-2.5 px-3">Score</th>
                        <th className="py-2.5 px-3">Date</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 text-slate-700">
                      {adminOverview.recent_interviews.map((s) => (
                        <tr key={s.id} className="hover:bg-slate-50/70 transition-colors">
                          <td className="py-3 px-3">
                            <p className="font-bold text-slate-900">{s.candidate_name}</p>
                            <p className="text-[11px] text-slate-400">{s.candidate_email}</p>
                          </td>
                          <td className="py-3 px-3 font-semibold text-slate-800">
                            {s.subject} · <span className="font-normal text-slate-500">{s.title}</span>
                          </td>
                          <td className="py-3 px-3">
                            <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                              s.status === 'completed' ? 'bg-emerald-100 text-emerald-800'
                              : s.status === 'terminated' ? 'bg-rose-100 text-rose-800' : 'bg-amber-100 text-amber-800'
                            }`}>{s.status}</span>
                          </td>
                          <td className="py-3 px-3">{s.answered_questions} / {s.total_questions}</td>
                          <td className="py-3 px-3"><ScoreBadge score={s.overall_score} /></td>
                          <td className="py-3 px-3 text-slate-400">{s.created_at ? new Date(s.created_at).toLocaleString() : '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}

        {/* ========================================================================= */}
        {/* ADMIN VIEW 2: Candidates Directory */}
        {/* ========================================================================= */}
        {isAdmin && activeTab === 'admin-candidates' && (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h2 className="text-xl font-bold text-slate-900">Candidate Directory</h2>
                <p className="text-xs text-slate-500">Registered users, roles, resumes, and interview records.</p>
              </div>
              <div className="relative w-full sm:w-64">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input type="text" placeholder="Search candidate by name/email..."
                  value={adminSearchQuery} onChange={(e) => setAdminSearchQuery(e.target.value)}
                  className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-xl text-xs focus:ring-2 focus:ring-indigo-500 focus:outline-none bg-white" />
              </div>
            </div>

            <form onSubmit={handleConfigureUserInterview} className="rounded-2xl border border-indigo-100 bg-white/90 p-5 shadow-sm">
              <div className="mb-4">
                <h3 className="font-bold text-slate-900">Configure an interview</h3>
                <p className="text-xs text-slate-500">Create a candidate-owned interview using indexed subjects and that candidate’s saved resume.</p>
              </div>
              <div className="grid gap-3 md:grid-cols-2">
                <label className="text-xs font-semibold text-slate-600">Candidate
                  <select required value={adminInterviewUser} onChange={(event) => {
                    setAdminInterviewUser(event.target.value);
                    setAdminInterviewResume(false);
                  }} className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-700">
                    <option value="">Select a candidate</option>
                    {adminUsers.filter((candidate) => candidate.role !== 'admin').map((candidate) => (
                      <option key={candidate.id} value={candidate.id}>{candidate.name} · {candidate.email}</option>
                    ))}
                  </select>
                </label>
                <label className="text-xs font-semibold text-slate-600">Answer mode
                  <select value={adminInterviewMode} onChange={(event) => setAdminInterviewMode(event.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-700">
                    <option value="text">Text</option><option value="voice">Voice</option>
                  </select>
                </label>
                <label className="text-xs font-semibold text-slate-600">Question count
                  <input type="number" min="1" max="20" value={adminInterviewCount} onChange={(event) => setAdminInterviewCount(event.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal" />
                </label>
                <label className="text-xs font-semibold text-slate-600">Starting difficulty
                  <select value={adminInterviewDifficulty} onChange={(event) => setAdminInterviewDifficulty(event.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-700">
                    {['beginner', 'easy', 'medium', 'hard'].map((difficulty) => <option key={difficulty} value={difficulty}>{difficulty[0].toUpperCase() + difficulty.slice(1)}</option>)}
                  </select>
                </label>
                <label className="text-xs font-semibold text-slate-600">Question style
                  <select value={adminInterviewQuestionType} disabled={adminInterviewResume} onChange={(event) => setAdminInterviewQuestionType(event.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-700 disabled:bg-slate-100">
                    {['conceptual', 'definition', 'comparison', 'application', 'scenario', 'reasoning', 'debugging'].map((type) => <option key={type} value={type}>{type[0].toUpperCase() + type.slice(1)}</option>)}
                  </select>
                </label>
                <label className={`flex items-center gap-2 self-end rounded-lg border px-3 py-2 text-sm ${adminUsers.find((candidate) => String(candidate.id) === adminInterviewUser)?.resume_status === 'uploaded' ? 'border-sky-200 bg-sky-50 text-slate-700' : 'border-slate-200 bg-slate-50 text-slate-400'}`}>
                  <input type="checkbox" checked={adminInterviewResume} disabled={adminUsers.find((candidate) => String(candidate.id) === adminInterviewUser)?.resume_status !== 'uploaded'} onChange={(event) => setAdminInterviewResume(event.target.checked)} />
                  Use candidate’s saved resume
                </label>
              </div>
              <fieldset className="mt-4 rounded-xl border border-slate-200 p-3">
                <legend className="px-1 text-xs font-semibold text-slate-600">Subjects</legend>
                <div className="flex flex-wrap gap-x-5 gap-y-2 text-sm text-slate-700">
                  <label className="flex items-center gap-2"><input type="checkbox" checked={adminInterviewSubjects.includes('ALL')} onChange={(event) => setAdminInterviewSubjects(event.target.checked ? ['ALL'] : [])} />All active indexed subjects</label>
                  {interviewSubjects.map((subject) => <label key={subject.code} className="flex items-center gap-2"><input type="checkbox" checked={!adminInterviewSubjects.includes('ALL') && adminInterviewSubjects.includes(subject.code)} onChange={(event) => {
                    const next = event.target.checked ? [...adminInterviewSubjects.filter((code) => code !== 'ALL'), subject.code] : adminInterviewSubjects.filter((code) => code !== subject.code);
                    setAdminInterviewSubjects(next);
                  }} />{subject.name}</label>)}
                </div>
              </fieldset>
              <div className="mt-4 flex flex-wrap items-center gap-3">
                <button type="submit" disabled={adminInterviewSaving || !adminInterviewUser || !adminInterviewSubjects.length} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50">{adminInterviewSaving ? 'Creating…' : 'Create interview'}</button>
                {adminInterviewNotice && <p role="status" className="text-sm text-slate-600">{adminInterviewNotice}</p>}
              </div>
            </form>

            <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-400 uppercase tracking-wider">
                      <th className="py-2.5 px-3">Name & Email</th>
                      <th className="py-2.5 px-3">Role</th>
                      <th className="py-2.5 px-3">Resume Status</th>
                      <th className="py-2.5 px-3">Interviews Taken</th>
                      <th className="py-2.5 px-3">Average Score</th>
                      <th className="py-2.5 px-3">Logins</th>
                      <th className="py-2.5 px-3">Last Active</th>
                      <th className="py-2.5 px-3">Registered At</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-slate-700">
                    {adminUsers
                      .filter((u) => !adminSearchQuery || u.name.toLowerCase().includes(adminSearchQuery.toLowerCase()) || u.email.toLowerCase().includes(adminSearchQuery.toLowerCase()))
                      .map((u) => (
                        <tr key={u.id} className="hover:bg-slate-50/70 transition-colors">
                          <td className="py-3 px-3">
                            <p className="font-bold text-slate-900">{u.name}</p>
                            <p className="text-[11px] text-slate-400">{u.email}</p>
                          </td>
                          <td className="py-3 px-3">
                            <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                              u.role === 'admin' ? 'bg-indigo-100 text-indigo-800' : 'bg-slate-100 text-slate-700'
                            }`}>{u.role}</span>
                          </td>
                          <td className="py-3 px-3">
                            <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                              u.resume_status === 'uploaded' ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-500'
                            }`}>{u.resume_status}</span>
                          </td>
                          <td className="py-3 px-3 font-semibold text-slate-800">{u.total_interviews} sessions</td>
                          <td className="py-3 px-3">
                            {u.average_score !== null ? <ScoreBadge score={u.average_score} /> : <span className="text-slate-400">—</span>}
                          </td>
                          <td className="py-3 px-3 font-semibold text-slate-700">{u.login_count ?? 1}</td>
                          <td className="py-3 px-3 text-slate-500">{u.last_login_at ? new Date(u.last_login_at).toLocaleString() : '—'}</td>
                          <td className="py-3 px-3 text-slate-400">{u.created_at ? new Date(u.created_at).toLocaleDateString() : '—'}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* ========================================================================= */}
        {/* ADMIN VIEW: User Logins History */}
        {/* ========================================================================= */}
        {isAdmin && activeTab === 'admin-logins' && (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h2 className="text-xl font-bold text-slate-900">User Logins History</h2>
                <p className="text-xs text-slate-500">Real-time audit log of authenticated user and admin logins with timestamps and client network details.</p>
              </div>
              <button
                onClick={loadAdminLogins}
                className="inline-flex items-center space-x-1.5 px-3.5 py-2 bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 rounded-xl text-xs font-semibold shadow-sm transition-all"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Refresh Logins</span>
              </button>
            </div>

            <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60">
              {(!adminLogins || adminLogins.length === 0) ? (
                <p className="text-sm text-slate-500 text-center py-6">No recent login events recorded yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-slate-400 uppercase tracking-wider">
                        <th className="py-2.5 px-3">User & Email</th>
                        <th className="py-2.5 px-3">Role</th>
                        <th className="py-2.5 px-3">IP Address</th>
                        <th className="py-2.5 px-3">Client / Browser</th>
                        <th className="py-2.5 px-3">Login Timestamp</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 text-slate-700">
                      {adminLogins.map((login) => (
                        <tr key={login.id} className="hover:bg-slate-50/70 transition-colors">
                          <td className="py-3 px-3">
                            <p className="font-bold text-slate-900">{login.name}</p>
                            <p className="text-[11px] text-slate-400">{login.email}</p>
                          </td>
                          <td className="py-3 px-3">
                            <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                              login.role === 'admin' ? 'bg-indigo-100 text-indigo-800' : 'bg-slate-100 text-slate-700'
                            }`}>{login.role}</span>
                          </td>
                          <td className="py-3 px-3 font-mono text-[11px] text-slate-600">{login.ip_address}</td>
                          <td className="py-3 px-3 text-[11px] text-slate-500 max-w-xs truncate" title={login.user_agent}>
                            {login.user_agent}
                          </td>
                          <td className="py-3 px-3 text-slate-700 font-medium">
                            {login.logged_in_at ? new Date(login.logged_in_at).toLocaleString() : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}

        {/* ========================================================================= */}
        {/* ADMIN VIEW 3: Topic & Weak Answers Analytics */}
        {/* ========================================================================= */}
        {isAdmin && activeTab === 'admin-analytics' && (
          <div className="space-y-6">
            <div>
              <h2 className="text-xl font-bold text-slate-900">Missed Topics & Weak Answer Analytics</h2>
              <p className="text-xs text-slate-500">Cross-candidate analysis of low scoring topics and detected technical misconceptions.</p>
            </div>

            <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60">
              {adminWeakTopics.length === 0 ? (
                <p className="text-sm text-slate-500 text-center py-6">No candidate answer evaluations recorded yet.</p>
              ) : (
                <div className="space-y-4">
                  {adminWeakTopics.map((t, idx) => (
                    <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                        <div className="flex items-center space-x-2">
                          <span className="px-2 py-0.5 bg-indigo-100 text-indigo-800 text-[10px] font-bold rounded">
                            {t.subject}
                          </span>
                          <h4 className="font-bold text-slate-900 text-sm">{t.topic}</h4>
                        </div>
                        <div className="flex items-center space-x-3 text-xs font-semibold">
                          <span className="text-slate-500">{t.total_attempts} candidate attempts</span>
                          <span className="text-rose-600 bg-rose-50 px-2 py-0.5 rounded-full border border-rose-200">
                            {t.weak_attempts_count} weak ({t.weak_rate_percentage}%)
                          </span>
                          <ScoreBadge score={t.average_score} />
                        </div>
                      </div>

                      {t.frequently_missed_concepts?.length > 0 && (
                        <div className="text-xs text-slate-600">
                          <span className="font-bold text-slate-700">Frequently Missed Concepts: </span>
                          <span className="text-amber-800">{t.frequently_missed_concepts.join(', ')}</span>
                        </div>
                      )}

                      {t.common_misconceptions?.length > 0 && (
                        <div className="p-2.5 rounded-lg bg-rose-50/70 border border-rose-100 text-xs text-rose-800 space-y-1">
                          <p className="font-bold">Identified Misconceptions:</p>
                          <ul className="list-disc pl-4 space-y-0.5">
                            {t.common_misconceptions.map((m, i) => <li key={i}>{m}</li>)}
                          </ul>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* ========================================================================= */}
        {/* ADMIN VIEW 4: Syllabus & FAISS/RAG Management */}
        {/* ========================================================================= */}
        {isAdmin && activeTab === 'admin-rag' && (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h2 className="text-xl font-bold text-slate-900">Syllabus & FAISS/RAG Knowledge Management</h2>
                <p className="text-xs text-slate-500">Manage documents and indexing status for every registered subject.</p>
              </div>
              <button onClick={() => handleRebuildRag('ALL')} disabled={rebuildingRag}
                className="inline-flex items-center space-x-1.5 text-xs font-semibold px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl shadow-sm transition-all disabled:opacity-50">
                <RefreshCw className={`w-3.5 h-3.5 ${rebuildingRag ? 'animate-spin' : ''}`} />
                <span>{rebuildingRag ? 'Rebuilding All FAISS Indexes...' : 'Rebuild All Indexes'}</span>
              </button>
              <button onClick={() => setShowSubjectForm((visible) => !visible)}
                className="inline-flex items-center space-x-1.5 text-xs font-semibold px-4 py-2 bg-white text-slate-700 border border-slate-300 rounded-xl shadow-sm">
                <FilePlus className="w-3.5 h-3.5" /><span>{showSubjectForm ? 'Cancel' : 'Add Subject'}</span>
              </button>
            </div>

            {showSubjectForm && (
              <form onSubmit={handleCreateSubject} className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-[1fr_1fr_2fr_auto] sm:items-end">
                <label className="text-xs font-semibold text-slate-600">Subject name
                  <input required maxLength={100} value={newSubject.name}
                    onChange={(event) => setNewSubject((current) => ({ ...current, name: event.target.value }))}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-normal" />
                </label>
                <label className="text-xs font-semibold text-slate-600">Subject code
                  <input required maxLength={50} pattern="[A-Za-z0-9][A-Za-z0-9_-]{0,49}" value={newSubject.code}
                    onChange={(event) => setNewSubject((current) => ({ ...current, code: event.target.value }))}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-normal" />
                </label>
                <label className="text-xs font-semibold text-slate-600">Description
                  <input maxLength={2000} value={newSubject.description}
                    onChange={(event) => setNewSubject((current) => ({ ...current, description: event.target.value }))}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-normal" />
                </label>
                <button type="submit" disabled={creatingSubject}
                  className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50">
                  {creatingSubject ? 'Creating...' : 'Create'}
                </button>
              </form>
            )}

            {adminNotice && (
              <div role={/(failed|error):/i.test(adminNotice) ? 'alert' : 'status'} aria-live="polite" className="p-3.5 bg-slate-900 text-white rounded-xl text-xs flex items-center justify-between shadow-sm">
                <span>{adminNotice}</span>
                <button onClick={() => setAdminNotice('')} className="text-slate-400 hover:text-white text-xs px-2">✕</button>
              </div>
            )}

            {/* Subject Selector Tabs */}
            <div className="flex space-x-2 border-b border-slate-200 pb-2">
              {adminRagStatus.map((subject) => {
                const code = subject.subject_code;
                const active = selectedSubject === code;
                return (
                  <button key={code} onClick={() => setSelectedSubject(code)}
                    className={`px-4 py-2 rounded-xl text-xs font-bold transition-all flex items-center space-x-2 ${
                      active ? 'bg-indigo-600 text-white shadow-md' : 'bg-white text-slate-600 hover:bg-slate-100 border border-slate-200'
                    }`}>
                    <span>{subject.subject_name || code}</span>
                    <span className={`text-[10px] px-1.5 py-0.2 rounded-full ${active ? 'bg-indigo-700 text-white' : 'bg-slate-100 text-slate-500'}`}>
                      {subject.total_vectors ?? 0} vectors
                    </span>
                  </button>
                );
              })}
            </div>

            {/* Selected Subject Dashboard Card */}
            {(() => {
              const currentStatus = adminRagStatus.find((s) => s.subject_code === selectedSubject);
              return (
                <div className="space-y-6">
                  <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60 space-y-4">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div>
                        <h3 className="text-lg font-bold text-slate-900">{currentStatus?.subject_name || selectedSubject} ({selectedSubject})</h3>
                        <p className="text-xs text-slate-500">FAISS IndexFlatIP (384-dim) · Subject Isolated Storage</p>
                      </div>
                      <div className="flex items-center space-x-2">
                        <span className={`px-3 py-1 rounded-full text-xs font-bold ${
                          currentStatus?.status === 'ready' ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
                        }`}>
                          FAISS: {currentStatus?.status === 'ready' ? 'Active & Ready' : 'Empty Index'}
                        </span>
                        <button onClick={() => handleRebuildRag(selectedSubject)} disabled={rebuildingRag}
                          className="px-3 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold">
                          Rebuild {selectedSubject} Index
                        </button>
                      </div>
                    </div>

                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                      <MiniStat label="Curriculum Files" value={currentStatus?.total_files ?? 0} />
                      <MiniStat label="Total FAISS Vectors" value={currentStatus?.total_vectors ?? 0} />
                      <MiniStat label="SQLite Chunks" value={currentStatus?.sqlite_chunks_count ?? 0} />
                      <MiniStat label="Tracked Topics" value={currentStatus?.unique_topics_count ?? 0} />
                    </div>
                  </div>

                  {/* Upload New / Replace Syllabus Document */}
                  <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60 space-y-3">
                    <h4 className="font-bold text-slate-900 text-sm flex items-center space-x-2">
                      <UploadCloud className="w-4 h-4 text-indigo-600" />
                      <span>Upload or Replace {selectedSubject} Syllabus Document</span>
                    </h4>
                    <p className="text-xs text-slate-500">
                      Upload PDF, DOCX, TXT, or MD files. Only this document is chunked and embedded; other subject sources remain indexed.
                    </p>
                    <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-600">
                      Unit number
                      <input type="number" min="1" max="10" value={uploadUnitNumber}
                        onChange={(event) => setUploadUnitNumber(event.target.value)} placeholder="Infer from filename"
                        className="w-36 rounded-lg border border-slate-300 px-3 py-2 font-normal" />
                    </label>
                    <label className="flex flex-col items-center justify-center border-2 border-dashed border-indigo-200 rounded-2xl p-6 cursor-pointer hover:bg-indigo-50/50 transition-colors">
                      <UploadCloud className="w-7 h-7 text-indigo-500 mb-2" />
                      <span role={uploadingSyllabus ? 'status' : undefined} aria-live="polite" className="text-xs font-bold text-slate-700">{uploadingSyllabus ? 'Chunking, embedding, and indexing...' : `Upload Document for ${selectedSubject}`}</span>
                      <span className="text-[10px] text-slate-400 mt-1">.pdf · .docx · .txt · .md</span>
                      <input type="file" accept=".pdf,.docx,.txt,.md" className="hidden" onChange={handleUploadSyllabusFile} disabled={uploadingSyllabus} />
                    </label>

                    {syllabusUploadResult && (
                      <div className="p-3 bg-indigo-50 border border-indigo-200 rounded-xl text-xs space-y-1 text-indigo-900">
                        <p className="font-bold">Indexing complete</p>
                        <p>Source ID: <strong>{syllabusUploadResult.source_id}</strong>
                          {syllabusUploadResult.unit_number ? ` · Unit ${syllabusUploadResult.unit_number}` : ''}</p>
                        <p>Indexed chunks: <strong>{syllabusUploadResult.chunks_created}</strong></p>
                        <p className="text-slate-600">{syllabusUploadResult.message}</p>
                      </div>
                    )}
                  </div>

                  {/* Existing Files in Knowledge Base */}
                  <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60">
                    <h4 className="font-bold text-slate-900 text-sm mb-3">Indexed Documents in {selectedSubject} Knowledge Base</h4>
                    {(!currentStatus?.files || currentStatus.files.length === 0) ? (
                      <p className="text-xs text-slate-400">No syllabus documents currently uploaded for {selectedSubject}.</p>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-xs">
                          <thead>
                            <tr className="border-b border-slate-200 text-slate-400 uppercase tracking-wider">
                              <th className="py-2.5 px-3">Filename</th>
                              <th className="py-2.5 px-3">Format</th>
                              <th className="py-2.5 px-3">Size</th>
                              <th className="py-2.5 px-3">Unit</th>
                              <th className="py-2.5 px-3">Ingestion</th>
                              <th className="py-2.5 px-3">Indexed Chunks</th>
                              <th className="py-2.5 px-3 text-right">Actions</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100 text-slate-700">
                            {currentStatus.files.map((file, i) => (
                              <tr key={i} className="hover:bg-slate-50/70 transition-colors">
                                <td className="py-2.5 px-3 font-semibold text-slate-800">{file.filename}</td>
                                <td className="py-2.5 px-3 uppercase text-slate-500">{file.file_type}</td>
                                <td className="py-2.5 px-3 text-slate-500">{Math.round(file.size_bytes / 1024)} KB</td>
                                <td className="py-2.5 px-3 text-slate-500">{file.unit_number ? `Unit ${file.unit_number}` : '—'}</td>
                                <td className="py-2.5 px-3">
                                  <span className={`rounded-full px-2 py-1 text-[10px] font-bold ${
                                    file.ingestion_status === 'indexed' ? 'bg-emerald-100 text-emerald-800'
                                      : file.ingestion_status === 'failed' ? 'bg-rose-100 text-rose-800'
                                      : 'bg-amber-100 text-amber-800'
                                  }`}>{file.ingestion_status || 'pending'}</span>
                                  {file.ingestion_error && <p role="alert" className="mt-1 max-w-xs whitespace-normal text-[10px] text-rose-700">{file.ingestion_error}</p>}
                                </td>
                                <td className="py-2.5 px-3 font-bold text-indigo-700">{file.chunks_count} chunks</td>
                                <td className="py-2.5 px-3 text-right">
                                  <button onClick={() => handleDeleteDocument(selectedSubject, file.filename)}
                                    title="Delete document"
                                    className="p-1.5 text-slate-400 hover:text-rose-600 rounded-lg transition-colors">
                                    <Trash2 className="w-4 h-4" />
                                  </button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                </div>
              );
            })()}
          </div>
        )}

        {/* ========================================================================= */}
        {/* CANDIDATE VIEW: Dashboard, Interview, Mastery, History, Resume */}
        {/* ========================================================================= */}
        {!isAdmin && activeTab === 'dashboard' && (
          <div className="max-w-4xl mx-auto space-y-6">
            {resumeMessage && (
              <div className="p-4 bg-gradient-to-r from-sky-50 to-indigo-50 border border-sky-200 rounded-2xl flex items-center justify-between shadow-sm">
                <div className="flex items-center space-x-3 text-sky-900 text-sm font-medium">
                  <Sparkles className="w-5 h-5 text-sky-600 flex-shrink-0" />
                  <span>{resumeMessage}</span>
                </div>
                <button onClick={() => setResumeMessage('')} className="text-sky-400 hover:text-sky-700 text-xs font-bold px-2 py-1">✕</button>
              </div>
            )}
            <div className="bg-white/80 backdrop-blur-xl p-6 sm:p-8 rounded-2xl shadow-sm border border-white/60">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <div className="flex items-center space-x-2.5">
                    <h2 className="text-2xl font-bold text-slate-900">{profile?.full_name || user.name}</h2>
                    {profileLoading ? (
                      <span role="status" className="text-xs font-semibold px-2.5 py-0.5 bg-slate-100 text-slate-700 rounded-full">Checking resume...</span>
                    ) : profileLoadError && !profile ? (
                      <span className="text-xs font-semibold px-2.5 py-0.5 bg-rose-100 text-rose-800 rounded-full">Resume status unavailable</span>
                    ) : hasResume ? (
                      <span className="inline-flex items-center space-x-1 text-xs font-bold px-2.5 py-0.5 bg-emerald-100 text-emerald-800 rounded-full">
                        <CheckCircle2 className="w-3.5 h-3.5" /><span>Resume Ready</span>
                      </span>
                    ) : (
                      <span className="inline-flex items-center space-x-1 text-xs font-semibold px-2.5 py-0.5 bg-amber-100 text-amber-800 rounded-full">
                        <AlertCircle className="w-3.5 h-3.5" /><span>Upload Resume</span>
                      </span>
                    )}
                  </div>
                  <p className="text-sm text-slate-500 mt-1">{profile?.email || user.email}</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button onClick={() => setActiveTab('coding')}
                    className="px-4 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold rounded-xl text-sm shadow-md transition-all flex items-center space-x-2">
                    <Terminal className="w-4 h-4" />
                    <span>Coding Interview</span>
                  </button>
                  {profileLoading ? (
                    <button type="button" disabled className="px-5 py-2.5 bg-slate-300 text-slate-600 font-semibold rounded-xl text-sm">Checking Resume...</button>
                  ) : profileLoadError && !profile ? (
                    <button type="button" onClick={loadProfile}
                      className="px-5 py-2.5 bg-rose-600 hover:bg-rose-700 text-white font-semibold rounded-xl text-sm">Retry Resume Check</button>
                  ) : hasResume ? (
                    <>
                    <button onClick={() => setActiveTab('interview')}
                      className="px-5 py-2.5 bg-sky-600 hover:bg-sky-700 text-white font-semibold rounded-xl text-sm shadow-md transition-all flex items-center space-x-2">
                      <Play className="w-4 h-4 fill-white" /><span>Start Interview</span>
                    </button>
                    <button onClick={() => setActiveTab('resume')}
                      className="px-4 py-2.5 border border-sky-200 bg-white text-sky-800 font-semibold rounded-xl text-sm">Update Resume</button>
                    </>
                  ) : (
                    <button onClick={() => setActiveTab('resume')}
                      className="px-5 py-2.5 bg-amber-500 hover:bg-amber-600 text-white font-semibold rounded-xl text-sm shadow-md transition-all flex items-center space-x-2">
                      <UploadCloud className="w-4 h-4" /><span>Upload Resume</span>
                    </button>
                  )}
                </div>
              </div>
            </div>

            <section aria-label="Resume management" className="bg-white/80 backdrop-blur-xl p-5 rounded-2xl shadow-sm border border-white/60 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
              <div>
                <h3 className="font-bold text-slate-900">Resume</h3>
                {profileLoading ? (
                  <p role="status" className="text-sm text-slate-500 mt-1">Loading saved resume...</p>
                ) : profileLoadError ? (
                  <p role="alert" className="text-sm text-rose-700 mt-1">{profileLoadError}</p>
                ) : hasResume ? (
                  <p className="text-sm text-slate-600 mt-1">
                    {profile.resume_filename || 'Resume saved'}
                    {profile.resume_uploaded_at && ` · Uploaded ${new Date(profile.resume_uploaded_at).toLocaleDateString()}`}
                  </p>
                ) : (
                  <p className="text-sm text-slate-600 mt-1">No resume uploaded yet.</p>
                )}
              </div>
              <button type="button" onClick={() => setActiveTab('resume')} disabled={profileLoading || Boolean(profileLoadError)}
                className="shrink-0 px-4 py-2.5 border border-sky-200 bg-white text-sky-800 font-semibold rounded-xl text-sm disabled:opacity-50">
                {hasResume ? 'Update Resume' : 'Upload Resume'}
              </button>
            </section>

            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <StatCard icon={Sparkles} label="Interviews" value={stats?.total_interviews ?? 0} tone="sky" />
              <StatCard icon={CheckCircle2} label="Completed" value={stats?.completed_interviews ?? 0} tone="emerald" />
              <StatCard icon={Target} label="Average Score" value={`${stats?.average_score ?? 0}%`} tone="indigo" />
              <StatCard icon={Award} label="Best Score" value={`${stats?.best_score ?? 0}%`} tone="amber" />
            </div>

            <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center space-x-2">
                  <History className="w-4 h-4 text-sky-600" />
                  <h3 className="font-bold text-slate-900 text-sm">Recent Interviews</h3>
                </div>
                <button onClick={() => setActiveTab('history')} className="text-xs font-semibold text-sky-600 hover:text-sky-800">View All</button>
              </div>
              {(!stats?.recent || stats.recent.length === 0) ? (
                <p className="text-sm text-slate-500">No interviews yet. Start one to see your progress here.</p>
              ) : (
                <div className="space-y-2">
                  {stats.recent.slice(0, 4).map((s) => (
                    <div key={s.id} className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200">
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-slate-800 truncate">{s.subject} · {s.title}</p>
                        <p className="text-xs text-slate-500">{s.answered}/{s.total_questions} answered · {s.status}</p>
                      </div>
                      <ScoreBadge score={s.score} />
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60">
              <div className="flex items-center space-x-2 mb-3">
                <User className="w-4 h-4 text-sky-600" />
                <h3 className="font-bold text-slate-900 text-sm">Profile Snapshot</h3>
              </div>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <MiniStat label="Education" value={profile?.education || '—'} />
                <MiniStat label="Experience" value={`${profile?.experience_years ?? 0} yrs`} />
                <MiniStat label="Skills" value={(profile?.skills || []).length} />
                <MiniStat label="Projects" value={(profile?.projects || []).length} />
              </div>
              <p className="text-sm text-slate-600 mt-3">{profile?.summary || 'Upload a resume to build your profile.'}</p>
            </div>
          </div>
        )}

        {!isAdmin && activeTab === 'interview' && (
          <ConversationalInterviewView
            session={session}
            currentQuestion={currentQuestion}
            answerText={answerText}
            setAnswerText={setAnswerText}
            answerMode={answerMode}
            setAnswerMode={setAnswerMode}
            timerSeconds={timerSeconds}
            formatTime={formatTime}
            submittingAnswer={submittingAnswer}
            handleSubmitAnswer={handleSubmitAnswer}
            evaluation={evaluation}
            handleNextQuestion={handleNextQuestion}
            interviewPaused={interviewPaused}
            handleToggleInterviewPause={handleToggleInterviewPause}
            handleExitInterviewRoom={handleExitInterviewRoom}
            handleStreakDecision={handleStreakDecision}
            handleAnswerModeChange={handleAnswerModeChange}
            hasResume={hasResume}
            profileLoading={profileLoading}
            profileLoadError={profileLoadError}
            resumePractice={resumePractice}
            setResumePractice={setResumePractice}
            selectedInterviewSubject={selectedInterviewSubject}
            setSelectedInterviewSubject={setSelectedInterviewSubject}
            selectedInterviewUnit={selectedInterviewUnit}
            setSelectedInterviewUnit={setSelectedInterviewUnit}
            selectedInterviewSources={selectedInterviewSources}
            setSelectedInterviewSources={setSelectedInterviewSources}
            interviewSubjects={interviewSubjects}
            handleStartInterview={handleStartInterview}
            loading={loading}
            answerBoxRef={answerBoxRef}
            recommendations={recommendations}
            handleDownloadReport={handleDownloadReport}
            reportDownloading={reportDownloading}
            ResultsPanel={ResultsPanel}
            difficultyClass={difficultyClass}
            candidateName={user?.name || profile?.name || 'Candidate'}
            interviewError={interviewError}
            handleRetryQuestion={handleRetryQuestion}
          />
        )}

        {!isAdmin && (
          <div className={`${activeTab === 'coding' ? 'block' : 'hidden'} max-w-6xl mx-auto`}>
            <CodingInterviewSection
              resumeSessionRequest={resumeCodingRequest}
              onResumeHandled={() => setResumeCodingRequest(null)}
            />
          </div>
        )}

        {!isAdmin && activeTab === 'mastery' && (
          <div className="max-w-4xl mx-auto space-y-6">
            <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60">
              <div className="flex items-center space-x-2 mb-4">
                <TrendingUp className="w-5 h-5 text-sky-600" />
                <h2 className="text-lg font-bold text-slate-900">Learner Mastery Model</h2>
              </div>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-5">
                <StatCard icon={BookOpen} label="Topics Tracked" value={learnerProfile?.total_topics_tracked ?? 0} tone="sky" />
                <StatCard icon={Target} label="Avg Mastery" value={`${Math.round((learnerProfile?.average_mastery || 0) * 100)}%`} tone="indigo" />
                <StatCard icon={CheckCircle2} label="Strong" value={learnerProfile?.strong_topics?.length ?? 0} tone="emerald" />
                <StatCard icon={AlertTriangle} label="Weak" value={learnerProfile?.weak_topics?.length ?? 0} tone="rose" />
              </div>
              {(!learnerProfile?.masteries || learnerProfile.masteries.length === 0) ? (
                <p className="text-sm text-slate-500">Complete an interview to start tracking topic mastery.</p>
              ) : (
                <div className="space-y-2">
                  {learnerProfile.masteries.map((m) => (
                    <div key={m.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                      <div className="flex items-center justify-between mb-1.5">
                        <p className="text-sm font-semibold text-slate-800">{m.topic} <span className="text-xs text-slate-400">({m.subject_code})</span></p>
                        <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${
                          m.status === 'mastered' ? 'bg-emerald-100 text-emerald-800'
                          : m.status === 'weak' ? 'bg-rose-100 text-rose-800' : 'bg-amber-100 text-amber-800'
                        }`}>{m.status}</span>
                      </div>
                      <div className="w-full h-2 bg-slate-200 rounded-full overflow-hidden">
                        <div className="h-full bg-sky-500 rounded-full" style={{ width: `${m.mastery_percentage}%` }} />
                      </div>
                      <p className="text-xs text-slate-500 mt-1">{m.mastery_percentage}% · {m.total_attempts} attempts · {m.accuracy_rate}% accuracy</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {!isAdmin && activeTab === 'history' && (
          <div className="max-w-4xl mx-auto space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900 flex items-center space-x-2">
                <History className="w-5 h-5 text-sky-600" /><span>Interview History</span>
              </h2>
              <button onClick={() => { loadHistory(); loadStats(); }} className="text-xs font-semibold text-sky-600 hover:text-sky-800 flex items-center space-x-1">
                <RefreshCw className="w-3.5 h-3.5" /><span>Refresh</span>
              </button>
            </div>
            {history.length === 0 ? (
              <div className="bg-white/80 backdrop-blur-xl p-8 rounded-2xl shadow-sm border border-white/60 text-center text-slate-500 text-sm">
                No interviews recorded yet.
              </div>
            ) : (
              history.map((s) => (
                <div key={`${s.session_type || 'mock'}-${s.id}`} className="bg-white/80 backdrop-blur-xl p-5 rounded-2xl shadow-sm border border-white/60">
                  {s.session_type === 'coding' ? (
                    <>
                      <div className="flex items-start justify-between gap-4">
                        <div>
                          <p className="font-bold text-slate-900">{s.title}</p>
                          <p className="text-xs text-slate-500 mt-0.5">Coding Interview · DAA · {s.topic}</p>
                          <p className="text-xs text-slate-500 mt-1">
                            Started {s.started_at ? new Date(s.started_at).toLocaleString() : '—'}
                            {' · '}Last activity {s.last_activity_at ? new Date(s.last_activity_at).toLocaleString() : '—'}
                          </p>
                          <p className="text-xs text-slate-500 mt-1">
                            Status: <span className="font-semibold capitalize">{s.status.replace('_', ' ')}</span>
                            {s.submission_id != null && (
                              <> · Latest submission: {s.passed_tests}/{s.total_tests} tests · {Math.round(s.overall_score || 0)}%</>
                            )}
                          </p>
                        </div>
                        {s.submission_id != null && <ScoreBadge score={s.overall_score} />}
                      </div>
                      <div className="mt-3 flex items-center justify-between">
                        <span className="text-xs text-slate-500">Scenario #{s.question_id}</span>
                        <button
                          onClick={() => {
                            setResumeCodingRequest({
                              questionId: s.question_id,
                              sessionId: s.status === 'in_progress' ? s.id : null,
                            });
                            setActiveTab('coding');
                          }}
                          className="inline-flex items-center space-x-1.5 text-xs font-semibold px-3 py-1.5 bg-sky-50 hover:bg-sky-100 text-sky-700 rounded-xl border border-sky-200 transition-all"
                        >
                          <Terminal className="w-3.5 h-3.5" />
                          <span>{s.status === 'in_progress' ? 'Continue Interview' : 'Solve Again'}</span>
                        </button>
                      </div>
                    </>
                  ) : (
                    <>
                  <div className="flex items-start justify-between">
                    <div>
                      <p className="font-bold text-slate-900">{s.title}</p>
                      <p className="text-xs text-slate-500 mt-0.5">
                        {s.subject} · {s.mode === 'voice' ? 'Voice' : 'Text'} interview · {s.started_at ? new Date(s.started_at).toLocaleString() : '—'}
                      </p>
                      <p className="text-xs text-slate-500 mt-1">
                        {s.answered_questions}/{s.total_questions} answered · status: <span className="font-semibold">{s.status}</span>
                      </p>
                      {s.completion_reason && <p className="text-xs text-slate-500 mt-1 italic">{s.completion_reason}</p>}
                    </div>
                    <ScoreBadge score={s.overall_score} />
                  </div>
                  <div className="mt-3 flex items-center justify-between">
                    <div className="flex items-center gap-2">
                    <button onClick={() => handleDownloadReport(s.id)} disabled={reportDownloading}
                      className="inline-flex items-center space-x-1.5 text-xs font-semibold px-3 py-1.5 bg-sky-50 hover:bg-sky-100 text-sky-700 rounded-xl border border-sky-200 transition-all disabled:opacity-50">
                      <Download className="w-3.5 h-3.5" /><span>Download PDF Report</span>
                    </button>
                    {s.status === 'in_progress' && (
                      <button onClick={() => handleResumeInterview(s.id)} disabled={loading}
                        className="inline-flex items-center space-x-1.5 text-xs font-semibold px-3 py-1.5 bg-slate-900 hover:bg-slate-800 text-white rounded-xl transition-all disabled:opacity-50">
                        <Play className="w-3.5 h-3.5" /><span>Resume {s.mode === 'voice' ? 'Voice' : 'Text'} Interview</span>
                      </button>
                    )}
                    </div>
                    <span className="text-[10px] uppercase font-bold text-slate-400">{s.mode || 'text'} mode</span>
                  </div>
                  {s.interactions?.length > 0 && (
                    <details className="mt-3">
                      <summary className="text-xs font-semibold text-sky-600 cursor-pointer">View {s.interactions.length} question details</summary>
                      <div className="mt-2 space-y-2">
                        {s.interactions.map((it) => (
                          <div key={it.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                            <div className="flex justify-between items-start">
                              <p className="text-xs font-semibold text-slate-700">Q{it.question_order} · {it.topic} <span className="text-slate-400">({it.difficulty})</span></p>
                              <span className="text-xs font-bold text-slate-700">{it.evaluation_score != null ? `${Math.round(it.evaluation_score)}%` : '—'}</span>
                            </div>
                            <p className="text-xs text-slate-600 mt-1">{it.question_text}</p>
                            <SourceReferences
                              references={it.source_references}
                              subject={it.subject || s.subject}
                              topic={it.topic}
                            />
                            {it.candidate_answer != null && (
                              <div className="mt-2 space-y-1">
                                {it.answered_at && <p className="text-[10px] text-slate-400">Answered {new Date(it.answered_at).toLocaleString()}</p>}
                                <p className="text-xs text-slate-700"><span className="font-semibold">Your answer: </span>{it.candidate_answer}</p>
                                {it.transparent_rubric?.voice_input && (
                                  <p className="text-[10px] text-slate-500">
                                    Browser ASR confidence: {it.transparent_rubric.voice_input.transcription_confidence == null
                                      ? 'unavailable'
                                      : `${Math.round(it.transparent_rubric.voice_input.transcription_confidence * 100)}%`}
                                    {' · '}pronunciation not assessed from transcript
                                  </p>
                                )}
                                {it.correct_answer && (
                                  <p className="text-xs text-slate-700 whitespace-pre-wrap"><span className="font-semibold text-emerald-700">Model answer: </span>{it.correct_answer}</p>
                                )}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    </details>
                  )}
                    </>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {!isAdmin && activeTab === 'resume' && (
          <div className="max-w-4xl mx-auto space-y-6">
            <div className="bg-white/80 backdrop-blur-xl p-6 sm:p-8 rounded-2xl shadow-sm border border-white/60">
              <div className="flex items-center space-x-2 mb-1">
                <FileText className="w-5 h-5 text-sky-600" />
                <h2 className="text-lg font-bold text-slate-900">Resume & Profile</h2>
              </div>
              <p className="text-sm text-slate-500 mb-4">
                {profileLoading
                  ? 'Checking your saved resume...'
                  : profileLoadError
                    ? 'Could not confirm your saved resume. Please retry.'
                    : hasResume
                  ? 'Your resume is parsed and stored. You can upload a new version to update your profile.'
                  : 'Upload your resume (PDF, DOCX, or TXT). It is parsed to personalise your interview.'}
              </p>
              {profileLoadError && (
                <div role="alert" className="mb-4 flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
                  <span>{profileLoadError}</span>
                  <button type="button" onClick={loadProfile} className="shrink-0 font-semibold underline">Retry</button>
                </div>
              )}
              {profileLoading && <p role="status" className="mb-4 text-sm text-slate-600">Loading your saved resume status...</p>}
              <label className="flex flex-col items-center justify-center border-2 border-dashed border-sky-300 rounded-2xl p-8 cursor-pointer hover:bg-sky-50/50 transition-colors">
                <UploadCloud className="w-8 h-8 text-sky-500 mb-2" />
                <span className="text-sm font-semibold text-slate-700">{resumeUploading ? 'Parsing resume...' : hasResume ? 'Replace / Update Resume' : 'Upload Resume'}</span>
                <span className="text-xs text-slate-400 mt-1">PDF · DOCX · TXT (max 10 MB)</span>
                <input type="file" accept=".pdf,.docx,.txt" className="hidden" onChange={handleResumeUpload} disabled={resumeUploading || profileLoading} />
              </label>
              {resumeMessage && (
                <p className="text-sm mt-3 text-sky-700 bg-sky-50 border border-sky-200 rounded-xl p-3">{resumeMessage}</p>
              )}
            </div>

            {profile && (
              <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60 space-y-5">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <InfoRow label="Full Name" value={profile.full_name} />
                  <InfoRow label="Email" value={profile.email} />
                  <InfoRow label="Phone" value={profile.phone} />
                  <InfoRow label="Experience" value={`${profile.experience_years ?? 0} years`} />
                  <InfoRow label="Resume File" value={profile.resume_filename} />
                  <InfoRow label="Uploaded" value={profile.resume_uploaded_at ? new Date(profile.resume_uploaded_at).toLocaleString() : 'Date unavailable'} />
                  <InfoRow label="Status" value={profile.resume_status} />
                </div>
                <div>
                  <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-1.5 flex items-center space-x-1">
                    <GraduationCap className="w-3.5 h-3.5" /><span>Education</span>
                  </p>
                  <p className="text-sm text-slate-700">{profile.education || '—'}</p>
                </div>
                <ChipList title="Skills" items={profile.skills} tone="sky" />
                <ChipList title="Certifications" items={profile.certifications} tone="amber" />
                <div>
                  <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-1.5 flex items-center space-x-1">
                    <FolderGit2 className="w-3.5 h-3.5" /><span>Projects</span>
                  </p>
                  {(!profile.projects || profile.projects.length === 0) ? (
                    <p className="text-sm text-slate-500">—</p>
                  ) : (
                    <div className="space-y-2">
                      {profile.projects.map((p, i) => (
                        <div key={i} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-sm text-slate-700">
                          {typeof p === 'string' ? p : (p.title || p.name || JSON.stringify(p))}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

function StatCard({ icon: Icon, label, value, tone = 'sky' }) {
  const tones = {
    sky: 'text-sky-600 bg-sky-50',
    emerald: 'text-emerald-600 bg-emerald-50',
    indigo: 'text-indigo-600 bg-indigo-50',
    amber: 'text-amber-600 bg-amber-50',
    rose: 'text-rose-600 bg-rose-50',
  };
  return (
    <div className="bg-white/80 backdrop-blur-xl p-4 rounded-2xl shadow-sm border border-white/60">
      <div className={`w-9 h-9 rounded-xl flex items-center justify-center mb-2 ${tones[tone] || tones.sky}`}>
        <Icon className="w-5 h-5" />
      </div>
      <p className="text-2xl font-black text-slate-900">{value}</p>
      <p className="text-xs text-slate-500 font-semibold">{label}</p>
    </div>
  );
}

function MiniStat({ label, value }) {
  return (
    <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
      <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">{label}</p>
      <p className="text-sm font-semibold text-slate-800 truncate">{value}</p>
    </div>
  );
}

function InfoRow({ label, value }) {
  return (
    <div>
      <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">{label}</p>
      <p className="text-sm font-semibold text-slate-800">{value || '—'}</p>
    </div>
  );
}

function ChipList({ title, items, tone = 'sky' }) {
  const tones = { sky: 'bg-sky-100 text-sky-800', amber: 'bg-amber-100 text-amber-800' };
  return (
    <div>
      <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-1.5">{title}</p>
      {(!items || items.length === 0) ? (
        <p className="text-sm text-slate-500">—</p>
      ) : (
        <div className="flex flex-wrap gap-1.5">
          {items.map((s, i) => (
            <span key={i} className={`text-xs px-2 py-0.5 rounded-full ${tones[tone]}`}>{s}</span>
          ))}
        </div>
      )}
    </div>
  );
}

function ScoreBadge({ score }) {
  const v = Math.round(score || 0);
  const cls = v >= 75 ? 'bg-emerald-100 text-emerald-800'
    : v >= 50 ? 'bg-amber-100 text-amber-800' : 'bg-rose-100 text-rose-800';
  return <span className={`text-sm font-black px-3 py-1 rounded-xl ${cls}`}>{v}%</span>;
}

function ResultsPanel({ recommendations, onDownload, downloading }) {
  return (
    <div className="bg-white/80 backdrop-blur-xl p-6 rounded-2xl shadow-sm border border-white/60 space-y-5">
      <section>
        <p className="text-sm font-bold text-slate-900 mb-3 flex items-center space-x-1.5">
          <BookOpen className="w-4 h-4 text-sky-600" /><span>STUDY PLAN</span>
        </p>
        {recommendations?.recommendations?.length > 0 ? (
          <div className="space-y-3">
            {recommendations.recommendations.map((r) => (
              <div key={r.id} className="p-4 rounded-xl bg-slate-50 border border-slate-200">
                <p className="text-sm font-bold text-slate-800">{r.topic} <span className="text-xs text-slate-400">({r.subject_code})</span></p>
                <p className="text-xs text-slate-600 mt-1">{r.recommendation_text}</p>
                {r.resources?.length > 0 && (
                  <div className="mt-2 space-y-1">
                    {r.resources.slice(0, 1).map((res, i) => (
                      <p key={i} className="text-[11px] text-sky-700 bg-sky-50 rounded-lg p-2">
                        <span className="font-semibold">{res.document_name}</span> — {res.excerpt}
                      </p>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-slate-500">No study recommendations are available for this interview.</p>
        )}
      </section>
      <button onClick={onDownload} disabled={downloading}
        className="w-full py-3 bg-sky-600 hover:bg-sky-700 text-white font-semibold rounded-xl shadow-md transition-all flex items-center justify-center space-x-2 disabled:opacity-50">
        <Download className="w-4 h-4" /><span>{downloading ? 'Preparing PDF...' : 'Download Interview PDF'}</span>
      </button>
    </div>
  );
}
