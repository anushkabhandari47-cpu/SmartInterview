import test from 'node:test';
import assert from 'node:assert/strict';
import { INITIAL_INTERVIEW_ROOM_STATE, interviewRoomReducer } from './interviewRoomState.js';
import { createInterviewPresenceHandler } from './interviewPresence.js';

test('switching answer modes preserves the active session, question, draft, and timer', () => {
  const session = { id: 42, status: 'in_progress', answered_questions: 2 };
  const question = { interaction_id: 71, question_text: 'Explain transaction isolation.' };
  const evaluation = { overall_score: 64, transparent_rubric: { streak_decision: { decision: null } } };
  let state = {
    ...INITIAL_INTERVIEW_ROOM_STATE,
    session,
    currentQuestion: question,
    answerText: 'A shared draft in progress',
    timerSeconds: 93,
    evaluation,
    paused: false,
  };

  state = interviewRoomReducer(state, { type: 'SET_ANSWER_MODE', value: 'voice' });
  assert.equal(state.answerMode, 'voice');
  assert.equal(state.session, session);
  assert.equal(state.currentQuestion, question);
  assert.equal(state.answerText, 'A shared draft in progress');
  assert.equal(state.timerSeconds, 93);
  assert.equal(state.evaluation, evaluation);

  state = interviewRoomReducer(state, { type: 'SET_ANSWER_MODE', value: 'text' });
  assert.equal(state.answerMode, 'text');
  assert.equal(state.session, session);
  assert.equal(state.currentQuestion, question);
  assert.equal(state.answerText, 'A shared draft in progress');
  assert.equal(state.timerSeconds, 93);
  assert.equal(state.evaluation, evaluation);
});

test('shared timer continues while answer mode changes', () => {
  let state = { ...INITIAL_INTERVIEW_ROOM_STATE, timerSeconds: 8 };
  state = interviewRoomReducer(state, { type: 'SET_ANSWER_MODE', value: 'voice' });
  state = interviewRoomReducer(state, { type: 'TICK' });
  assert.equal(state.timerSeconds, 9);
});

test('interview presence notifications follow visibility changes once per transition', () => {
  const messages = [];
  const handleVisibility = createInterviewPresenceHandler(
    () => messages.push('left'),
    () => messages.push('returned'),
  );

  handleVisibility(false);
  handleVisibility({ type: "visibilitychange" });
  handleVisibility(true);
  handleVisibility(true);
  handleVisibility(false);
  handleVisibility(false);

  assert.deepEqual(messages, ['left', 'returned']);
});
