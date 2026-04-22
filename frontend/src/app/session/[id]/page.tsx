"use client";

import { useState, useEffect, use } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Timer from "@/components/Timer";
import AudioRecorder from "@/components/AudioRecorder";
import FeedbackDashboard from "@/components/FeedbackDashboard";
import { getSession, getSessionFeedback, updateSessionStatus, Session, SessionFeedback } from "@/lib/api";
import { isAuthenticated } from "@/lib/auth";

interface SessionPageProps {
  params: Promise<{ id: string }>;
}

export default function ActiveSessionPage({ params }: SessionPageProps) {
  const resolvedParams = params;
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const [feedback, setFeedback] = useState<SessionFeedback | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [isActive, setIsActive] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [aiResponse, setAiResponse] = useState("");

  useEffect(() => {
    if (!isAuthenticated()) {
      router.push("/");
      return;
    }

    const fetchSession = async () => {
      try {
        const data = await getSession(resolvedParams.id);
        setSession(data);
        if (data.status === "completed" && data.feedback) {
          setFeedback(data.feedback);
        }
      } catch (err) {
        setError("Failed to load session");
        console.error(err);
      } finally {
        setLoading(false);
      }
    };

    fetchSession();
  }, [resolvedParams.id, router]);

  const handleSessionStart = async () => {
    try {
      await updateSessionStatus(resolvedParams.id, "active");
      setIsActive(true);
    } catch (err) {
      setError("Failed to start session");
      console.error(err);
    }
  };

  const handleSessionComplete = async () => {
    setIsActive(false);
    try {
      await updateSessionStatus(resolvedParams.id, "completed");
      const sessionData = await getSession(resolvedParams.id);
      setSession(sessionData);
      if (sessionData.feedback) {
        setFeedback(sessionData.feedback);
      }
    } catch (err) {
      console.error("Failed to complete session:", err);
    }
  };

  const handleTranscript = (newTranscript: string) => {
    setTranscript(newTranscript);
  };

  const handleAIResponse = (response: string) => {
    setAiResponse(response);
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-gray-500">Loading session...</div>
      </div>
    );
  }

  if (error && !session) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <div className="text-red-600 mb-4">{error}</div>
          <Link href="/dashboard" className="text-primary-600 hover:underline">
            Return to Dashboard
          </Link>
        </div>
      </div>
    );
  }

  if (feedback) {
    return (
      <div className="min-h-screen bg-gray-50">
        <header className="bg-white border-b border-gray-200">
          <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
            <Link href="/dashboard" className="text-xl font-bold text-primary-600">
              Pitch Practice AI
            </Link>
          </div>
        </header>
        <main className="max-w-6xl mx-auto px-4 py-8">
          <FeedbackDashboard feedback={feedback} />
        </main>
      </div>
    );
  }

  if (!session) return null;

  const isPending = session.status === "pending";

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
          <Link href="/dashboard" className="text-xl font-bold text-primary-600">
            Pitch Practice AI
          </Link>
          <Link href="/dashboard" className="text-sm text-gray-600 hover:text-gray-900">
            Exit
          </Link>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 py-8">
        <div className="text-center mb-8">
          <h1 className="text-2xl font-bold text-gray-900">
            {session.pitch_type.charAt(0).toUpperCase() + session.pitch_type.slice(1).replace("_", " ")} Pitch
          </h1>
          <p className="text-gray-600 mt-1">
            {session.duration_minutes} minute session
          </p>
        </div>

        {isPending ? (
          <div className="text-center py-12">
            <div className="bg-white rounded-xl border border-gray-200 p-8 max-w-md mx-auto">
              <svg
                className="w-16 h-16 text-primary-600 mx-auto"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z"
                />
              </svg>
              <h2 className="mt-4 text-xl font-semibold text-gray-900">
                Ready to Practice?
              </h2>
              <p className="mt-2 text-gray-600">
                Make sure your microphone is connected and you are in a quiet environment.
              </p>
              <button
                onClick={handleSessionStart}
                className="mt-6 py-3 px-8 bg-primary-600 text-white font-medium rounded-lg hover:bg-primary-700 transition-colors"
              >
                Start Session
              </button>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            <div className="bg-white rounded-xl border border-gray-200 p-6">
              <Timer
                durationMinutes={session.duration_minutes}
                isActive={isActive}
                onComplete={handleSessionComplete}
              />
              <div className="mt-8">
                <AudioRecorder
                  sessionId={session.id}
                  isActive={isActive}
                  onTranscript={handleTranscript}
                  onAIResponse={handleAIResponse}
                  onError={(err) => console.error(err)}
                />
              </div>
            </div>

            <div className="space-y-6">
              <div className="bg-white rounded-xl border border-gray-200 p-6">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">
                  Your Transcript
                </h3>
                <div className="min-h-[120px] p-4 bg-gray-50 rounded-lg text-gray-700">
                  {transcript || "Your speech will appear here..."}
                </div>
              </div>

              <div className="bg-white rounded-xl border border-gray-200 p-6">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">
                  AI Response
                </h3>
                <div className="min-h-[120px] p-4 bg-gray-50 rounded-lg text-gray-700">
                  {aiResponse || "The AI investor's questions will appear here..."}
                </div>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}