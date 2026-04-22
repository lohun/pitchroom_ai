"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createSession, CreateSessionPayload } from "@/lib/api";

const PITCH_TYPES = [
  { value: "seed", label: "Seed Round", description: "Seeking initial funding to validate product-market fit" },
  { value: "series_a", label: "Series A", description: "Scaling after proving product-market fit" },
  { value: "series_b", label: "Series B", description: "Scaling operations and market reach" },
  { value: "extension", label: "Extension/ Bridge", description: "Extending runway to next major milestone" },
];

const DURATIONS = [
  { value: 2, label: "2 minutes", description: "Quick pitch - high stakes" },
  { value: 6, label: "6 minutes", description: "Standard pitch - balanced" },
  { value: 10, label: "10 minutes", description: "Comprehensive pitch - thorough" },
];

export default function SessionSetup() {
  const router = useRouter();
  const [duration, setDuration] = useState<number>(6);
  const [pitchType, setPitchType] = useState<string>("seed");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleStart = async () => {
    setLoading(true);
    setError("");

    try {
      const payload: CreateSessionPayload = {
        duration_limit_minutes: duration,
        pitch_type: pitchType,
      };
      const session = await createSession(payload);
      console.log(session)

      router.push(`/session/${session.session_id}`);
    } catch (err) {
      setError("Failed to create session. Please try again.");
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-8 w-full max-w-2xl">
      <div>
        <h2 className="text-xl font-semibold text-gray-900 mb-4">
          Choose Your Pitch Duration
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {DURATIONS.map((d) => (
            <button
              key={d.value}
              onClick={() => setDuration(d.value)}
              className={`p-4 text-left rounded-lg border-2 transition-all ${duration === d.value
                ? "border-primary-500 bg-primary-50"
                : "border-gray-200 hover:border-gray-300"
                }`}
            >
              <div className="font-medium text-gray-900">{d.label}</div>
              <div className="text-sm text-gray-500 mt-1">{d.description}</div>
            </button>
          ))}
        </div>
      </div>

      <div>
        <h2 className="text-xl font-semibold text-gray-900 mb-4">
          Select Pitch Type
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {PITCH_TYPES.map((pt) => (
            <button
              key={pt.value}
              onClick={() => setPitchType(pt.value)}
              className={`p-4 text-left rounded-lg border-2 transition-all ${pitchType === pt.value
                ? "border-primary-500 bg-primary-50"
                : "border-gray-200 hover:border-gray-300"
                }`}
            >
              <div className="font-medium text-gray-900">{pt.label}</div>
              <div className="text-sm text-gray-500 mt-1">{pt.description}</div>
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="p-3 bg-red-50 border border-red-200 text-red-600 rounded-lg text-sm">
          {error}
        </div>
      )}

      <button
        onClick={handleStart}
        disabled={loading}
        className="w-full py-4 px-6 bg-primary-600 text-white font-semibold rounded-lg hover:bg-primary-700 focus:ring-2 focus:ring-primary-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-colors text-lg"
      >
        {loading ? "Starting Session..." : "Start Practice Session"}
      </button>
    </div>
  );
}