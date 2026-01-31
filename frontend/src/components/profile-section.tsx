"use client";

import React, { useEffect, useState } from "react";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import { FeaturesSectionWithHoverEffects } from "@/components/ui/feature-section-with-hover-effects";
import { LogOut, User, Mail, Activity, Pill, Utensils, FileText, RefreshCw } from "lucide-react";
import { fetchApi } from "@/lib/api";

interface DailyReport {
  level: string;
  daily_report: string;
  medication: string;
  diet: string;
  date: string;
  cached?: boolean;
}

export function ProfileSection() {
  const { user, logout } = useAuth();
  const [report, setReport] = useState<DailyReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadReport = async () => {
    if (!user) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetchApi("api/profile/daily-report");
      const data = await res.json();
      if (data?.ok && data?.level !== undefined) {
        setReport({
          level: data.level || "",
          daily_report: data.daily_report || "",
          medication: data.medication || "",
          diet: data.diet || "",
          date: data.date || "",
          cached: data.cached,
        });
      } else {
        setError("Could not load report");
      }
    } catch {
      setError("Failed to load daily report");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user) void loadReport();
  }, [user?.id]);

  if (!user) return null;

  return (
    <section id="profile" className="scroll-mt-20 py-8">
      <h2 className="text-2xl font-semibold text-foreground mb-4">Profile</h2>

      {/* User card */}
      <div className="rounded-xl border border-border bg-card p-6 shadow-sm max-w-2xl mb-6">
        <div className="flex flex-col sm:flex-row items-center sm:items-start gap-4">
          {user.picture ? (
            <img
              src={user.picture}
              alt=""
              className="h-20 w-20 rounded-full border-2 border-border object-cover"
              referrerPolicy="no-referrer"
            />
          ) : (
            <div className="h-20 w-20 rounded-full border-2 border-border bg-muted flex items-center justify-center">
              <User className="h-10 w-10 text-muted-foreground" />
            </div>
          )}
          <div className="flex-1 text-center sm:text-left space-y-1">
            <p className="font-medium text-foreground text-lg">
              {user.name || "Signed-in user"}
            </p>
            {user.email && (
              <p className="text-muted-foreground flex items-center justify-center sm:justify-start gap-1.5">
                <Mail className="h-4 w-4 shrink-0" />
                {user.email}
              </p>
            )}
          </div>
          <Button variant="outline" className="gap-2 shrink-0" onClick={() => logout()}>
            <LogOut className="h-4 w-4" />
            Sign out
          </Button>
        </div>
      </div>

      {/* Daily health report – hover-effect grid */}
      <div className="w-full max-w-7xl mx-auto">
        <div className="flex items-center justify-between gap-2 mb-2">
          <h3 className="text-lg font-semibold text-foreground flex items-center gap-2">
            <FileText className="h-5 w-5" />
            Daily health report
            {report?.date && (
              <span className="text-sm font-normal text-muted-foreground">— {report.date}</span>
            )}
          </h3>
          <Button
            variant="ghost"
            size="sm"
            onClick={loadReport}
            disabled={loading}
            className="gap-1.5"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>

        {loading && !report && (
          <p className="text-muted-foreground py-10">Loading your report…</p>
        )}
        {error && (
          <p className="text-destructive text-sm py-4">{error}</p>
        )}
        {report && !loading && (
          <FeaturesSectionWithHoverEffects
            features={[
              {
                title: "Your current level",
                description: report.level + (report.date ? `\n\nReport for ${report.date}` : ""),
                icon: <Activity className="size-8" />,
              },
              {
                title: "Today’s report",
                description: report.daily_report || "Complete an assessment to get a personalized daily summary.",
                icon: <FileText className="size-8" />,
              },
              {
                title: "Medication & lifestyle",
                description: report.medication || "Consult your doctor for medication and lifestyle advice.",
                icon: <Pill className="size-8" />,
              },
              {
                title: "Diet",
                description: report.diet || "DASH-style diet and low sodium are generally recommended for heart health.",
                icon: <Utensils className="size-8" />,
              },
            ]}
            className="!py-6 !max-w-none"
          />
        )}
        {!report && !loading && !error && user && (
          <p className="text-muted-foreground text-sm py-10">
            Complete an assessment to get a personalized daily report, medication, and diet plan.
          </p>
        )}
      </div>
    </section>
  );
}
