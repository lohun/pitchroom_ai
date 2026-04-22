"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import AuthForm from "@/components/AuthForm";
import { getStoredToken } from "@/lib/auth";

export default function Home() {
  const router = useRouter();
  const [authMode, setAuthMode] = useState<"login" | "register">("login");

  useEffect(() => {
    if (getStoredToken()) {
      router.push("/dashboard");
    }
  }, [router]);

  return (
    <div className="min-h-screen flex flex-col">
      <header className="py-6 px-4">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <h1 className="text-2xl font-bold text-primary-600">Pitch Practice AI</h1>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center px-4">
        <div className="max-w-6xl mx-auto w-full grid grid-cols-1 lg:grid-cols-2 gap-12 items-center">
          <div className="text-center lg:text-left">
            <h2 className="text-4xl lg:text-5xl font-bold text-gray-900 leading-tight">
              Master Your
              <span className="text-primary-600"> Investor Pitch</span>
            </h2>
            <p className="mt-6 text-lg text-gray-600 max-w-lg">
              Practice with an AI-powered virtual investor. Get real-time questions and
              post-session feedback to improve your pitch.
            </p>
            <div className="mt-8 flex flex-wrap gap-4 justify-center lg:justify-start">
              <div className="flex items-center space-x-2 text-gray-600">
                <svg className="w-5 h-5 text-green-500" fill="currentColor" viewBox="0 0 24 24">
                  <path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41L9 16.17z" />
                </svg>
                <span>2/6/10 minute sessions</span>
              </div>
              <div className="flex items-center space-x-2 text-gray-600">
                <svg className="w-5 h-5 text-green-500" fill="currentColor" viewBox="0 0 24 24">
                  <path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41L9 16.17z" />
                </svg>
                <span>AI-powered questions</span>
              </div>
              <div className="flex items-center space-x-2 text-gray-600">
                <svg className="w-5 h-5 text-green-500" fill="currentColor" viewBox="0 0 24 24">
                  <path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41L9 16.17z" />
                </svg>
                <span>Targeted feedback</span>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-2xl shadow-xl border border-gray-200 p-8">
            <div className="flex border-b border-gray-200 mb-6">
              <button
                onClick={() => setAuthMode("login")}
                className={`flex-1 py-3 font-medium transition-colors ${authMode === "login"
                    ? "text-primary-600 border-b-2 border-primary-600"
                    : "text-gray-500 hover:text-gray-700"
                  }`}
              >
                Sign In
              </button>
              <button
                onClick={() => setAuthMode("register")}
                className={`flex-1 py-3 font-medium transition-colors ${authMode === "register"
                    ? "text-primary-600 border-b-2 border-primary-600"
                    : "text-gray-500 hover:text-gray-700"
                  }`}
              >
                Create Account
              </button>
            </div>

            <AuthForm mode={authMode} />
          </div>
        </div>
      </main>

      <footer className="py-6 px-4 text-center text-gray-500 text-sm">
        <p>Pitch Practice AI - Practice. Perfect. Present.</p>
      </footer>
    </div>
  );
}