"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import SessionSetup from "@/components/SessionSetup";
import { isAuthenticated } from "@/lib/auth";

export default function SessionPage() {
  const router = useRouter();

  useEffect(() => {
    if (!isAuthenticated()) {
      router.push("/");
      return;
    }
  }, [router]);

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
          <Link href="/dashboard" className="text-xl font-bold text-primary-600">
            Pitch Practice AI
          </Link>
          <Link
            href="/dashboard"
            className="text-sm text-gray-600 hover:text-gray-900"
          >
            Dashboard
          </Link>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 py-8">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-gray-900">Start a Practice Session</h1>
          <p className="mt-2 text-gray-600">
            Configure your session settings and practice your pitch
          </p>
        </div>

        <div className="flex justify-center">
          <SessionSetup />
        </div>
      </main>
    </div>
  );
}