"use client";

import { Session } from "@/lib/api";
import Link from "next/link";

interface SessionCardProps {
  session: Session;
}

export default function SessionCard({ session }: SessionCardProps) {
  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    return date.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case "completed":
        return "bg-green-100 text-green-700";
      case "active":
        return "bg-blue-100 text-blue-700";
      case "pending":
        return "bg-gray-100 text-gray-700";
      default:
        return "bg-gray-100 text-gray-700";
    }
  };

  const getPitchTypeLabel = (pitchType: string) => {
    const labels: Record<string, string> = {
      seed: "Seed Round",
      series_a: "Series A",
      series_b: "Series B",
      extension: "Extension/Bridge",
    };
    return labels[pitchType] || pitchType;
  };

  return (
    <Link
      href={`/session/${session.id}`}
      className="block p-4 bg-white rounded-xl border border-gray-200 hover:border-primary-300 hover:shadow-md transition-all"
    >
      <div className="flex items-start justify-between">
        <div className="flex-1">
          <div className="flex items-center space-x-2">
            <h3 className="font-semibold text-gray-900">
              {getPitchTypeLabel(session.pitch_type)}
            </h3>
            <span
              className={`px-2 py-0.5 text-xs font-medium rounded-full ${getStatusColor(
                session.status
              )}`}
            >
              {session.status}
            </span>
          </div>
          <div className="mt-1 text-sm text-gray-500">
            {session.duration_minutes} min • {formatDate(session.created_at)}
          </div>
        </div>

        {session.feedback && (
          <div className="text-right">
            <div className="text-2xl font-bold text-primary-600">
              {session.feedback.overall_score}
            </div>
            <div className="text-xs text-gray-500">score</div>
          </div>
        )}
      </div>
    </Link>
  );
}