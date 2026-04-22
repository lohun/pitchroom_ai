"use client";

import { useEffect, useState, useRef } from "react";

interface TimerProps {
  durationMinutes: number;
  isActive: boolean;
  onTimeUpdate?: (remainingSeconds: number) => void;
  onComplete?: () => void;
}

export default function Timer({
  durationMinutes,
  isActive,
  onTimeUpdate,
  onComplete,
}: TimerProps) {
  const totalSeconds = durationMinutes * 60;
  const [remainingSeconds, setRemainingSeconds] = useState(totalSeconds);
  const intervalRef = useRef<NodeJS.Timeout | null>(null);
  const onCompleteRef = useRef(onComplete);

  useEffect(() => {
    onCompleteRef.current = onComplete;
  }, [onComplete]);

  const isWarning = remainingSeconds <= 60 && remainingSeconds > 0;
  const isCritical = remainingSeconds <= 30 && remainingSeconds > 0;

  useEffect(() => {
    if (isActive && remainingSeconds > 0) {
      intervalRef.current = setInterval(() => {
        setRemainingSeconds((prev) => {
          const next = prev - 1;
          onTimeUpdate?.(next);
          if (next <= 0) {
            onCompleteRef.current?.();
            return 0;
          }
          return next;
        });
      }, 1000);
    }

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }
    };
  }, [isActive, onTimeUpdate]);

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, "0")}`;
  };

  const progress = ((totalSeconds - remainingSeconds) / totalSeconds) * 100;

  return (
    <div className="text-center">
      <div
        className={`text-5xl font-bold tracking-wider ${
          isCritical
            ? "text-red-600 animate-pulse"
            : isWarning
            ? "text-yellow-600"
            : "text-gray-900"
        }`}
      >
        {formatTime(remainingSeconds)}
      </div>

      {isWarning && (
        <div
          className={`mt-2 text-sm font-medium ${
            isCritical ? "text-red-600" : "text-yellow-600"
          }`}
        >
          {isCritical ? "Time almost up!" : "1 minute remaining"}
        </div>
      )}

      <div className="mt-4 w-full max-w-xs mx-auto">
        <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
          <div
            className={`h-full transition-all duration-1000 ${
              isCritical
                ? "bg-red-500"
                : isWarning
                ? "bg-yellow-500"
                : "bg-primary-500"
            }`}
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>
    </div>
  );
}