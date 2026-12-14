const API_BASE = import.meta.env.VITE_API_BASE ?? '';


function getAuthHeaders() {
  const token = localStorage.getItem('token');
  const headers = { 'Content-Type': 'application/json' };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
}

export async function loginApi(email, password) {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Login failed' }));
    throw new Error(err.detail || 'Login failed');
  }
  return res.json();
}

export async function requestRegisterCodeApi(name, email, password, role = 'candidate') {
  const res = await fetch(`${API_BASE}/auth/register-request`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, email, password, role }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to request registration code' }));
    throw new Error(err.detail || 'Failed to request registration code');
  }
  return res.json();
}

export async function verifyRegistrationCodeApi(email, code) {
  const res = await fetch(`${API_BASE}/auth/verify-registration-code`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, code }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Verification failed' }));
    throw new Error(err.detail || 'Verification failed');
  }
  return res.json();
}

export async function resendRegistrationCodeApi(email) {
  const res = await fetch(`${API_BASE}/auth/resend-registration-code`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to resend code' }));
    throw new Error(err.detail || 'Failed to resend code');
  }
  return res.json();
}

export async function registerApi(name, email, password, role = 'candidate') {
  const res = await fetch(`${API_BASE}/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, email, password, role }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Registration failed' }));
    throw new Error(err.detail || 'Registration failed');
  }
  return res.json();
}


export async function forgotPasswordApi(email) {
  const res = await fetch(`${API_BASE}/auth/forgot-password`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to process request' }));
    throw new Error(err.detail || 'Failed to process request');
  }
  return res.json();
}

export async function verifyResetCodeApi(email, code) {
  const res = await fetch(`${API_BASE}/auth/verify-reset-code`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, code }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Verification failed' }));
    throw new Error(err.detail || 'Verification failed');
  }
  return res.json();
}

export async function resetPasswordApi(email, newPassword) {
  const res = await fetch(`${API_BASE}/auth/reset-password`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, new_password: newPassword }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Password reset failed' }));
    throw new Error(err.detail || 'Password reset failed');
  }
  return res.json();
}

export async function getMeApi() {
  const res = await fetch(`${API_BASE}/auth/me`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error('Session expired');
  return res.json();
}

export async function getIndexedInterviewSubjectsApi() {
  const res = await fetch(`${API_BASE}/system/subjects`);
  if (!res.ok) throw new Error('Failed to load indexed interview subjects');
  return res.json();
}

export async function uploadResumeApi(file) {
  const token = localStorage.getItem('token');
  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${API_BASE}/profile/resume`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
    },
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Resume upload failed' }));
    throw new Error(err.detail || 'Resume upload failed');
  }
  return res.json();
}

export async function getProfileApi() {
  const res = await fetch(`${API_BASE}/profile`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Could not load your profile' }));
    throw new Error(err.detail || 'Could not load your profile');
  }
  return res.json();
}

export async function getInterviewsApi() {
  const res = await fetch(`${API_BASE}/interviews`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) return [];
  return res.json();
}

export async function startInterviewApi(payload) {
  const res = await fetch(`${API_BASE}/interviews`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to start interview' }));
    throw new Error(err.detail || 'Failed to start interview');
  }
  return res.json();
}

export async function updateInterviewModeApi(sessionId, mode) {
  const res = await fetch(`${API_BASE}/interviews/${sessionId}/mode`, {
    method: 'PATCH',
    headers: getAuthHeaders(),
    body: JSON.stringify({ mode }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to update answer mode' }));
    throw new Error(err.detail || 'Failed to update answer mode');
  }
  return res.json();
}

export async function getNextQuestionApi(sessionId) {
  const res = await fetch(`${API_BASE}/interviews/${sessionId}/next`, {
    method: 'POST',
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to load next question' }));
    throw new Error(err.detail || 'Failed to load next question');
  }
  return res.json();
}

export async function submitAnswerApi(sessionId, interactionId, answer, durationSeconds, speechMetadata = null) {
  const payload = { answer, duration_seconds: durationSeconds };
  if (speechMetadata) payload.speech_metadata = speechMetadata;
  const res = await fetch(`${API_BASE}/interviews/${sessionId}/interactions/${interactionId}/answer`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(payload),
  });
  if (!res.ok && res.status !== 204) {
    const err = await res.json().catch(() => ({ detail: 'Failed to submit answer' }));
    throw new Error(err.detail || 'Failed to submit answer');
  }
  return true;
}

export async function getEvaluationApi(sessionId, interactionId) {
  const res = await fetch(`${API_BASE}/interviews/${sessionId}/interactions/${interactionId}/evaluation`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Evaluation not available' }));
    throw new Error(err.detail || 'Evaluation not available');
  }
  return res.json();
}

export async function getSessionApi(sessionId) {
  const res = await fetch(`${API_BASE}/interviews/${sessionId}`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) throw new Error('Session not found');
  return res.json();
}

export async function finishInterviewApi(sessionId) {
  const res = await fetch(`${API_BASE}/interviews/${sessionId}/finish`, {
    method: 'POST',
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to finish interview' }));
    throw new Error(err.detail || 'Failed to finish interview');
  }
  return res.json();
}

export async function decideInterviewStreakApi(sessionId, interactionId, decision) {
  const res = await fetch(`${API_BASE}/interviews/${sessionId}/streak-decision`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({ interaction_id: interactionId, decision }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to save interview decision' }));
    throw new Error(err.detail || 'Failed to save interview decision');
  }
  return res.json();
}

export async function getInterviewReportApi(sessionId) {
  const res = await fetch(`${API_BASE}/interviews/${sessionId}/report.pdf`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to download interview report' }));
    throw new Error(err.detail || 'Failed to download interview report');
  }
  return res.blob();
}

export async function getLearnerMasteryApi(subjectCode = null) {
  const url = subjectCode ? `${API_BASE}/learner/mastery/${subjectCode}` : `${API_BASE}/learner/mastery`;
  const res = await fetch(url, { headers: getAuthHeaders() });
  if (!res.ok) return null;
  return res.json();
}

export async function getRecommendationsApi(sessionId) {
  const res = await fetch(`${API_BASE}/recommendations/session/${sessionId}`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) return null;
  return res.json();
}

export async function getInterviewStatsApi() {
  const res = await fetch(`${API_BASE}/interviews/stats/overview`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) return null;
  return res.json();
}

// --- Admin Dashboard APIs (Protected by Admin RBAC) ---

export async function getAdminOverviewApi() {
  const res = await fetch(`${API_BASE}/admin/overview`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to fetch admin overview' }));
    throw new Error(err.detail || 'Access denied');
  }
  return res.json();
}

export async function getAdminUsersApi() {
  const res = await fetch(`${API_BASE}/admin/users`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to fetch users' }));
    throw new Error(err.detail || 'Access denied');
  }
  return res.json();
}

export async function createAdminUserInterviewApi(userId, payload) {
  const res = await fetch(`${API_BASE}/admin/users/${userId}/interviews`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to configure interview' }));
    throw new Error(err.detail || 'Failed to configure interview');
  }
  return res.json();
}

export async function getAdminWeakTopicsApi() {
  const res = await fetch(`${API_BASE}/admin/analytics/weak-topics`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to fetch weak topics' }));
    throw new Error(err.detail || 'Access denied');
  }
  return res.json();
}

export async function getAdminRagStatusApi() {
  const res = await fetch(`${API_BASE}/admin/rag/status`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to fetch RAG status' }));
    throw new Error(err.detail || 'Access denied');
  }
  return res.json();
}

export async function createAdminSubjectApi(subject) {
  const res = await fetch(`${API_BASE}/admin/subjects`, {
    method: 'POST',
    headers: { ...getAuthHeaders(), 'Content-Type': 'application/json' },
    body: JSON.stringify(subject),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to create subject' }));
    throw new Error(err.detail || 'Failed to create subject');
  }
  return res.json();
}

export async function uploadAdminSyllabusApi(subjectCode, file, unitNumber = null) {
  const token = localStorage.getItem('token');
  const formData = new FormData();
  formData.append('file', file);
  if (unitNumber) formData.append('unit_number', String(unitNumber));

  const res = await fetch(`${API_BASE}/admin/syllabus/${subjectCode}/upload`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
    },
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => null);
    const detail = err?.detail;
    const message = Array.isArray(detail)
      ? detail.map((item) => {
          const location = Array.isArray(item.loc) ? `${item.loc.join('.')}: ` : '';
          return `${location}${item.msg || 'Invalid upload request'}`;
        }).join('; ')
      : typeof detail === 'string' && detail.trim()
        ? detail
        : `Upload failed (${res.status} ${res.statusText || 'server error'}).`;
    throw new Error(message);
  }
  return res.json();
}

export async function deleteAdminDocumentApi(subjectCode, filename) {
  const res = await fetch(`${API_BASE}/admin/syllabus/${subjectCode}/documents/${encodeURIComponent(filename)}`, {
    method: 'DELETE',
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to delete document' }));
    throw new Error(err.detail || 'Failed to delete document');
  }
  return res.json();
}

export async function rebuildAdminRagIndexApi(subjectCode = 'ALL') {
  const res = await fetch(`${API_BASE}/admin/rag/rebuild/${subjectCode}`, {
    method: 'POST',
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to rebuild index' }));
    throw new Error(err.detail || 'Failed to rebuild index');
  }
  return res.json();
}

export async function fetchAdminLoginsApi() {
  const res = await fetch(`${API_BASE}/admin/logins`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to fetch login history' }));
    throw new Error(err.detail || 'Access denied');
  }
  return res.json();
}

// --- Scenario-Based Coding Interview APIs ---

export async function getCodingQuestionsApi() {
  const res = await fetch(`${API_BASE}/coding/questions`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to fetch coding questions' }));
    throw new Error(err.detail || 'Failed to fetch coding questions');
  }
  return res.json();
}

export async function getCodingQuestionApi(questionId) {
  const res = await fetch(`${API_BASE}/coding/questions/${questionId}`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to fetch coding challenge' }));
    throw new Error(err.detail || 'Failed to fetch coding challenge');
  }
  return res.json();
}

export async function startCodingSessionApi(questionId) {
  const res = await fetch(`${API_BASE}/coding/questions/${questionId}/sessions`, {
    method: 'POST',
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to start coding session' }));
    throw new Error(err.detail || 'Failed to start coding session');
  }
  return res.json();
}

export async function getCodingSessionApi(sessionId) {
  const res = await fetch(`${API_BASE}/coding/sessions/${sessionId}`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to fetch coding session' }));
    throw new Error(err.detail || 'Failed to fetch coding session');
  }
  return res.json();
}

export async function saveCodingSessionApi(sessionId, payload) {
  const res = await fetch(`${API_BASE}/coding/sessions/${sessionId}`, {
    method: 'PATCH',
    headers: getAuthHeaders(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to save coding session' }));
    throw new Error(err.detail || 'Failed to save coding session');
  }
  return res.json();
}

export async function abandonCodingSessionApi(sessionId) {
  const res = await fetch(`${API_BASE}/coding/sessions/${sessionId}/abandon`, {
    method: 'POST',
    headers: getAuthHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to abandon coding session' }));
    throw new Error(err.detail || 'Failed to abandon coding session');
  }
  return res.json();
}

export async function runCodeApi(questionId, payload) {
  const res = await fetch(`${API_BASE}/coding/questions/${questionId}/run`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to run test cases' }));
    throw new Error(err.detail || 'Failed to run test cases');
  }
  return res.json();
}

export async function submitCodeApi(questionId, payload) {
  const res = await fetch(`${API_BASE}/coding/questions/${questionId}/submit`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to submit solution' }));
    throw new Error(err.detail || 'Failed to submit solution');
  }
  return res.json();
}

export async function getCodingSubmissionsApi() {
  const res = await fetch(`${API_BASE}/coding/submissions`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) return [];
  return res.json();
}

export async function getCodingStatsApi() {
  const res = await fetch(`${API_BASE}/coding/stats`, {
    headers: getAuthHeaders(),
  });
  if (!res.ok) return null;
  return res.json();
}
