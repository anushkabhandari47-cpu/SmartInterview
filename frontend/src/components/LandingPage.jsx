import React, { useRef, useEffect, useState } from 'react';
import {
  Brain,
  Sparkles,
  Play,
  BookOpen,
  Gauge,
  Mic,
  Video,
  Code,
  TrendingUp,
  Target,
  CheckCircle2,
  ArrowRight,
  Menu,
  X,
  Database,
  Cpu,
  MessageSquare,
  Layers,
  ShieldCheck,
  Compass,
} from 'lucide-react';
import { useLandingPageAnimations } from './LandingPageAnimations';
import './LandingPage.css';

export default function LandingPage({ onGetStarted, onStartInterview }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  const navRef = useRef(null);
  const heroRef = useRef(null);
  const aboutRef = useRef(null);
  const featuresRef = useRef(null);
  const howItWorksRef = useRef(null);
  const benefitsRef = useRef(null);
  const prepRef = useRef(null);
  const finalCtaRef = useRef(null);
  const footerRef = useRef(null);

  const heroLabelRef = useRef(null);
  const heroHeadingRef = useRef(null);
  const heroSubRef = useRef(null);
  const heroBtnContainerRef = useRef(null);
  const heroVisualRef = useRef(null);

  useLandingPageAnimations([
    aboutRef,
    featuresRef,
    howItWorksRef,
    benefitsRef,
    prepRef,
    finalCtaRef,
    footerRef,
  ]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 16);
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    const textEls = [navRef, heroRef, heroLabelRef, heroHeadingRef, heroSubRef, heroBtnContainerRef];

    if (prefersReduced && prefersReduced.matches) {
      if (navRef.current) {
        navRef.current.classList.remove('nav-hidden');
        navRef.current.classList.add('nav-visible');
      }
      if (heroLabelRef.current) {
        heroLabelRef.current.classList.remove('label-hidden');
        heroLabelRef.current.classList.add('label-visible');
      }
      [heroRef, heroHeadingRef, heroSubRef, heroBtnContainerRef].forEach((r) => {
        if (r?.current) {
          r.current.classList.remove('reveal-hidden', 'opacity-0');
          r.current.classList.add('reveal-visible');
        }
      });
      if (heroVisualRef.current) {
        heroVisualRef.current.classList.remove('hero-visual-hidden', 'opacity-0');
        heroVisualRef.current.classList.add('hero-visual-visible');
      }
      return undefined;
    }

    const navTimer = setTimeout(() => {
      if (navRef.current) {
        navRef.current.classList.remove('nav-hidden');
        navRef.current.classList.add('nav-visible');
      }
    }, 60);

    const labelTimer = setTimeout(() => {
      if (heroLabelRef.current) {
        heroLabelRef.current.classList.remove('label-hidden');
        heroLabelRef.current.classList.add('label-visible');
      }
    }, 200);

    const delays = [100, 340, 520, 680];
    const heroTextEls = [heroRef, heroHeadingRef, heroSubRef, heroBtnContainerRef];
    const timers = heroTextEls.map((ref, idx) =>
      setTimeout(() => {
        if (ref.current) {
          ref.current.classList.remove('reveal-hidden', 'opacity-0');
          ref.current.classList.add('reveal-visible');
        }
      }, delays[idx]),
    );

    const visualTimer = setTimeout(() => {
      if (heroVisualRef.current) {
        heroVisualRef.current.classList.remove('hero-visual-hidden', 'opacity-0');
        heroVisualRef.current.classList.add('hero-visual-visible');
      }
    }, 760);

    return () => {
      clearTimeout(navTimer);
      clearTimeout(labelTimer);
      timers.forEach((t) => clearTimeout(t));
      clearTimeout(visualTimer);
    };
  }, []);

  const scrollToSection = (e, id) => {
    e.preventDefault();
    setMobileMenuOpen(false);
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  const navLinks = [
    { label: 'Home', id: 'home' },
    { label: 'About', id: 'about' },
    { label: 'Features', id: 'features' },
    { label: 'How It Works', id: 'how-it-works' },
    { label: 'Benefits', id: 'benefits' },
  ];

  const features = [
    {
      icon: Sparkles,
      title: 'Adaptive AI Interviews',
      description:
        'Questions and difficulty dynamically adjust to your responses, ensuring every session challenges you at the right level.',
      bg: 'bg-[#E9E3F4]',
      iconBg: 'bg-[#C9BDE5]',
    },
    {
      icon: BookOpen,
      title: 'Intelligent Answer Evaluation',
      description:
        'Receive detailed assessments of technical correctness, logical reasoning, and overall answer structure.',
      bg: 'bg-[#B8D8C2]/55',
      iconBg: 'bg-[#B8D8C2]',
    },
    {
      icon: Mic,
      title: 'Voice-Based Interviews',
      description:
        'Practice speaking your answers aloud in a realistic conversational format with spoken AI interviewer prompts.',
      bg: 'bg-[#E8D8C8]/75',
      iconBg: 'bg-[#E8D8C8]',
    },
    {
      icon: Video,
      title: 'Webcam Interview Practice',
      description:
        'Build composure and presence by practicing in a simulated video-interview environment with live camera preview.',
      bg: 'bg-[#C9BDE5]/35',
      iconBg: 'bg-[#C9BDE5]',
    },
    {
      icon: Code,
      title: 'Coding Assessments',
      description:
        'Tackle programming challenges and algorithmic problems with structured evaluation of your code and logic.',
      bg: 'bg-[#B8D8C2]/55',
      iconBg: 'bg-[#91AD89]/40',
    },
    {
      icon: Gauge,
      title: 'Personalized Progress Tracking',
      description:
        'Identify your strengths, spot recurring weak topics, and follow clear recommendations to improve over time.',
      bg: 'bg-[#E8D8C8]/75',
      iconBg: 'bg-[#E8D8C8]',
    },
  ];

  const steps = [
    {
      number: '01',
      icon: Compass,
      title: 'Select Your Target Role',
      description: 'Choose your focus area, subject, or upload your resume to tailor the session.',
    },
    {
      number: '02',
      icon: Play,
      title: 'Start Your Personalized Interview',
      description: 'Engage in text, voice, webcam, or coding rounds guided by the AI interviewer.',
    },
    {
      number: '03',
      icon: CheckCircle2,
      title: 'Receive AI-Powered Evaluation',
      description: 'Get transparent feedback on accuracy, reasoning, and communication quality.',
    },
    {
      number: '04',
      icon: TrendingUp,
      title: 'Track Progress & Improve',
      description: 'Review your performance history and focus on areas that need reinforcement.',
    },
  ];

  const benefits = [
    {
      title: 'Personalized Interview Experiences',
      description: 'Sessions tailored to your background, resume, and chosen technical subjects.',
    },
    {
      title: 'Adaptive Question Difficulty',
      description: 'Questions scale naturally based on how well you handle each concept.',
    },
    {
      title: 'Continuous Assessment',
      description: 'Consistent, structured feedback after every answer rather than vague impressions.',
    },
    {
      title: 'Realistic Voice & Webcam Practice',
      description: 'Simulate real-world interview conditions to reduce nerves and improve delivery.',
    },
    {
      title: 'Targeted Improvement Recommendations',
      description: 'Clear guidance on which concepts and skills to revisit next.',
    },
    {
      title: 'Confidence Through Repeated Practice',
      description: 'Build lasting readiness by practicing as often as you need in a supportive space.',
    },
  ];

  const prepAreas = [
    {
      icon: Database,
      title: 'DBMS',
      description: 'Normalization, SQL queries, indexing, transactions, and database design.',
      accent: 'bg-[#E9E3F4]',
    },
    {
      icon: Code,
      title: 'Python',
      description: 'Core syntax, data structures, OOP, comprehensions, and problem-solving.',
      accent: 'bg-[#B8D8C2]/60',
    },
    {
      icon: Cpu,
      title: 'Artificial Intelligence',
      description: 'Machine learning fundamentals, search, neural networks, and reasoning.',
      accent: 'bg-[#E8D8C8]/75',
    },
    {
      icon: Layers,
      title: 'Coding & Problem-Solving',
      description: 'Algorithms, complexity analysis, edge cases, and clean implementation.',
      accent: 'bg-[#C9BDE5]/45',
    },
    {
      icon: BookOpen,
      title: 'Technical Concepts',
      description: 'Computer networks, operating systems, system design, and core CS theory.',
      accent: 'bg-[#B8D8C2]/60',
    },
    {
      icon: MessageSquare,
      title: 'Communication & Reasoning',
      description: 'Structured explanations, clarity under pressure, and articulating trade-offs.',
      accent: 'bg-[#E8D8C8]/75',
    },
  ];

  return (
    <div className="min-h-screen bg-[#F8FAF5] text-[#35483D] flex flex-col scroll-smooth overflow-x-hidden">
      {/* Navigation */}
      <header
        className={`sticky top-0 z-50 transition-all duration-300 ${
          scrolled
            ? 'bg-[#F8FAF5]/95 backdrop-blur-md shadow-md border-b border-[#91AD89]/35'
            : 'bg-[#F8FAF5]/85 backdrop-blur-sm border-b border-[#91AD89]/20'
        }`}
      >
        <nav
          ref={navRef}
          className="max-w-7xl mx-auto px-6 lg:px-10 py-4 flex items-center justify-between nav-hidden"
        >
          <a
            href="#home"
            onClick={(e) => scrollToSection(e, 'home')}
            className="flex items-center space-x-2.5 group"
          >
            <div className="w-10 h-10 rounded-xl bg-[#405448] flex items-center justify-center shadow-sm group-hover:scale-105 transition-transform">
              <Brain className="w-6 h-6 text-[#F8FAF5]" />
            </div>
            <span className="font-bold text-[#405448] text-xl tracking-tight">SmartInterview</span>
          </a>

          {/* Desktop Links */}
          <div className="hidden md:flex items-center space-x-8">
            {navLinks.map((link) => (
              <a
                key={link.id}
                href={`#${link.id}`}
                onClick={(e) => scrollToSection(e, link.id)}
                className="text-sm font-medium text-[#35483D] hover:text-[#405448] transition-colors relative py-1 after:content-[''] after:absolute after:bottom-0 after:left-0 after:w-0 after:h-0.5 after:bg-[#91AD89] hover:after:w-full after:transition-all"
              >
                {link.label}
              </a>
            ))}
          </div>

          <div className="hidden md:flex items-center space-x-3">
            <button
              onClick={(e) => scrollToSection(e, 'how-it-works')}
              className="px-4 py-2 text-sm font-semibold text-[#405448] bg-[#E8D8C8] hover:bg-[#E8D8C8]/80 rounded-xl transition-all shadow-sm"
            >
              Explore How It Works
            </button>
            <button
              onClick={onGetStarted}
              className="px-5 py-2 text-sm font-semibold text-[#F8FAF5] bg-[#405448] hover:bg-[#35483D] rounded-xl transition-all shadow-sm"
            >
              Get Started
            </button>
          </div>

          {/* Mobile Menu Toggle */}
          <button
            type="button"
            aria-label="Toggle navigation menu"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            className="md:hidden p-2 rounded-xl text-[#405448] hover:bg-[#E8D8C8]/50 transition-colors"
          >
            {mobileMenuOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
          </button>
        </nav>

        {/* Mobile Dropdown */}
        {mobileMenuOpen && (
          <div className="md:hidden bg-[#F8FAF5] border-t border-[#91AD89]/25 px-6 py-4 space-y-3 shadow-md">
            {navLinks.map((link) => (
              <a
                key={link.id}
                href={`#${link.id}`}
                onClick={(e) => scrollToSection(e, link.id)}
                className="block py-2 text-sm font-medium text-[#35483D] hover:text-[#405448]"
              >
                {link.label}
              </a>
            ))}
            <div className="pt-3 border-t border-[#91AD89]/20 flex flex-col space-y-2">
              <button
                onClick={(e) => scrollToSection(e, 'how-it-works')}
                className="w-full py-2.5 text-sm font-semibold text-[#405448] bg-[#E8D8C8] rounded-xl"
              >
                Explore How It Works
              </button>
              <button
                onClick={() => {
                  setMobileMenuOpen(false);
                  onGetStarted();
                }}
                className="w-full py-2.5 text-sm font-semibold text-[#F8FAF5] bg-[#405448] rounded-xl"
              >
                Get Started
              </button>
            </div>
          </div>
        )}
      </header>

      {/* Hero Section */}
      <section
        id="home"
        ref={heroRef}
        className="relative py-16 lg:py-24 px-6 lg:px-10 overflow-hidden reveal-hidden"
      >
        {/* Decorative floating shapes */}
        <div className="pointer-events-none absolute -top-16 -left-16 w-72 h-72 rounded-full bg-[#C9BDE5]/40 blur-3xl float-slow" />
        <div
          className="pointer-events-none absolute top-24 -right-20 w-80 h-80 rounded-full bg-[#B8D8C2]/50 blur-3xl float-slow"
          style={{ animationDelay: '2s' }}
        />
        <div
          className="pointer-events-none absolute bottom-0 left-1/3 w-64 h-64 rounded-full bg-[#E8D8C8]/50 blur-3xl float-slow"
          style={{ animationDelay: '4s' }}
        />

        <div className="max-w-7xl mx-auto grid lg:grid-cols-2 gap-12 lg:gap-16 items-center relative z-10">
          {/* Hero Text */}
          <div>
            <div
              ref={heroLabelRef}
              className="inline-flex items-center space-x-2 px-4 py-1.5 rounded-full bg-[#E9E3F4] border border-[#C9BDE5] text-[#405448] text-xs font-semibold tracking-wide uppercase mb-6 label-hidden"
            >
              <Sparkles className="w-3.5 h-3.5 text-[#405448]" />
              <span>AI-Powered Interview Preparation Platform</span>
            </div>

            <h1
              ref={heroHeadingRef}
              className="text-4xl sm:text-5xl lg:text-6xl font-extrabold text-[#405448] leading-tight mb-6 reveal-hidden"
            >
              Master Every Interview with Adaptive AI Guidance
            </h1>

            <p
              ref={heroSubRef}
              className="text-lg text-[#35483D]/90 leading-relaxed mb-8 max-w-xl reveal-hidden"
            >
              SmartInterview combines adaptive questioning, voice and webcam practice, coding
              assessments, and intelligent answer evaluation to help you build real technical
              confidence.
            </p>

            <div
              ref={heroBtnContainerRef}
              className="flex flex-wrap items-center gap-4 reveal-hidden"
            >
              <button
                onClick={onGetStarted}
                className="landing-btn inline-flex items-center space-x-2 px-7 py-3.5 bg-[#405448] hover:bg-[#35483D] text-[#F8FAF5] font-semibold rounded-2xl shadow-md hover:shadow-lg"
              >
                <span>Get Started</span>
                <ArrowRight className="w-4 h-4" />
              </button>
              <button
                onClick={(e) => scrollToSection(e, 'how-it-works')}
                className="landing-btn inline-flex items-center space-x-2 px-7 py-3.5 bg-[#E8D8C8] hover:bg-[#91AD89]/40 text-[#405448] font-semibold rounded-2xl shadow-sm hover:shadow-md border border-[#91AD89]/30"
              >
                <Compass className="w-4 h-4" />
                <span>Explore How It Works</span>
              </button>
            </div>
          </div>

          {/* Hero Visual: AI Interview Session Mockup */}
          <div ref={heroVisualRef} className="hero-visual-hidden">
            <div className="bg-white/90 backdrop-blur-md rounded-3xl shadow-xl border border-[#91AD89]/30 p-6 sm:p-8 space-y-5">
              {/* Top bar */}
              <div className="flex items-center justify-between border-b border-[#91AD89]/20 pb-4">
                <div className="flex items-center space-x-3">
                  <div className="w-10 h-10 rounded-xl bg-[#E9E3F4] flex items-center justify-center">
                    <Brain className="w-5 h-5 text-[#405448]" />
                  </div>
                  <div>
                    <p className="text-sm font-bold text-[#405448]">AI Technical Interviewer</p>
                    <p className="text-xs text-[#35483D]/70">Adaptive Mode · Conceptual &amp; Coding</p>
                  </div>
                </div>
                <span className="px-3 py-1 rounded-full text-xs font-semibold bg-[#B8D8C2] text-[#35483D]">
                  Live Session
                </span>
              </div>

              {/* Question Panel */}
              <div className="bg-[#F8FAF5] rounded-2xl p-5 border border-[#91AD89]/25">
                <p className="text-xs font-semibold uppercase tracking-wider text-[#91AD89] mb-2">
                  Current Prompt
                </p>
                <p className="text-sm sm:text-base font-medium text-[#405448] leading-relaxed">
                  &ldquo;How does indexing improve query performance in a relational database, and
                  what trade-offs should you consider when adding indexes?&rdquo;
                </p>
              </div>

              {/* Candidate & Evaluation Preview */}
              <div className="grid sm:grid-cols-2 gap-4">
                <div className="rounded-2xl bg-[#E9E3F4]/70 p-4 border border-[#C9BDE5]/50">
                  <div className="flex items-center space-x-2 mb-2">
                    <Video className="w-4 h-4 text-[#405448]" />
                    <span className="text-xs font-bold text-[#405448]">Candidate Preview</span>
                  </div>
                  <p className="text-xs text-[#35483D]/85 leading-relaxed">
                    Voice &amp; webcam practice active. Speak naturally or type your structured
                    explanation.
                  </p>
                </div>

                <div className="rounded-2xl bg-[#B8D8C2]/55 p-4 border border-[#91AD89]/40">
                  <div className="flex items-center space-x-2 mb-2">
                    <Gauge className="w-4 h-4 text-[#405448]" />
                    <span className="text-xs font-bold text-[#405448]">AI Evaluation</span>
                  </div>
                  <p className="text-xs text-[#35483D]/85 leading-relaxed">
                    Evaluates correctness, reasoning depth, and clarity with actionable feedback.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* About SmartInterview */}
      <section
        id="about"
        ref={aboutRef}
        className="py-20 px-6 lg:px-10 bg-[#E9E3F4]/55 border-y border-[#C9BDE5]/40 reveal-hidden"
      >
        <div className="max-w-7xl mx-auto grid lg:grid-cols-2 gap-12 items-center">
          {/* Illustration / Visual Card */}
          <div className="bg-[#F8FAF5] rounded-3xl p-8 shadow-md border border-[#C9BDE5]/60 space-y-5">
            <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-[#B8D8C2]/70 text-xs font-semibold text-[#405448]">
              <Target className="w-3.5 h-3.5" />
              <span>Why Traditional Prep Falls Short</span>
            </div>
            <h3 className="text-2xl font-bold text-[#405448]">
              Move Beyond Static Question Lists
            </h3>
            <p className="text-sm sm:text-base text-[#35483D]/85 leading-relaxed">
              Reading static Q&amp;A sheets rarely prepares you for follow-up questions, time
              pressure, or explaining your reasoning out loud. SmartInterview bridges that gap by
              simulating an interactive, responsive interview environment.
            </p>
            <div className="grid sm:grid-cols-2 gap-4 pt-2">
              <div className="p-4 rounded-2xl bg-[#E8D8C8]/60">
                <p className="text-sm font-bold text-[#405448] mb-1">Technical Depth</p>
                <p className="text-xs text-[#35483D]/80">
                  Test your understanding of core concepts, not just memorized definitions.
                </p>
              </div>
              <div className="p-4 rounded-2xl bg-[#B8D8C2]/50">
                <p className="text-sm font-bold text-[#405448] mb-1">Clear Communication</p>
                <p className="text-xs text-[#35483D]/80">
                  Practice articulating your thought process clearly and concisely.
                </p>
              </div>
            </div>
          </div>

          {/* About Text */}
          <div className="space-y-6">
            <span className="inline-block px-3.5 py-1 rounded-full bg-[#C9BDE5]/60 text-[#405448] text-xs font-semibold uppercase tracking-wider">
              About SmartInterview
            </span>
            <h2 className="text-3xl sm:text-4xl font-bold text-[#405448] leading-tight">
              Personalized AI Practice Built for Real Growth
            </h2>
            <p className="text-base text-[#35483D]/90 leading-relaxed">
              SmartInterview is an AI-powered interview preparation platform designed to help
              candidates practice technical, coding, and communication skills in one cohesive
              workspace.
            </p>
            <p className="text-base text-[#35483D]/90 leading-relaxed">
              By analyzing your answers in real time, the platform adapts question difficulty,
              highlights gaps in your reasoning, and guides you toward stronger, more structured
              responses.
            </p>
            <ul className="space-y-3 pt-2">
              {[
                'Tailors interviews to your chosen subjects or uploaded resume',
                'Evaluates both technical accuracy and explanation quality',
                'Supports text, voice, webcam, and coding practice modes',
              ].map((item) => (
                <li key={item} className="flex items-start space-x-3">
                  <CheckCircle2 className="w-5 h-5 text-[#405448] mt-0.5 flex-shrink-0" />
                  <span className="text-sm sm:text-base text-[#35483D]">{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section id="features" ref={featuresRef} className="py-20 px-6 lg:px-10 bg-[#F8FAF5] reveal-hidden">
        <div className="max-w-7xl mx-auto">
          <div className="text-center max-w-2xl mx-auto mb-14">
            <span className="inline-block px-3.5 py-1 rounded-full bg-[#B8D8C2]/70 text-[#405448] text-xs font-semibold uppercase tracking-wider mb-3">
              Platform Features
            </span>
            <h2 className="text-3xl sm:text-4xl font-bold text-[#405448] mb-4">
              Everything You Need to Prepare Effectively
            </h2>
            <p className="text-base text-[#35483D]/85">
              Comprehensive tools designed to strengthen your technical knowledge, coding fluency,
              and interview presence.
            </p>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-7">
            {features.map((feature) => {
              const Icon = feature.icon;
              return (
                <div
                  key={feature.title}
                  data-card
                  className={`${feature.bg} rounded-3xl p-7 border border-[#91AD89]/25 shadow-sm landing-card-hover reveal-hidden`}
                >
                  <div
                    className={`w-12 h-12 rounded-2xl ${feature.iconBg} flex items-center justify-center mb-5 shadow-sm`}
                  >
                    <Icon className="w-6 h-6 text-[#405448]" />
                  </div>
                  <h3 className="text-xl font-bold text-[#405448] mb-2.5">{feature.title}</h3>
                  <p className="text-sm text-[#35483D]/90 leading-relaxed">{feature.description}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* How It Works Section */}
      <section
        id="how-it-works"
        ref={howItWorksRef}
        className="py-20 px-6 lg:px-10 bg-[#E8D8C8]/45 border-y border-[#91AD89]/20 reveal-hidden"
      >
        <div className="max-w-7xl mx-auto">
          <div className="text-center max-w-2xl mx-auto mb-14">
            <span className="inline-block px-3.5 py-1 rounded-full bg-[#F8FAF5] text-[#405448] text-xs font-semibold uppercase tracking-wider mb-3 border border-[#91AD89]/30">
              How It Works
            </span>
            <h2 className="text-3xl sm:text-4xl font-bold text-[#405448] mb-4">
              Four Simple Steps to Interview Readiness
            </h2>
            <p className="text-base text-[#35483D]/85">
              A clear, structured workflow from choosing your focus area to tracking your growth.
            </p>
          </div>

          <div className="relative grid sm:grid-cols-2 lg:grid-cols-4 gap-8">
            {/* Connecting line on desktop */}
            <div className="hidden lg:block absolute top-12 left-[12%] right-[12%] h-0.5 bg-[#91AD89]/45 z-0" />

            {steps.map((step) => {
              const Icon = step.icon;
              return (
                <div
                  key={step.number}
                  data-step
                  className="relative z-10 bg-[#F8FAF5] rounded-3xl p-6 border border-[#91AD89]/30 shadow-sm landing-card-hover reveal-hidden"
                >
                  <div className="flex items-center justify-between mb-5">
                    <div className="w-12 h-12 rounded-2xl bg-[#405448] text-[#F8FAF5] flex items-center justify-center shadow-sm">
                      <Icon className="w-5 h-5" />
                    </div>
                    <span className="text-2xl font-extrabold text-[#91AD89]">{step.number}</span>
                  </div>
                  <h3 className="text-lg font-bold text-[#405448] mb-2">{step.title}</h3>
                  <p className="text-sm text-[#35483D]/85 leading-relaxed">{step.description}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Why Choose SmartInterview (Benefits) */}
      <section id="benefits" ref={benefitsRef} className="py-20 px-6 lg:px-10 bg-[#F8FAF5] reveal-hidden">
        <div className="max-w-7xl mx-auto">
          <div className="text-center max-w-2xl mx-auto mb-14">
            <span className="inline-block px-3.5 py-1 rounded-full bg-[#E9E3F4] text-[#405448] text-xs font-semibold uppercase tracking-wider mb-3">
              Why Choose SmartInterview
            </span>
            <h2 className="text-3xl sm:text-4xl font-bold text-[#405448] mb-4">
              Built to Build Real Confidence
            </h2>
            <p className="text-base text-[#35483D]/85">
              Every detail of the platform is focused on helping you practice smarter and perform
              better when it counts.
            </p>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            {benefits.map((benefit) => (
              <div
                key={benefit.title}
                data-card
                className="bg-white rounded-2xl p-6 border border-[#91AD89]/25 shadow-sm landing-card-hover reveal-hidden"
              >
                <div className="flex items-start space-x-3">
                  <div className="w-8 h-8 rounded-xl bg-[#B8D8C2] flex items-center justify-center flex-shrink-0 mt-0.5">
                    <ShieldCheck className="w-4 h-4 text-[#405448]" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-[#405448] mb-1.5">{benefit.title}</h3>
                    <p className="text-sm text-[#35483D]/85 leading-relaxed">
                      {benefit.description}
                    </p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Interview Preparation Areas */}
      <section
        id="preparation"
        ref={prepRef}
        className="py-20 px-6 lg:px-10 bg-[#B8D8C2]/35 border-t border-[#91AD89]/25 reveal-hidden"
      >
        <div className="max-w-7xl mx-auto">
          <div className="text-center max-w-2xl mx-auto mb-14">
            <span className="inline-block px-3.5 py-1 rounded-full bg-[#F8FAF5] text-[#405448] text-xs font-semibold uppercase tracking-wider mb-3 border border-[#91AD89]/30">
              Interview Preparation
            </span>
            <h2 className="text-3xl sm:text-4xl font-bold text-[#405448] mb-4">
              Key Areas You Can Practice
            </h2>
            <p className="text-base text-[#35483D]/85">
              Focused preparation across core computer science subjects, coding, and communication.
            </p>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {prepAreas.map((area) => {
              const Icon = area.icon;
              return (
                <div
                  key={area.title}
                  data-card
                  className={`${area.accent} rounded-3xl p-6 border border-[#91AD89]/25 shadow-sm landing-card-hover reveal-hidden`}
                >
                  <div className="flex items-center space-x-3 mb-3">
                    <div className="w-10 h-10 rounded-xl bg-[#F8FAF5] flex items-center justify-center shadow-sm">
                      <Icon className="w-5 h-5 text-[#405448]" />
                    </div>
                    <h3 className="text-lg font-bold text-[#405448]">{area.title}</h3>
                  </div>
                  <p className="text-sm text-[#35483D]/90 leading-relaxed">{area.description}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section ref={finalCtaRef} className="py-20 px-6 lg:px-10 bg-[#F8FAF5] reveal-hidden">
        <div className="max-w-4xl mx-auto bg-[#405448] rounded-3xl p-10 sm:p-14 text-center text-[#F8FAF5] shadow-xl relative overflow-hidden">
          <div className="pointer-events-none absolute -top-12 -right-12 w-48 h-48 rounded-full bg-[#91AD89]/25 blur-2xl" />
          <div className="pointer-events-none absolute -bottom-12 -left-12 w-48 h-48 rounded-full bg-[#C9BDE5]/20 blur-2xl" />

          <h2 className="text-3xl sm:text-4xl font-bold mb-4 relative z-10">
            Ready to Practice Smarter?
          </h2>
          <p className="text-base sm:text-lg text-[#F8FAF5]/85 max-w-2xl mx-auto mb-8 relative z-10">
            Create your account or jump straight into an AI-guided mock interview to start building
            confidence today.
          </p>
          <div className="flex flex-wrap justify-center gap-4 relative z-10">
            <button
              onClick={onGetStarted}
              className="px-7 py-3.5 bg-[#F8FAF5] text-[#405448] hover:bg-[#E8D8C8] font-semibold rounded-2xl shadow-md transition-all"
            >
              Get Started
            </button>
            <button
              onClick={(e) => scrollToSection(e, 'how-it-works')}
              className="px-7 py-3.5 bg-[#91AD89] text-[#F8FAF5] hover:bg-[#91AD89]/85 font-semibold rounded-2xl shadow-md transition-all"
            >
              Explore How It Works
            </button>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer
        ref={footerRef}
        className="bg-[#E9E3F4]/60 border-t border-[#C9BDE5]/50 py-12 px-6 lg:px-10 reveal-hidden"
      >
        <div className="max-w-7xl mx-auto grid sm:grid-cols-2 lg:grid-cols-4 gap-8 pb-8 border-b border-[#91AD89]/25">
          <div className="space-y-3">
            <div className="flex items-center space-x-2">
              <div className="w-8 h-8 rounded-lg bg-[#405448] flex items-center justify-center">
                <Brain className="w-5 h-5 text-[#F8FAF5]" />
              </div>
              <span className="font-bold text-[#405448] text-lg">SmartInterview</span>
            </div>
            <p className="text-sm text-[#35483D]/80 leading-relaxed">
              Adaptive AI interview preparation for technical, coding, and communication mastery.
            </p>
          </div>

          <div>
            <h4 className="font-bold text-[#405448] text-sm mb-3">Navigation</h4>
            <ul className="space-y-2 text-sm text-[#35483D]/85">
              {navLinks.map((link) => (
                <li key={link.id}>
                  <a
                    href={`#${link.id}`}
                    onClick={(e) => scrollToSection(e, link.id)}
                    className="hover:text-[#405448] transition-colors"
                  >
                    {link.label}
                  </a>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h4 className="font-bold text-[#405448] text-sm mb-3">Practice Modes</h4>
            <ul className="space-y-2 text-sm text-[#35483D]/85">
              <li>Adaptive Text Interviews</li>
              <li>Voice-Based Interviews</li>
              <li>Webcam Practice</li>
              <li>Coding Assessments</li>
            </ul>
          </div>

          <div>
            <h4 className="font-bold text-[#405448] text-sm mb-3">Get Started</h4>
            <div className="flex flex-col space-y-2.5">
              <button
                onClick={onGetStarted}
                className="px-4 py-2 text-sm font-semibold text-[#F8FAF5] bg-[#405448] hover:bg-[#35483D] rounded-xl transition-colors text-center"
              >
                Create Account
              </button>
              <button
                onClick={(e) => scrollToSection(e, 'how-it-works')}
                className="px-4 py-2 text-sm font-semibold text-[#405448] bg-[#E8D8C8] hover:bg-[#E8D8C8]/80 rounded-xl transition-colors text-center"
              >
                Explore How It Works
              </button>
            </div>
          </div>
        </div>

        <div className="max-w-7xl mx-auto pt-6 text-center text-sm text-[#35483D]/80">
          &copy; {new Date().getFullYear()} SmartInterview. All rights reserved.
        </div>
      </footer>
    </div>
  );
}
