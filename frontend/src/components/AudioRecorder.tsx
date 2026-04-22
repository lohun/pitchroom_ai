"use client";

import { useEffect, useState, useRef, useCallback } from "react";
import { audioWs, AudioMessage } from "@/lib/websocket";
import { getToken } from "@/lib/api";

interface AudioRecorderProps {
  sessionId: string;
  isActive: boolean;
  onTranscript?: (transcript: string) => void;
  onAIResponse?: (response: string) => void;
  onError?: (error: string) => void;
}

export default function AudioRecorder({
  sessionId,
  isActive,
  onTranscript,
  onAIResponse,
  onError,
}: AudioRecorderProps) {
  const [isRecording, setIsRecording] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [audioLevel, setAudioLevel] = useState(0);
  const [wsConnected, setWsConnected] = useState(false);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const animationFrameRef = useRef<number | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const updateAudioLevel = useCallback(() => {
    if (analyserRef.current && !isMuted) {
      const dataArray = new Uint8Array(analyserRef.current.frequencyBinCount);
      analyserRef.current.getByteFrequencyData(dataArray);
      const average = dataArray.reduce((a, b) => a + b) / dataArray.length;
      setAudioLevel(Math.min(100, (average / 128) * 100));
    }
    animationFrameRef.current = requestAnimationFrame(updateAudioLevel);
  }, [isMuted]);

  useEffect(() => {
    if (!isActive) return;

    const initAudio = async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
        streamRef.current = stream;

        const audioContext = new AudioContext();
        audioContextRef.current = audioContext;
        const source = audioContext.createMediaStreamSource(stream);
        const analyser = audioContext.createAnalyser();
        analyser.fftSize = 256;
        source.connect(analyser);
        analyserRef.current = analyser;

        const mediaRecorder = new MediaRecorder(stream, {
          mimeType: "audio/webm;codecs=opus",
        });
        mediaRecorderRef.current = mediaRecorder;

        mediaRecorder.ondataavailable = (event) => {
          if (event.data.size > 0 && audioWs.isConnected()) {
            audioWs.sendAudio(event.data);
          }
        };

        const token = getToken();
        if (!token) {
          onError?.("Authentication required");
          return;
        }

        await audioWs.connect(sessionId, token);

        const unsubscribe = audioWs.onMessage((message: AudioMessage) => {
          switch (message.type) {
            case "transcript":
              if (message.transcript) {
                onTranscript?.(message.transcript);
              }
              break;
            case "response":
              if (message.data) {
                onAIResponse?.(message.data);
              }
              break;
            case "error":
              onError?.(message.data || "Unknown error");
              break;
            case "end":
              break;
          }
        });

        setWsConnected(true);
        updateAudioLevel();

        mediaRecorder.start(250);
        setIsRecording(true);
      } catch (error) {
        console.error("Failed to initialize audio:", error);
        onError?.("Failed to access microphone");
      }
    };

    initAudio();

    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
      if (mediaRecorderRef.current) {
        mediaRecorderRef.current.stop();
      }
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
      }
      if (audioContextRef.current) {
        audioContextRef.current.close();
      }
      audioWs.disconnect();
      setIsRecording(false);
      setWsConnected(false);
      setAudioLevel(0);
    };
  }, [sessionId, isActive, onTranscript, onAIResponse, onError, updateAudioLevel]);

  const toggleMute = () => {
    if (streamRef.current) {
      streamRef.current.getAudioTracks().forEach((track) => {
        track.enabled = isMuted;
      });
    }
    setIsMuted(!isMuted);
  };

  return (
    <div className="flex flex-col items-center space-y-6">
      <div className="relative">
        <div
          className={`w-32 h-32 rounded-full flex items-center justify-center transition-all ${
            wsConnected
              ? isRecording
                ? "bg-green-100"
                : "bg-gray-100"
              : "bg-red-100"
          }`}
        >
          <div
            className={`w-24 h-24 rounded-full flex items-center justify-center ${
              isMuted
                ? "bg-gray-300"
                : wsConnected
                ? "bg-green-500"
                : "bg-gray-400"
            }`}
          >
            <svg
              className="w-10 h-10 text-white"
              fill="currentColor"
              viewBox="0 0 24 24"
            >
              <path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z" />
              <path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z" />
            </svg>
          </div>
        </div>

        {!isMuted && (
          <div className="absolute inset-0 rounded-full flex items-center justify-center pointer-events-none">
            <div
              className="absolute w-36 h-36 rounded-full border-4 border-green-400 opacity-50 animate-ping"
              style={{
                transform: `scale(${1 + audioLevel / 100})`,
                opacity: audioLevel / 100,
              }}
            />
          </div>
        )}
      </div>

      <div className="flex items-center space-x-4">
        <button
          onClick={toggleMute}
          className={`p-3 rounded-full transition-colors ${
            isMuted
              ? "bg-red-100 text-red-600"
              : "bg-gray-100 text-gray-600 hover:bg-gray-200"
          }`}
          title={isMuted ? "Unmute" : "Mute"}
        >
          {isMuted ? (
            <svg className="w-6 h-6" fill="currentColor" viewBox="0 0 24 24">
              <path d="M16.5 12c0-1.77-1.02-3.29-2.5-4.03v2.21l2.45 2.45c.03-.2.05-.41.05-.63zm2.5 0c0 .94-.2 1.82-.54 2.64l1.51 1.51C20.63 14.91 21 13.5 21 12c0-4.28-2.99-7.86-7-8.77v2.06c2.89.86 5 3.54 5 6.71zM4.27 3L3 4.27 7.73 9H3v6h4l5 5v-6.73l4.25 4.25c-.67.52-1.42.93-2.25 1.18v2.06c1.38-.31 2.63-.95 3.69-1.81L19.73 21 21 19.73l-9-9L4.27 3zM12 4L9.91 6.09 12 8.18V4z" />
            </svg>
          ) : (
            <svg className="w-6 h-6" fill="currentColor" viewBox="0 0 24 24">
              <path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z" />
              <path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z" />
            </svg>
          )}
        </button>
      </div>

      <div className="text-center">
        <div
          className={`text-sm font-medium ${
            wsConnected
              ? isRecording
                ? "text-green-600"
                : "text-gray-500"
              : "text-red-600"
          }`}
        >
          {wsConnected
            ? isRecording
              ? "Mic Active"
              : "Starting..."
            : "Connecting..."}
        </div>
      </div>
    </div>
  );
}