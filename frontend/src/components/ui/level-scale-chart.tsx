import React from "react";
import { cn } from "@/lib/utils";

export const HYPERTENSION_STAGES = [
  { label: "Normal", short: "Normal", color: "#10B981" },
  { label: "Stage 1", short: "Stage-1", color: "#F59E0B" },
  { label: "Stage 2", short: "Stage-2", color: "#F97316" },
  { label: "Crisis", short: "Crisis", color: "#EF4444" },
] as const;

/** Map prediction_text from API to stage index (0–3). */
export function getStageIndex(predictionText: string): number {
  const t = predictionText.toLowerCase();
  if (t.includes("crisis")) return 3;
  if (t.includes("stage-2") || t.includes("stage 2")) return 2;
  if (t.includes("stage-1") || t.includes("stage 1")) return 1;
  return 0;
}

interface LevelScaleChartProps {
  /** Prediction text from API (e.g. "NORMAL", "HYPERTENSION (Stage-1)"). */
  predictionText: string;
  /** Model confidence 0–100. */
  confidence?: number;
  className?: string;
}

export function LevelScaleChart({
  predictionText,
  confidence = 0,
  className,
}: LevelScaleChartProps) {
  const currentIndex = getStageIndex(predictionText);

  return (
    <div className={cn("space-y-3", className)}>
      {/* Horizontal level bar */}
      <div className="flex w-full rounded-full overflow-hidden bg-muted h-8 border border-border">
        {HYPERTENSION_STAGES.map((stage, i) => (
          <div
            key={stage.label}
            className="flex-1 flex items-center justify-center min-w-0 transition-all duration-300"
            style={{
              backgroundColor: i === currentIndex ? stage.color : "var(--muted)",
              opacity: i <= currentIndex ? 1 : 0.5,
            }}
            title={stage.label}
          >
            {i === currentIndex && (
              <span className="text-xs font-semibold text-white drop-shadow truncate px-1">
                {stage.short}
              </span>
            )}
          </div>
        ))}
      </div>
      {/* Labels */}
      <div className="flex justify-between text-xs text-muted-foreground px-0.5">
        {HYPERTENSION_STAGES.map((stage) => (
          <span key={stage.label}>{stage.label}</span>
        ))}
      </div>
      {/* Confidence bar */}
      {confidence > 0 && (
        <div className="space-y-1">
          <div className="flex justify-between text-xs">
            <span className="text-muted-foreground">Model confidence</span>
            <span className="font-medium text-foreground">{Math.round(confidence)}%</span>
          </div>
          <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
            <div
              className="h-full rounded-full transition-all duration-500"
              style={{
                width: `${confidence}%`,
                backgroundColor: HYPERTENSION_STAGES[currentIndex].color,
              }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
