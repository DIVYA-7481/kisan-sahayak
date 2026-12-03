import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Voice I/O for the chatbot, built on the browser's Web Speech API.
 *
 * Swapping in Whisper / AI4Bharat later: keep this hook's return shape
 * ({ supported, listening, interim, error, start, stop }) and replace the body of
 * `useSpeechRecognition` with a MediaRecorder that uploads the clip to a backend route
 * (for example POST /api/v1/speech/transcribe running Whisper large-v3 or AI4Bharat's
 * IndicConformer / IndicWhisper). Nothing in Chatbot.jsx needs to change. That route does not exist yet.
 *
 * Browser limits: SpeechRecognition exists in Chromium browsers and Safari (as webkitSpeechRecognition),
 * not in Firefox; Chrome streams the audio to Google's servers, so it needs a network connection.
 */
const Recognition =
  typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : undefined;

export function useSpeechRecognition({ lang = "hi-IN", onFinal } = {}) {
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [error, setError] = useState(null);
  const recognitionRef = useRef(null);
  const onFinalRef = useRef(onFinal);
  onFinalRef.current = onFinal;

  const start = useCallback(() => {
    if (!Recognition || recognitionRef.current) return;
    const recognition = new Recognition();
    recognition.lang = lang;
    recognition.interimResults = true; // show words as they are recognised
    recognition.continuous = false; // one utterance per press; the user reviews it before sending
    recognition.maxAlternatives = 1;

    let finalText = "";
    recognition.onresult = (event) => {
      let partial = "";
      for (let index = event.resultIndex; index < event.results.length; index += 1) {
        const result = event.results[index];
        if (result.isFinal) finalText += result[0].transcript;
        else partial += result[0].transcript;
      }
      setInterim(finalText + partial);
    };
    recognition.onerror = (event) => {
      // "no-speech" and "aborted" are normal ends, not failures worth showing.
      if (event.error !== "no-speech" && event.error !== "aborted") setError(event.error);
    };
    recognition.onend = () => {
      recognitionRef.current = null;
      setListening(false);
      setInterim("");
      if (finalText.trim()) onFinalRef.current?.(finalText.trim());
    };

    setError(null);
    recognitionRef.current = recognition;
    setListening(true);
    try {
      recognition.start();
    } catch (cause) {
      recognitionRef.current = null;
      setListening(false);
      setError(String(cause?.message ?? cause));
    }
  }, [lang]);

  const stop = useCallback(() => recognitionRef.current?.stop(), []);

  useEffect(() => () => recognitionRef.current?.abort(), []);

  return { supported: Boolean(Recognition), listening, interim, error, start, stop };
}

const synthesis = typeof window !== "undefined" ? window.speechSynthesis : undefined;

export function useSpeechSynthesis({ lang = "hi-IN" } = {}) {
  const [speaking, setSpeaking] = useState(false);
  const [hasVoice, setHasVoice] = useState(true);

  useEffect(() => {
    if (!synthesis) return undefined;
    // Voices load asynchronously in Chromium, so the first getVoices() call is often empty.
    const check = () =>
      setHasVoice(synthesis.getVoices().some((voice) => voice.lang.toLowerCase().startsWith(lang.slice(0, 2))));
    check();
    synthesis.addEventListener("voiceschanged", check);
    return () => synthesis.removeEventListener("voiceschanged", check);
  }, [lang]);

  const cancel = useCallback(() => {
    synthesis?.cancel();
    setSpeaking(false);
  }, []);

  const speak = useCallback(
    (text) => {
      if (!synthesis || !text) return;
      synthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = lang;
      utterance.voice = synthesis.getVoices().find((voice) => voice.lang.toLowerCase().startsWith(lang.slice(0, 2))) ?? null;
      utterance.onstart = () => setSpeaking(true);
      utterance.onend = () => setSpeaking(false);
      utterance.onerror = () => setSpeaking(false);
      synthesis.speak(utterance);
    },
    [lang],
  );

  useEffect(() => () => synthesis?.cancel(), []);

  return { supported: Boolean(synthesis), speaking, hasVoice, speak, cancel };
}
