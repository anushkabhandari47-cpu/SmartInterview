export const INITIAL_INTERVIEW_ROOM_STATE = Object.freeze({
  session: null,
  currentQuestion: null,
  answerText: '',
  timerSeconds: 0,
  answerMode: 'text',
  evaluation: null,
  paused: false,
});

export function interviewRoomReducer(state, action) {
  switch (action.type) {
    case 'SET_SESSION':
      return { ...state, session: action.value };
    case 'SET_QUESTION':
      return { ...state, currentQuestion: action.value };
    case 'SET_ANSWER':
      return { ...state, answerText: action.value };
    case 'SET_TIMER':
      return { ...state, timerSeconds: action.value };
    case 'SET_EVALUATION':
      return { ...state, evaluation: action.value };
    case 'SET_PAUSED':
      return { ...state, paused: action.value };
    case 'TICK':
      return { ...state, timerSeconds: state.timerSeconds + 1 };
    case 'SET_ANSWER_MODE':
      if (!['text', 'voice'].includes(action.value)) return state;
      return { ...state, answerMode: action.value };
    case 'CLEAR':
      return INITIAL_INTERVIEW_ROOM_STATE;
    default:
      return state;
  }
}
