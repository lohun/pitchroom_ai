"use client";

import { SessionFeedback } from "@/lib/api";
import StrengthsWeaknesses from "./StrengthsWeaknesses";

interface FeedbackDashboardProps {
  feedback: SessionFeedback;
}

export default function FeedbackDashboard({ feedback }: FeedbackDashboardProps) {
  return (
    <div className="space-y-8 w-full max-w-3xl">
      <div className="text-center">
        <h2 className="text-2xl font-bold text-gray-900">Session Complete!</h2>
        <p className="text-gray-500 mt-2">Here is your feedback from the session</p>
      </div>

      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
        <div className="flex items-center justify-center mb-6">
          <div className="text-center">
            <div className="text-6xl font-bold text-primary-600">
              {feedback.overall_score}
            </div>
            <div className="text-sm text-gray-500 mt-2">Overall Score</div>
          </div>
        </div>
      </div>

      <StrengthsWeaknesses
        strengths={feedback.strengths}
        weaknesses={feedback.weaknesses}
      />

      {feedback.detailed_feedback && (
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">
            Detailed Feedback
          </h3>
          <p className="text-gray-700 whitespace-pre-wrap">
            {feedback.detailed_feedback}
          </p>
        </div>
      )}

      <div className="flex gap-4">
        <button
          onClick={() => window.location.href = "/dashboard"}
          className="flex-1 py-3 px-6 bg-gray-100 text-gray-700 font-medium rounded-lg hover:bg-gray-200 transition-colors"
        >
          View All Sessions
        </button>
        <button
          onClick={() => window.location.href = "/session"}
          className="flex-1 py-3 px-6 bg-primary-600 text-white font-medium rounded-lg hover:bg-primary-700 transition-colors"
        >
          New Session
        </button>
      </div>
    </div>
  );
}