import test from 'node:test';
import assert from 'node:assert/strict';

import {
  INITIAL_VIDEO_CONTROLS,
  cameraErrorMessage,
  releaseMediaStream,
  requestCandidateCamera,
  videoControlsReducer,
} from './videoMedia.js';

test('camera permission is requested only through the explicit media helper and never for audio', async () => {
  let request;
  const stream = { getTracks: () => [] };
  const result = await requestCandidateCamera({
    getUserMedia: async (constraints) => {
      request = constraints;
      return stream;
    },
  });
  assert.equal(result, stream);
  assert.deepEqual(request, {
    video: {
      width: { ideal: 1280 },
      height: { ideal: 720 },
      frameRate: { ideal: 30 },
      facingMode: 'user',
    },
    audio: false,
  });
});

test('camera denial and missing devices produce voice-only recovery instructions', async () => {
  await assert.rejects(
    requestCandidateCamera({ getUserMedia: async () => { throw Object.assign(new Error(), { name: 'NotAllowedError' }); } }),
    { name: 'NotAllowedError' },
  );
  assert.match(cameraErrorMessage({ name: 'NotAllowedError' }), /Voice-only interviewing remains available/);
  assert.match(cameraErrorMessage({ name: 'NotFoundError' }), /No camera was found/);
  assert.match(cameraErrorMessage({ name: 'NotReadableError' }), /another app/);
});

test('camera-off, microphone, pause, resume, and exit controls transition explicitly', () => {
  let state = videoControlsReducer(INITIAL_VIDEO_CONTROLS, { type: 'CAMERA_REQUEST' });
  assert.equal(state.cameraState, 'loading');
  state = videoControlsReducer(state, { type: 'CAMERA_READY' });
  assert.equal(state.cameraState, 'on');
  state = videoControlsReducer(state, { type: 'CAMERA_OFF' });
  assert.equal(state.cameraState, 'off');
  state = videoControlsReducer(state, { type: 'MICROPHONE_ON' });
  assert.equal(state.microphoneEnabled, true);
  state = videoControlsReducer(state, { type: 'PAUSE' });
  assert.equal(state.paused, true);
  state = videoControlsReducer(state, { type: 'RESUME' });
  assert.equal(state.paused, false);
  state = videoControlsReducer(state, { type: 'EXIT' });
  assert.equal(state.exited, true);
  assert.equal(state.microphoneEnabled, false);
});

test('media stream tracks are all stopped on cleanup', () => {
  const stopped = [];
  releaseMediaStream({ getTracks: () => [{ stop: () => stopped.push('video') }, { stop: () => stopped.push('audio') }] });
  releaseMediaStream(null);
  assert.deepEqual(stopped, ['video', 'audio']);
});