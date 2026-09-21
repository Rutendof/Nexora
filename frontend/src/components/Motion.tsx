"use client";

import { useEffect, useRef, useState } from "react";

/**
 * Scroll-triggered entrance.
 *
 * Fires once and disconnects, so an element that has arrived stays arrived
 * instead of re-animating every time it passes the viewport edge.
 */
export function Reveal({
  children,
  delay = 0,
  className = "",
}: {
  children: React.ReactNode;
  delay?: number;
  className?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(false);

  useEffect(() => {
    const node = ref.current;

    if (!node || shown) {
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) {
          setShown(true);
          observer.disconnect();
        }
      },
      { threshold: 0.15, rootMargin: "0px 0px -40px 0px" }
    );

    observer.observe(node);

    return () => observer.disconnect();
  }, [shown]);

  return (
    <div
      ref={ref}
      data-shown={shown}
      className={`reveal ${className}`}
      style={delay ? { transitionDelay: `${delay}ms` } : undefined}
    >
      {children}
    </div>
  );
}

/**
 * Card wrapper whose highlight follows the pointer.
 *
 * The position is written to CSS custom properties rather than to React
 * state, so moving the mouse never triggers a render.
 */
export function Spotlight({
  children,
  className = "",
  style,
}: {
  children: React.ReactNode;
  className?: string;
  style?: React.CSSProperties;
}) {
  const ref = useRef<HTMLDivElement>(null);

  function onMove(event: React.MouseEvent<HTMLDivElement>) {
    const node = ref.current;

    if (!node) return;

    const box = node.getBoundingClientRect();

    node.style.setProperty("--px", `${event.clientX - box.left}px`);
    node.style.setProperty("--py", `${event.clientY - box.top}px`);
  }

  return (
    <div
      ref={ref}
      onMouseMove={onMove}
      className={`spotlight ${className}`}
      style={style}
    >
      {children}
    </div>
  );
}

/**
 * Counts up to a value when it scrolls into view, then stops.
 *
 * Honours reduced motion by rendering the final value immediately.
 */
export function CountUp({
  value,
  suffix = "",
  duration = 1100,
}: {
  value: number;
  suffix?: string;
  duration?: number;
}) {
  const ref = useRef<HTMLSpanElement>(null);
  const [display, setDisplay] = useState(0);

  useEffect(() => {
    const node = ref.current;

    if (!node) return;

    const still = window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    ).matches;

    let frame = 0;

    if (still) {
      // Deferred to a task callback so state is never set during the effect
      // body, which would cascade a render.
      const settle = setTimeout(() => setDisplay(value), 0);

      return () => clearTimeout(settle);
    }

    const observer = new IntersectionObserver((entries) => {
      if (!entries[0]?.isIntersecting) {
        return;
      }

      observer.disconnect();

      const started = performance.now();

      const step = (now: number) => {
        const progress = Math.min(1, (now - started) / duration);
        // Ease-out so it decelerates into the final number.
        const eased = 1 - (1 - progress) ** 3;

        setDisplay(Math.round(eased * value));

        if (progress < 1) {
          frame = requestAnimationFrame(step);
        }
      };

      frame = requestAnimationFrame(step);
    });

    observer.observe(node);

    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [value, duration]);

  return (
    <span ref={ref} className="tabular-nums">
      {display}
      {suffix}
    </span>
  );
}
