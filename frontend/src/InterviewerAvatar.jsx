import React from 'react';
import {
  Brain,
  Volume2,
  Mic,
  Sparkles,
  ShieldCheck,
} from 'lucide-react';

export default function InterviewerAvatar({
  state = 'idle', // 'idle' | 'speaking' | 'listening' | 'thinking'
  interviewerName = 'Ava',
  roleTitle = 'AI Interviewer',
  isOnline = true,
  thinkingMessage = 'Evaluating response with transparent rubric...',
}) {
  const isSpeaking = state === 'speaking';
  const isListening = state === 'listening';
  const isThinking = state === 'thinking';

  return (
    <div className="relative w-full h-full min-h-0 rounded-2xl overflow-hidden bg-[#E8D8C8]/40 border border-[#91AD89]/35 select-none flex items-center justify-center">
      <img
        src="/interviewer_scene.jpg"
        alt="Ava — AI Interviewer"
        className="w-full h-full object-cover object-[50%_18%] transition-all duration-500"
        onError={(e) => {
          e.target.style.display = 'none';
        }}
      />

      {/* Subtle bottom gradient only for legibility of compact label, keeping face completely unobstructed */}
      <div className="absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-[#35483D]/55 via-[#35483D]/15 to-transparent pointer-events-none" />

      {/* Top-Left: Compact Status Pill */}
      <div className="absolute top-3 left-3 z-10 flex items-center gap-2 pointer-events-none">
        <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-[#F8FAF5]/90 backdrop-blur-md border border-[#91AD89]/40 shadow-sm pointer-events-auto">
          <span className="relative flex h-2 w-2">
            {isOnline && (
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#91AD89] opacity-75" />
            )}
            <span
              className={`relative inline-flex rounded-full h-2 w-2 ${
                isSpeaking
                  ? 'bg-[#405448]'
                  : isListening
                  ? 'bg-[#91AD89]'
                  : isOnline
                  ? 'bg-[#91AD89]'
                  : 'bg-[#E8D8C8]'
              }`}
            />
          </span>
          <span className="text-[11px] font-semibold text-[#35483D] tracking-wide">
            {isSpeaking
              ? 'Speaking'
              : isListening
              ? 'Listening'
              : isThinking
              ? 'Evaluating'
              : 'Ready'}
          </span>
        </div>

        <div className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#F8FAF5]/85 backdrop-blur-md border border-[#C9BDE5]/60 text-[10px] font-medium text-[#35483D]">
          <ShieldCheck className="w-3 h-3 text-[#405448]" />
          <span>SmartInterview</span>
        </div>
      </div>

      {/* Bottom-Left: Compact "Ava — AI Interviewer" Label + Real-Time Activity Indicator */}
      <div className="absolute bottom-3 left-3 z-10 flex items-center gap-2.5 pointer-events-none">
        <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[#F8FAF5]/92 backdrop-blur-md border border-[#91AD89]/35 shadow-sm">
          <span className="text-xs font-bold text-[#35483D] tracking-tight">
            {interviewerName} — {roleTitle}
          </span>

          {isSpeaking && (
            <span className="inline-flex items-center gap-1.5 pl-2 border-l border-[#91AD89]/30 text-[11px] font-semibold text-[#405448]">
              <Volume2 className="w-3.5 h-3.5 text-[#405448] animate-pulse" />
              <span className="flex items-end gap-0.5 h-3">
                <span className="interview-wave-bar h-2" style={{ animationDelay: '0ms' }} />
                <span className="interview-wave-bar h-3" style={{ animationDelay: '150ms' }} />
                <span className="interview-wave-bar h-2" style={{ animationDelay: '300ms' }} />
              </span>
            </span>
          )}

          {isListening && (
            <span className="inline-flex items-center gap-1 pl-2 border-l border-[#91AD89]/30 text-[11px] font-semibold text-[#405448]">
              <Mic className="w-3.5 h-3.5 text-[#405448] animate-pulse" />
              <span>Listening</span>
            </span>
          )}

          {isThinking && (
            <span className="inline-flex items-center gap-1 pl-2 border-l border-[#C9BDE5]/60 text-[11px] font-semibold text-[#405448]">
              <Brain className="w-3.5 h-3.5 text-[#405448]" />
              <Sparkles className="w-3 h-3 text-[#91AD89] animate-spin" />
              <span className="hidden sm:inline truncate max-w-[180px]">{thinkingMessage}</span>
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
