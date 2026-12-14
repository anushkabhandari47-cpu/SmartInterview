import { useEffect } from 'react';

/**
 * Hook to add expressive scroll-triggered fade-in-up and staggered animations
 * to landing-page sections, headings, and cards using IntersectionObserver.
 * Respects prefers-reduced-motion and includes a safe fallback.
 */
export function useLandingPageAnimations(refs = []) {
  useEffect(() => {
    const validRefs = refs.filter((r) => r && r.current);
    if (validRefs.length === 0) return undefined;

    const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    const revealElement = (el) => {
      el.classList.remove('reveal-hidden', 'opacity-0');
      el.classList.add('reveal-visible');
    };

    if ((prefersReduced && prefersReduced.matches) || typeof IntersectionObserver === 'undefined') {
      validRefs.forEach((r) => {
        revealElement(r.current);
        const children = r.current.querySelectorAll('[data-card], [data-step]');
        children.forEach((child) => revealElement(child));
      });
      return undefined;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const el = entry.target;
            revealElement(el);

            const staggeredItems = el.querySelectorAll('[data-card], [data-step]');
            staggeredItems.forEach((item, i) => {
              item.style.transitionDelay = `${i * 150}ms`;
              revealElement(item);
            });

            observer.unobserve(el);
          }
        });
      },
      { threshold: 0.1, rootMargin: '0px 0px -50px 0px' },
    );

    validRefs.forEach((ref) => {
      observer.observe(ref.current);
    });

    return () => {
      observer.disconnect();
    };
  }, [refs]);
}
