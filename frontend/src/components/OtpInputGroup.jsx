import React, { useRef, useEffect } from 'react';

/**
 * Reusable OTP input group – 6 separate digit boxes.
 * Props:
 *   code (string) – current OTP string (may be empty or partial)
 *   setCode (func) – updates the full OTP string in parent state
 *   disabled (bool) – disables inputs when loading
 *   animState ('idle' | 'loading' | 'error') – controls radial/diagonal CSS animations
 */
export default function OtpInputGroup({ code = '', setCode, disabled, animState = 'idle' }) {
  const length = 6;
  const inputsRef = useRef([]);

  if (inputsRef.current.length !== length) {
    inputsRef.current = Array(length)
      .fill(null)
      .map((_, i) => inputsRef.current[i] ?? React.createRef());
  }

  useEffect(() => {
    const firstEmpty = code.split('').findIndex((c) => c === '');
    const idx = firstEmpty === -1 ? length - 1 : firstEmpty;
    inputsRef.current[idx].current?.focus();
  }, []);

  const handleChange = (e, idx) => {
    let val = e.target.value.replace(/\D/g, '').slice(0, 1);
    const newCodeArray = code.split('');
    newCodeArray[idx] = val;
    if (val && e.target.value.length > 1) {
      const pasteVals = e.target.value.replace(/\D/g, '').split('').slice(0, length - idx);
      pasteVals.forEach((digit, i) => {
        newCodeArray[idx + i] = digit;
      });
    }
    const newCode = newCodeArray.join('');
    setCode(newCode);
    if (val && idx < length - 1) {
      inputsRef.current[idx + 1].current?.focus();
    }
  };

  const handleKeyDown = (e, idx) => {
    if (e.key === 'Backspace') {
      if (!code[idx] && idx > 0) {
        inputsRef.current[idx - 1].current?.focus();
      }
    }
  };

  const handlePaste = (e) => {
    e.preventDefault();
    const paste = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, length);
    const newCodeArray = paste.split('');
    setCode(newCodeArray.join(''));
    const lastIdx = Math.min(paste.length - 1, length - 1);
    inputsRef.current[lastIdx].current?.focus();
  };

  const stageClass =
    animState === 'error'
      ? 'is-error'
      : animState === 'success-radial'
        ? 'is-success'
        : animState === 'loading'
          ? 'is-loading'
          : '';

  return (
    <div className={`otp-v3-inputs-stage ${stageClass}`} onPaste={handlePaste}>
      <div className={`otp-v3-inputs-row ${stageClass}`}>
        {Array.from({ length }).map((_, i) => (
          <input
            key={i}
            type="text"
            inputMode="numeric"
            maxLength={1}
            disabled={disabled}
            style={{ '--otp-i': i }}
            className={`otp-digit-box ${code[i] ? 'is-filled' : ''}`}
            value={code[i] || ''}
            onChange={(e) => handleChange(e, i)}
            onKeyDown={(e) => handleKeyDown(e, i)}
            ref={inputsRef.current[i]}
          />
        ))}
      </div>
    </div>
  );
}
