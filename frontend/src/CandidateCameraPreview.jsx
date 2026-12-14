import { useEffect, useReducer, useRef, useState } from 'react';
import { AlertCircle, Camera, CameraOff, RotateCcw } from 'lucide-react';
import {
  cameraErrorMessage,
  INITIAL_VIDEO_CONTROLS,
  releaseMediaStream,
  requestCandidateCamera,
  videoControlsReducer,
} from './videoMedia';

export default function CandidateCameraPreview({ active, completed = false }) {
  const [controls, dispatch] = useReducer(videoControlsReducer, INITIAL_VIDEO_CONTROLS);
  const [stream, setStream] = useState(null);
  const streamRef = useRef(null);
  const videoRef = useRef(null);
  const activeRef = useRef(true);

  useEffect(() => {
    activeRef.current = true;
    return () => {
      activeRef.current = false;
      releaseMediaStream(streamRef.current);
      streamRef.current = null;
    };
  }, []);

  useEffect(() => {
    activeRef.current = active && !completed;
    if ((!active || completed) && streamRef.current) {
      releaseMediaStream(streamRef.current);
      streamRef.current = null;
      setStream(null);
      dispatch({ type: 'CAMERA_OFF' });
    }
  }, [active, completed]);

  useEffect(() => {
    if (videoRef.current) videoRef.current.srcObject = stream;
  }, [stream]);

  async function toggleCamera() {
    if (controls.cameraState === 'on') {
      releaseMediaStream(streamRef.current);
      streamRef.current = null;
      setStream(null);
      dispatch({ type: 'CAMERA_OFF' });
      return;
    }
    if (!active || completed || controls.cameraState === 'loading') return;

    dispatch({ type: 'CAMERA_REQUEST' });
    try {
      const candidateStream = await requestCandidateCamera();
      if (!activeRef.current) {
        releaseMediaStream(candidateStream);
        return;
      }
      streamRef.current = candidateStream;
      const [videoTrack] = candidateStream.getVideoTracks();
      if (videoTrack) {
        videoTrack.onended = () => {
          streamRef.current = null;
          setStream(null);
          dispatch({ type: 'CAMERA_ERROR', message: 'Camera stopped. Retry access or continue without video.' });
        };
      }
      setStream(candidateStream);
      dispatch({ type: 'CAMERA_READY' });
    } catch (error) {
      dispatch({ type: 'CAMERA_ERROR', message: cameraErrorMessage(error) });
    }
  }

  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white" aria-label="Optional local camera preview">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Camera preview</h3>
          <p className="text-[11px] text-slate-500">Local only. Video is not recorded or uploaded.</p>
        </div>
        <button type="button" onClick={toggleCamera}
          disabled={!active || completed || controls.cameraState === 'loading'}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 disabled:opacity-50">
          {controls.cameraState === 'loading' ? <RotateCcw className="h-4 w-4 animate-spin" />
            : controls.cameraState === 'on' ? <CameraOff className="h-4 w-4" /> : <Camera className="h-4 w-4" />}
          {controls.cameraState === 'loading' ? 'Starting' : controls.cameraState === 'on' ? 'Turn off' : 'Turn on'}
        </button>
      </div>
      {stream ? (
        <video ref={videoRef} autoPlay muted playsInline
          className="aspect-video max-h-72 w-full bg-slate-950 object-cover"
          aria-label="Local candidate camera preview" />
      ) : (
        <div className="flex aspect-video max-h-72 flex-col items-center justify-center gap-2 bg-slate-50 text-center">
          <CameraOff className="h-7 w-7 text-slate-400" />
          <p className="text-xs text-slate-500">Camera is off</p>
          {controls.cameraState === 'loading' && <p className="text-xs text-sky-700">Requesting camera permission…</p>}
        </div>
      )}
      {controls.cameraError && (
        <p role="status" className="flex gap-2 border-t border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          <AlertCircle className="h-4 w-4 flex-shrink-0" />{controls.cameraError}
        </p>
      )}
    </section>
  );
}
