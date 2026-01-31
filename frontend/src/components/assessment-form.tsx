import { useState } from "react";
import { Button } from "@/components/ui/button";
import { LevelScaleChart } from "@/components/ui/level-scale-chart";
import { useAuth } from "@/contexts/AuthContext";
import { fetchApi, apiUrl } from "@/lib/api";
import { cn } from "@/lib/utils";
import {
  ClipboardList,
  Loader2,
  AlertCircle,
  Sparkles,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  Pill,
  Utensils,
  Activity,
  Stethoscope,
  UserCheck,
  UserPlus,
} from "lucide-react";

export type FormData = Record<string, string>;

/** Form options aligned with training data (patient_data_cleaned.csv). Each user's data is stored in MongoDB by their Google sign-in. */
const FIELD_OPTIONS: Record<string, { label: string; value: string }[]> = {
  Gender: [
    { label: "Male", value: "Male" },
    { label: "Female", value: "Female" },
  ],
  Age: [
    { label: "Under 18 years", value: "Under 18" },
    { label: "18–34 years", value: "18-34" },
    { label: "35–50 years", value: "35-50" },
    { label: "51–64 years", value: "51-64" },
    { label: "65+ years", value: "65+" },
  ],
  History: [
    { label: "Yes", value: "Yes" },
    { label: "No", value: "No" },
  ],
  Patient: [
    { label: "Yes", value: "Yes" },
    { label: "No", value: "No" },
  ],
  TakeMedication: [
    { label: "Yes", value: "Yes" },
    { label: "No", value: "No" },
  ],
  Severity: [
    { label: "Mild", value: "Mild" },
    { label: "Moderate", value: "Moderate" },
    { label: "Severe", value: "Severe" },
  ],
  BreathShortness: [
    { label: "Yes", value: "Yes" },
    { label: "No", value: "No" },
  ],
  VisualChanges: [
    { label: "Yes", value: "Yes" },
    { label: "No", value: "No" },
  ],
  NoseBleeding: [
    { label: "Yes", value: "Yes" },
    { label: "No", value: "No" },
  ],
  Whendiagnoused: [
    { label: "Less than 1 year", value: "<1 Year" },
    { label: "1 – 5 years", value: "1 - 5 Years" },
    { label: "More than 5 years", value: ">5 Years" },
  ],
  Systolic: [
    { label: "100 – 110 mmHg", value: "100 - 110" },
    { label: "111 – 120 mmHg", value: "111 - 120" },
    { label: "121 – 130 mmHg", value: "121-130" },
    { label: "130+ mmHg", value: "130+" },
  ],
  Diastolic: [
    { label: "81 – 90 mmHg", value: "81 - 90" },
    { label: "91 – 100 mmHg", value: "91 - 100" },
    { label: "100+ mmHg", value: "100+" },
  ],
  ControlledDiet: [
    { label: "Yes", value: "Yes" },
    { label: "No", value: "No" },
  ],
};

const FIELDS = [
  "Gender",
  "Age",
  "History",
  "Patient",
  "TakeMedication",
  "Severity",
  "BreathShortness",
  "VisualChanges",
  "NoseBleeding",
  "Whendiagnoused",
  "Systolic",
  "Diastolic",
  "ControlledDiet",
];

const LABELS: Record<string, string> = {
  Gender: "Gender",
  Age: "Age",
  History: "Family history",
  Patient: "Current patient",
  TakeMedication: "Take medication",
  Severity: "Severity",
  BreathShortness: "Shortness of breath",
  VisualChanges: "Visual changes",
  NoseBleeding: "Nose bleeding",
  Whendiagnoused: "When diagnosed",
  Systolic: "Systolic BP",
  Diastolic: "Diastolic BP",
  ControlledDiet: "Controlled diet",
};

type Recommendation = {
  title: string;
  description: string;
  actions: string[];
  priority: string;
};

type Result = {
  ok: boolean;
  error?: string;
  prediction_text?: string;
  result_color?: string;
  confidence?: number;
  recommendation?: Recommendation;
  gemini_suggestions?: string | null;
};

const initialForm: FormData = Object.fromEntries(
  FIELDS.map((f) => [f, ""])
);

const GEMINI_SECTION_ICONS: Record<string, React.ReactNode> = {
  Medication: <Pill className="size-5 text-primary" />,
  Diet: <Utensils className="size-5 text-primary" />,
  Lifestyle: <Activity className="size-5 text-primary" />,
  Monitoring: <Stethoscope className="size-5 text-primary" />,
};

/** Strip markdown and clutter from Gemini content (###, **, etc.). */
function cleanGeminiContent(raw: string): string {
  return raw
    .replace(/#{1,6}\s*/g, "")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/\*([^*]+)\*/g, "$1")
    .replace(/_{1,2}([^_]+)_{1,2}/g, "$1")
    .replace(/\s*###+\s*/g, " ")
    .replace(/\s*##+\s*/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

/** Parse Gemini text into sections (Medication, Diet, Lifestyle, Monitoring). */
function parseGeminiSections(text: string): { title: string; content: string; icon: React.ReactNode }[] {
  const order = ["Medication", "Diet", "Lifestyle", "Monitoring"];
  const result: { title: string; content: string; icon: React.ReactNode }[] = [];
  const normalized = text.replace(/\*\*([^*]+)\*\*/g, "$1");
  for (let i = 0; i < order.length; i++) {
    const title = order[i];
    const nextTitle = order[i + 1];
    const titleRe = new RegExp(`\\d*\\.?\\s*${title}[–—:\\s]*`, "i");
    const idx = normalized.search(titleRe);
    if (idx < 0) continue;
    const start = idx + (normalized.match(titleRe)?.[0]?.length ?? title.length);
    const nextIdx = nextTitle
      ? normalized.search(new RegExp(`\\d*\\.?\\s*${nextTitle}[–—:\\s]*`, "i"))
      : -1;
    const end = nextIdx >= 0 ? nextIdx : normalized.length;
    const rawContent = (end > start ? normalized.slice(start, end) : normalized.slice(start))
      .trim()
      .replace(/\n{2,}/g, "\n\n");
    const content = cleanGeminiContent(rawContent);
    if (content) {
      result.push({
        title,
        content,
        icon: GEMINI_SECTION_ICONS[title] ?? <Sparkles className="size-5 text-primary" />,
      });
    }
  }
  if (result.length === 0) {
    result.push({
      title: "Recommendations",
      content: cleanGeminiContent(text),
      icon: <Sparkles className="size-5 text-primary" />,
    });
  }
  return result;
}

/** Render section content with clear hierarchy: lead paragraph, subheadings, bullets. */
function SectionContent({ content }: { content: string }) {
  const blocks = content.split(/\n\n+/).filter(Boolean);
  return (
    <div className="space-y-5 text-sm">
      {blocks.map((block, i) => {
        const lines = block.split("\n").filter(Boolean);
        const firstLine = lines[0] ?? "";
        const isSubheading = firstLine.endsWith(":") && firstLine.length < 60;
        const isFirstBlock = i === 0;
        return (
          <div key={i} className={isFirstBlock ? "space-y-3" : "space-y-2"}>
            {isSubheading ? (
              <>
                <p className="font-semibold text-foreground text-base">{firstLine}</p>
                {lines.slice(1).length > 0 && (
                  <ul className="list-none space-y-2 pl-0 text-muted-foreground">
                    {lines.slice(1).map((line, j) => (
                      <li key={j} className="flex gap-2.5">
                        <span className="text-primary mt-0.5 shrink-0 font-medium">•</span>
                        <span className="leading-relaxed">{line.replace(/^[-•]\s*/, "")}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </>
            ) : (
              <>
                {lines.map((line, j) => {
                  const trimmed = line.replace(/^[-•]\s*/, "");
                  const isBullet = /^[-•]\s/.test(line) || (j > 0 && trimmed.length > 0);
                  const isLead = isFirstBlock && j === 0 && !isBullet && trimmed.length > 20;
                  return isBullet ? (
                    <div key={j} className="flex gap-2.5 pl-0">
                      <span className="text-primary shrink-0 mt-0.5 font-medium">•</span>
                      <span className="text-muted-foreground leading-relaxed">{trimmed}</span>
                    </div>
                  ) : (
                    <p
                      key={j}
                      className={
                        isLead
                          ? "text-foreground font-medium leading-relaxed"
                          : "text-muted-foreground leading-relaxed"
                      }
                    >
                      {trimmed}
                    </p>
                  );
                })}
              </>
            )}
          </div>
        );
      })}
    </div>
  );
}

type SectionItem = { title: string; content: string; icon: React.ReactNode };

function AiRecommendationsAccordion({
  sections,
  isUnder18,
}: {
  sections: SectionItem[];
  isUnder18: boolean;
}) {
  const [openIndex, setOpenIndex] = useState<number | null>(0);

  return (
    <div className="space-y-3">
      <div className="flex flex-col gap-2">
        <h4 className="text-lg font-semibold text-foreground flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-primary" />
          AI-Personalized Recommendations
        </h4>
        <p className="text-xs text-muted-foreground">
          General guidance only. Consult a doctor for diagnosis and prescriptions. Open a section to read.
        </p>
        {isUnder18 && (
          <p className="text-xs text-amber-600 dark:text-amber-500 bg-amber-50 dark:bg-amber-950/30 rounded-md px-3 py-2 border border-amber-200 dark:border-amber-800">
            You selected under 18. These suggestions are for awareness only—please discuss with a parent or guardian and a healthcare provider.
          </p>
        )}
      </div>
      <div className="rounded-xl border border-border bg-card shadow-sm overflow-hidden">
        {sections.map((section, i) => {
          const isOpen = openIndex === i;
          return (
            <div
              key={section.title}
              className={cn(
                "border-b border-border last:border-b-0",
                isOpen && "bg-muted/30"
              )}
            >
              <button
                type="button"
                onClick={() => setOpenIndex(isOpen ? null : i)}
                className={cn(
                  "w-full flex items-center gap-3 px-4 py-3.5 text-left",
                  "hover:bg-muted/50 focus:outline-none focus:ring-2 focus:ring-inset focus:ring-primary/30",
                  "transition-colors"
                )}
              >
                <span className="flex items-center justify-center size-9 rounded-lg bg-primary/10 text-primary shrink-0">
                  {section.icon}
                </span>
                <span className="font-semibold text-foreground text-sm flex-1">
                  {section.title}
                </span>
                {isOpen ? (
                  <ChevronUp className="size-5 text-muted-foreground shrink-0" />
                ) : (
                  <ChevronDown className="size-5 text-muted-foreground shrink-0" />
                )}
              </button>
              {isOpen && (
                <div className="px-4 pb-4 pt-1 max-h-[min(60vh,420px)] overflow-y-auto">
                  <SectionContent content={section.content} />
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function AssessmentForm() {
  const { user } = useAuth();
  const [form, setForm] = useState<FormData>(initialForm);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null);

  const update = (field: string, value: string) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    setError(null);
    setResult(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setResult(null);
    const missing = FIELDS.filter((f) => !form[f]?.trim());
    if (missing.length) {
      setError(`Please fill: ${missing.map((f) => LABELS[f]).join(", ")}`);
      return;
    }
    setLoading(true);
    try {
      const res = await fetchApi("/api/predict", {
        method: "POST",
        body: JSON.stringify(form),
      });
      const data: Result = await res.json();
      setResult(data);
      if (!res.ok) {
        setError(data.error || "Request failed");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Network error");
      setResult({ ok: false, error: "Network error" });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* User-scoped data notice: assessments stored in MongoDB per Google sign-in */}
      {user ? (
        <div className="rounded-lg border border-border bg-primary/5 px-4 py-3 flex items-center gap-3 text-sm">
          <UserCheck className="h-5 w-5 text-primary shrink-0" />
          <span className="text-foreground">
            Signed in as <strong>{user.email}</strong>. Your assessments are saved to your account and used for your daily report.
          </span>
        </div>
      ) : (
        <div className="rounded-lg border border-border bg-muted/50 px-4 py-3 flex items-center gap-3 text-sm text-muted-foreground">
          <UserPlus className="h-5 w-5 shrink-0" />
          <span>
            <a href={apiUrl("api/auth/google")} className="text-primary font-medium hover:underline">Sign in with Google</a> to save your assessments to your account and get personalized daily reports.
          </span>
        </div>
      )}

      <div className="rounded-xl border bg-card p-6 shadow-sm">
        <h2 className="flex items-center gap-2 text-xl font-semibold text-foreground mb-2">
          <ClipboardList className="h-5 w-5 text-primary" />
          Patient Assessment
        </h2>
        <p className="text-sm text-muted-foreground mb-4">
          Complete all fields. Options match training data (age groups, BP ranges, etc.). When signed in, your data is stored in your account only.
        </p>
        <p className="text-xs text-muted-foreground mb-4 rounded-md bg-muted/50 px-3 py-2 border border-border/50">
          This tool is designed for adults (18+). If you are under 18, use results for awareness only and share them with a parent or guardian and a healthcare provider.
        </p>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {FIELDS.map((field) => (
              <div key={field} className="space-y-2">
                <label
                  htmlFor={field}
                  className="text-sm font-medium text-foreground"
                >
                  {LABELS[field]}
                </label>
                <select
                  id={field}
                  value={form[field]}
                  onChange={(e) => update(field, e.target.value)}
                  className={cn(
                    "w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background",
                    "focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2"
                  )}
                  required
                >
                  <option value="">Select</option>
                  {(FIELD_OPTIONS[field] ?? []).map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
                {field === "Age" && form[field] === "Under 18" && (
                  <p className="text-xs text-amber-600 dark:text-amber-500 bg-amber-50 dark:bg-amber-950/30 rounded-md px-2 py-1.5 border border-amber-200 dark:border-amber-800">
                    Recommendations are for awareness only. Please share results with a parent/guardian and a doctor.
                  </p>
                )}
              </div>
            ))}
          </div>
          {error && (
            <p className="text-sm text-destructive">{error}</p>
          )}
          <Button type="submit" disabled={loading} className="w-full sm:w-auto">
            {loading ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Assessing…
              </>
            ) : (
              "Get Assessment"
            )}
          </Button>
        </form>
      </div>

      {result?.ok && result.prediction_text && (
        <div className="space-y-6">
          {/* Level-wise chart and summary card */}
          <div className="rounded-xl border border-border bg-card p-6 shadow-sm overflow-hidden">
            <h3 className="text-lg font-semibold text-foreground mb-4 flex items-center gap-2">
              <AlertCircle className="h-5 w-5" style={{ color: result.result_color }} />
              Assessment result
            </h3>
            <LevelScaleChart
              predictionText={result.prediction_text}
              confidence={result.confidence ?? 0}
              className="mb-6"
            />
            <div
              className="rounded-lg px-4 py-3 text-center"
              style={{
                backgroundColor: `${result.result_color ?? "hsl(var(--muted))"}20`,
                borderLeft: `4px solid ${result.result_color ?? "hsl(var(--border))"}`,
              }}
            >
              <p className="text-base font-semibold text-foreground">
                {result.prediction_text}
              </p>
              {result.confidence != null && (
                <p className="text-xs text-muted-foreground mt-1">
                  Model confidence: {Math.round(result.confidence)}%
                </p>
              )}
            </div>
          </div>

          {/* Recommendation card */}
          {result.recommendation && (
            <div className="rounded-xl border border-border bg-card p-6 shadow-sm">
              <h4 className="text-sm font-semibold text-foreground mb-2 flex items-center gap-2">
                <ChevronRight className="h-4 w-4 text-primary" />
                {result.recommendation.title}
              </h4>
              <p className="text-sm text-muted-foreground mb-3">
                {result.recommendation.description}
              </p>
              <span
                className="inline-block px-2.5 py-1 rounded-md text-xs font-medium mb-4"
                style={{
                  backgroundColor: `${result.result_color ?? "hsl(var(--muted))"}25`,
                  color: result.result_color ?? "hsl(var(--foreground))",
                }}
              >
                {result.recommendation.priority}
              </span>
              <ul className="space-y-2">
                {result.recommendation.actions.map((a, i) => (
                  <li
                    key={i}
                    className="flex items-start gap-2 text-sm text-foreground"
                  >
                    <span
                      className="mt-1.5 size-1.5 rounded-full shrink-0"
                      style={{ backgroundColor: result.result_color ?? "hsl(var(--muted))" }}
                    />
                    <span>{a}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Gemini AI recommendations – accordion to handle plenty of content */}
          {result.gemini_suggestions && (() => {
            const sections = parseGeminiSections(result.gemini_suggestions);
            const isUnder18 = form.Age === "Under 18";
            return (
              <AiRecommendationsAccordion
                sections={sections}
                isUnder18={isUnder18}
              />
            );
          })()}
        </div>
      )}
    </div>
  );
}
