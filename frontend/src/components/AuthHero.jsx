import React from 'react';
import { Sparkles } from 'lucide-react';

export default function AuthHero() {
  return (
    <section className="auth-hero" aria-labelledby="auth-hero-title">
      <div className="auth-eyebrow">
        <Sparkles className="w-3.5 h-3.5" /> AI interview preparation
      </div>
      <h1 id="auth-hero-title">
        Interview ready,<br />
        <em>every time.</em>
      </h1>
      <p className="auth-hero-copy">
        Practice technical, coding and voice interviews with adaptive questions,
        clear feedback and a calm, guided experience built around your resume.
      </p>
      <div className="auth-proof" aria-label="SmartInterview benefits">
        <div className="auth-proof-item"><strong>Adaptive</strong><span>questions</span></div>
        <div className="auth-proof-item"><strong>Live</strong><span>AI feedback</span></div>
        <div className="auth-proof-item"><strong>Focused</strong><span>growth</span></div>
      </div>
    </section>
  );
}
