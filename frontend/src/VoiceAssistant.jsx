import { useEffect, useRef, useState } from "react";
import "./VoiceAssistant.css";

const API_ROOT = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/$/, "");

function appendText(current, addition) {
  const value = addition.trim();
  if (!value) return current;
  return `${current}${current.trim() ? " " : ""}${value}`;
}

export default function VoiceAssistant({
  questionText,
  feedbackText,
  answer,
  onAnswerChange,
  disabled = false,
}) {
  const [language, setLanguage] = useState("en-IN");
  const [isListening, setIsListening] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [liveTranscript, setLiveTranscript] = useState("");
  const [status, setStatus] = useState("Voice assistance is ready.");
  const [error, setError] = useState("");

  const recognitionRef = useRef(null);
  const recorderRef = useRef(null);
  const streamRef = useRef(null);
  const chunksRef = useRef([]);
  const audioRef = useRef(null);
  const objectUrlRef = useRef(null);

  const recognitionConstructor = () => {
    if (typeof window === "undefined") return null;
    return window.SpeechRecognition || window.webkitSpeechRecognition || null;
  };

  const stopSpeech = () => {
    if (typeof window !== "undefined" && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.src = "";
      audioRef.current = null;
    }
    if (objectUrlRef.current) {
      URL.revokeObjectURL(objectUrlRef.current);
      objectUrlRef.current = null;
    }
    setIsSpeaking(false);
  };

  const playGeminiVoice = async (text) => {
    setIsSpeaking(true);
    setStatus("Browser voice unavailable. Generating AI voice…");
    try {
      const response = await fetch(`${API_ROOT}/speech/synthesize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.detail || "AI voice generation failed.");
      }

      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      objectUrlRef.current = objectUrl;
      const audio = new Audio(objectUrl);
      audioRef.current = audio;
      audio.onended = () => {
        setIsSpeaking(false);
        setStatus("Finished reading.");
        if (objectUrlRef.current) URL.revokeObjectURL(objectUrlRef.current);
        objectUrlRef.current = null;
        audioRef.current = null;
      };
      audio.onerror = () => {
        setIsSpeaking(false);
        setError("The generated audio could not be played in this browser.");
        setStatus("Audio playback failed.");
      };
      await audio.play();
      setStatus("Reading with Gemini AI voice.");
    } catch (err) {
      setIsSpeaking(false);
      setError(err.message || "Could not generate voice audio.");
      setStatus("Voice playback is unavailable. The text remains visible.");
    }
  };

  const speakText = (text) => {
    if (!text?.trim()) return;
    stopSpeech();
    if (
      typeof window !== "undefined" &&
      window.speechSynthesis &&
      typeof window.SpeechSynthesisUtterance !== "undefined"
    ) {
      try {
        const utterance = new window.SpeechSynthesisUtterance(text);
        utterance.lang = language;
        utterance.rate = 0.96;
        utterance.onstart = () => {
          setIsSpeaking(true);
          setStatus("Reading with your browser voice.");
        };
        utterance.onend = () => {
          setIsSpeaking(false);
          setStatus("Finished reading.");
        };
        utterance.onerror = () => {
          setIsSpeaking(false);
          void playGeminiVoice(text);
        };
        window.speechSynthesis.speak(utterance);
        return;
      } catch {
        // Use Gemini TTS if the browser voice engine throws.
      }
    }
    void playGeminiVoice(text);
  };

  const stopRecognition = () => {
    if (recognitionRef.current) {
      try { recognitionRef.current.stop(); } catch { /* already stopped */ }
      recognitionRef.current = null;
    }
    setIsListening(false);
    setLiveTranscript("");
  };

  const startBrowserDictation = () => {
    const Recognition = recognitionConstructor();
    if (!Recognition) {
      setError("Browser speech recognition is unavailable. Use Record & transcribe below.");
      setStatus("Use the cloud transcription fallback.");
      return;
    }

    setError("");
    setLiveTranscript("");
    setStatus("Listening… speak your answer.");
    try {
      const recognition = new Recognition();
      recognition.lang = language;
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.maxAlternatives = 1;

      recognition.onresult = (event) => {
        const finalParts = [];
        let interim = "";
        for (let index = event.resultIndex; index < event.results.length; index += 1) {
          const result = event.results[index];
          const transcript = result[0]?.transcript || "";
          if (result.isFinal) finalParts.push(transcript);
          else interim += transcript;
        }
        if (finalParts.length) {
          onAnswerChange((previous) => appendText(previous, finalParts.join(" ")));
        }
        setLiveTranscript(interim);
      };

      recognition.onerror = (event) => {
        setError(
          event.error === "not-allowed"
            ? "Microphone permission was denied. Allow microphone access, or type your answer."
            : `Speech recognition error: ${event.error}. Cloud recording is available below.`
        );
        setStatus("Browser dictation stopped.");
        setIsListening(false);
      };

      recognition.onend = () => {
        setIsListening(false);
        setLiveTranscript("");
        setStatus("Dictation stopped.");
        recognitionRef.current = null;
      };

      recognitionRef.current = recognition;
      recognition.start();
      setIsListening(true);
    } catch (err) {
      setIsListening(false);
      setError(err.message || "Could not start browser speech recognition.");
      setStatus("Use cloud recording as a fallback.");
    }
  };

  const transcribeRecording = async (blob, mimeType) => {
    setIsTranscribing(true);
    setError("");
    setStatus("Transcribing your recording with Gemini…");
    try {
      const formData = new FormData();
      const extension = mimeType.includes("ogg")
        ? "ogg"
        : mimeType.includes("mp4")
          ? "mp4"
          : mimeType.includes("wav")
            ? "wav"
            : "webm";
      formData.append("audio", blob, `interview-answer.${extension}`);

      const response = await fetch(`${API_ROOT}/speech/transcribe`, {
        method: "POST",
        body: formData,
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Speech transcription failed.");
      if (!payload.transcript?.trim()) throw new Error("No clear speech was detected. Please try again.");

      onAnswerChange((previous) => appendText(previous, payload.transcript));
      setStatus("Cloud transcription added to your answer.");
    } catch (err) {
      setError(err.message || "Could not transcribe the recording. You can type your answer.");
      setStatus("Cloud transcription failed.");
    } finally {
      setIsTranscribing(false);
    }
  };

  const startCloudRecording = async () => {
    setError("");
    setLiveTranscript("");
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError("Audio recording is not supported. Use browser dictation or type your answer.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const supportedTypes = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/ogg;codecs=opus",
        "audio/mp4",
      ];
      const chosenType = supportedTypes.find((type) =>
        window.MediaRecorder.isTypeSupported(type)
      );
      const recorder = chosenType
        ? new window.MediaRecorder(stream, { mimeType: chosenType })
        : new window.MediaRecorder(stream);

      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data?.size) chunksRef.current.push(event.data);
      };
      recorder.onerror = () => {
        setError("The microphone recording failed. Try browser dictation or type your answer.");
        setIsRecording(false);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        setIsRecording(false);
        const type = (recorder.mimeType || "audio/webm").split(";")[0];
        const blob = new Blob(chunksRef.current, { type });
        chunksRef.current = [];
        if (!blob.size) {
          setError("The recording was empty. Please try again.");
          setStatus("No audio captured.");
          return;
        }
        await transcribeRecording(blob, type);
      };

      recorderRef.current = recorder;
      recorder.start();
      setIsRecording(true);
      setStatus("Recording your answer… click Stop & transcribe when finished.");
    } catch (err) {
      setError(
        err.name === "NotAllowedError"
          ? "Microphone permission was denied. Allow microphone access or type your answer."
          : err.message || "Could not access your microphone."
      );
      setStatus("Recording could not start.");
    }
  };

  const stopCloudRecording = () => {
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
      recorderRef.current = null;
    }
  };

  useEffect(() => () => {
    if (recognitionRef.current) {
      try { recognitionRef.current.stop(); } catch { /* ignore cleanup */ }
    }
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    streamRef.current?.getTracks().forEach((track) => track.stop());
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    audioRef.current?.pause();
    if (objectUrlRef.current) URL.revokeObjectURL(objectUrlRef.current);
  }, []);

  return (
    <section className="voice-assistant" aria-label="Voice interview assistance">
      <div className="voice-assistant-heading">
        <div>
          <span className="voice-kicker">VOICE ASSISTANCE</span>
          <strong>Speak your answer or listen to the interviewer</strong>
          <small>Text input remains available as a fallback.</small>
        </div>
        <span className="voice-indicator">
          {isListening || isRecording ? "● LIVE" : "VOICE"}
        </span>
      </div>

      <div className="voice-toolbar">
        <label className="voice-language">
          <span>Speech language</span>
          <select value={language} onChange={(event) => setLanguage(event.target.value)} disabled={isListening || isRecording}>
            <option value="en-IN">English (India)</option>
            <option value="en-US">English (US)</option>
            <option value="hi-IN">Hindi</option>
          </select>
        </label>

        <div className="voice-actions">
          <button type="button" className="voice-button voice-button-primary" onClick={() => speakText(questionText)} disabled={disabled || isSpeaking || !questionText}>
            <span aria-hidden="true">🔊</span> Listen to question
          </button>
          <button type="button" className="voice-button" onClick={startBrowserDictation} disabled={disabled || isListening || isRecording || isTranscribing}>
            <span aria-hidden="true">🎙</span> Start dictation
          </button>
          {isListening && <button type="button" className="voice-button voice-button-stop" onClick={stopRecognition}>Stop dictation</button>}
          <button type="button" className="voice-button" onClick={startCloudRecording} disabled={disabled || isListening || isRecording || isTranscribing}>
            <span aria-hidden="true">☁</span> Record & transcribe
          </button>
          {isRecording && <button type="button" className="voice-button voice-button-stop" onClick={stopCloudRecording}>Stop & transcribe</button>}
          {isSpeaking && <button type="button" className="voice-button voice-button-stop" onClick={stopSpeech}>Stop voice</button>}
          {feedbackText?.trim() && <button type="button" className="voice-button" onClick={() => speakText(feedbackText)} disabled={disabled || isSpeaking}>Read feedback</button>}
        </div>
      </div>

      <p className="voice-status" role="status">
        {isTranscribing ? "Transcribing audio with Gemini…" : status}
      </p>
      {liveTranscript && <p className="voice-live-transcript"><strong>Hearing:</strong> {liveTranscript}</p>}
      {error && <p className="voice-error" role="alert">{error}</p>}
      <p className="voice-fallback-note">
        Fallback order: browser speech recognition → Gemini transcription → typed answer.
        Browser voice → Gemini TTS if browser speech is unavailable.
      </p>
      <p className="voice-answer-count">
        {answer.trim().split(/\s+/).filter(Boolean).length} words in your answer
      </p>
    </section>
  );
}
