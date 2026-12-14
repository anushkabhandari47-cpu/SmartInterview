export const INITIAL_VIDEO_CONTROLS = Object.freeze({
  cameraState: 'off',
  cameraError: '',
  microphoneEnabled: false,
  paused: false,
  exited: false,
});

export function videoControlsReducer(state, event) {
  switch (event.type) {
    case 'CAMERA_REQUEST':
      return { ...state, cameraState: 'loading', cameraError: '' };
    case 'CAMERA_READY':
      return { ...state, cameraState: 'on', cameraError: '' };
    case 'CAMERA_ERROR':
      return { ...state, cameraState: 'error', cameraError: event.message };
    case 'CAMERA_OFF':
      return { ...state, cameraState: 'off', cameraError: '' };
    case 'MICROPHONE_ON':
      return { ...state, microphoneEnabled: true };
    case 'MICROPHONE_OFF':
      return { ...state, microphoneEnabled: false };
    case 'PAUSE':
      return { ...state, paused: true };
    case 'RESUME':
      return { ...state, paused: false };
    case 'EXIT':
      return { ...state, paused: true, microphoneEnabled: false, exited: true };
    default:
      return state;
  }
}

export async function requestCandidateCamera(mediaDevices = globalThis.navigator?.mediaDevices) {
  if (!mediaDevices?.getUserMedia) {
    const error = new Error('Camera access is not supported by this browser.');
    error.name = 'NotSupportedError';
    throw error;
  }
  try {
    return await mediaDevices.getUserMedia({
      video: {
        width: { ideal: 1280 },
        height: { ideal: 720 },
        frameRate: { ideal: 30 },
        facingMode: 'user',
      },
      audio: false,
    });
  } catch (err) {
    if (err?.name === 'OverconstrainedError' || err?.name === 'ConstraintNotSatisfiedError') {
      return mediaDevices.getUserMedia({ video: true, audio: false });
    }
    throw err;
  }
}

export function cameraErrorMessage(error) {
  if (error?.name === 'NotAllowedError' || error?.name === 'PermissionDeniedError' || error?.name === 'SecurityError') {
    return 'Camera permission was denied. Allow camera access in your browser settings, then retry. Voice-only interviewing remains available.';
  }
  if (error?.name === 'NotFoundError' || error?.name === 'DevicesNotFoundError') {
    return 'No camera was found. Connect a camera or continue voice-only.';
  }
  if (error?.name === 'NotReadableError' || error?.name === 'TrackStartError' || error?.name === 'AbortError') {
    return 'The camera is unavailable or being used by another app. Close other camera apps and retry, or continue voice-only.';
  }
  if (error?.name === 'NotSupportedError') {
    return 'Camera access is unsupported here. Open the app on localhost or HTTPS, or continue voice-only.';
  }
  return 'Camera could not start. Check browser permissions and whether another app is using it, then retry or continue voice-only.';
}

export function releaseMediaStream(stream) {
  if (!stream) return;
  for (const track of stream.getTracks()) track.stop();
}