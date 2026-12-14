import { useEffect } from 'react';

/**
 * Reuses the LandingPage.css hero entrance style (reveal-hidden -> reveal-visible)
 * immediately on every application tab change (Dashboard, Resume, History,
 * Mastery, Interview, Coding Interview, Profile, Settings, Admin tabs),
 * using double-rAF + CSS transitionDelay for zero-flicker, fluid entrances.
 * Login, Register, OTP, and LandingPage are excluded (rendered outside <main>).
 */
export function useAppPageAnimations(containerRef, activeTab) {
  useEffect(() => {
    if (!containerRef?.current || activeTab === 'landing') {
      return undefined;
    }

    const root = containerRef.current;
    const blocks = Array.from(
      root.querySelectorAll(':scope > div, :scope > section, [data-animate-section]'),
    );
    const cards = Array.from(
      root.querySelectorAll('.grid > div, [data-animate-card], table'),
    );
    const allTargets = Array.from(new Set([...blocks, ...cards]));

    if (allTargets.length === 0) return undefined;

    const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (prefersReduced && prefersReduced.matches) {
      allTargets.forEach((el) => {
        el.classList.remove('reveal-hidden');
        el.classList.add('reveal-visible');
        el.style.transitionDelay = '';
      });
      return undefined;
    }

    // 1. Set initial hidden state synchronously
    allTargets.forEach((el) => {
      el.classList.remove('reveal-visible');
      el.classList.add('reveal-hidden');
      el.style.transitionDelay = '';
    });

    // 2. Double-rAF ensures browser paints hidden state before transitioning
    let raf2 = 0;
    const raf1 = requestAnimationFrame(() => {
      raf2 = requestAnimationFrame(() => {
        blocks.forEach((el, idx) => {
          el.style.transitionDelay = `${idx * 90}ms`;
          el.classList.remove('reveal-hidden');
          el.classList.add('reveal-visible');
        });
        cards.forEach((el, idx) => {
          el.style.transitionDelay = `${140 + Math.min(idx * 85, 425)}ms`;
          el.classList.remove('reveal-hidden');
          el.classList.add('reveal-visible');
        });
      });
    });

    return () => {
      cancelAnimationFrame(raf1);
      cancelAnimationFrame(raf2);
    };
  }, [containerRef, activeTab]);
}
