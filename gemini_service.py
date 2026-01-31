"""
Gemini LLM service for hypertension: user data → dataset → LLM → medication, diet, lifestyle suggestions.
"""
import os
from datetime import datetime
import pandas as pd

# Optional: load .env so GEMINI_API_KEY can be set in .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

USER_SUBMISSIONS_PATH = os.path.join(os.path.dirname(__file__), "datasets", "user_submissions.csv")
CLEANED_DATASET_PATH = os.path.join(os.path.dirname(__file__), "datasets", "patient_data_cleaned.csv")

FEATURE_COLUMNS = [
    "Gender", "Age", "History", "Patient", "TakeMedication", "Severity",
    "BreathShortness", "VisualChanges", "NoseBleeding", "Whendiagnoused",
    "Systolic", "Diastolic", "ControlledDiet",
]


def save_user_to_dataset(form_data: dict, predicted_stage: str) -> None:
    """Append user submission (form + predicted stage) to user_submissions.csv."""
    row = {k: form_data.get(k, "") for k in FEATURE_COLUMNS}
    row["Stages"] = predicted_stage
    row["SubmittedAt"] = datetime.utcnow().isoformat()
    df = pd.DataFrame([row])
    if os.path.exists(USER_SUBMISSIONS_PATH):
        df.to_csv(USER_SUBMISSIONS_PATH, mode="a", header=False, index=False)
    else:
        df.to_csv(USER_SUBMISSIONS_PATH, mode="w", header=True, index=False)


def get_dataset_context(max_rows: int = 50) -> str:
    """Load a sample from the cleaned dataset to give the LLM context about hypertension patterns."""
    if not os.path.exists(CLEANED_DATASET_PATH):
        return ""
    df = pd.read_csv(CLEANED_DATASET_PATH, nrows=max_rows)
    return df.to_string(index=False)


def get_gemini_suggestions(form_data: dict, predicted_stage: str, is_under_18: bool = False) -> str | None:
    """
    Send user info + dataset context to Gemini and return medication, diet, and lifestyle suggestions.
    Returns None if API key is missing or request fails.
    Uses the google-genai SDK (not the deprecated google-generativeai).
    If is_under_18, prompt asks for age-appropriate language and involving parent/guardian and pediatrician.
    """
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    try:
        from google import genai
        client = genai.Client(api_key=api_key)
    except Exception as e:
        print(f"Gemini setup error: {e}")
        return None

    dataset_context = get_dataset_context(30)
    user_summary = "\n".join(f"- {k}: {v}" for k, v in form_data.items())

    age_note = ""
    if is_under_18:
        age_note = (
            "IMPORTANT: The user is under 18. Use age-appropriate language. "
            "Emphasize that they should share results with a parent or guardian and consult a pediatrician or family doctor. "
            "Do not give adult-only medication advice without stressing professional guidance; focus on lifestyle and monitoring with family involvement."
        )

    prompt = f"""You are a helpful medical assistant for hypertension. Based on the following patient assessment and predicted hypertension stage, provide clear, practical suggestions. Do NOT diagnose or prescribe; recommend that the user consults a doctor for medication. Focus on:

1. **Medication** – General types that doctors often consider for this stage (e.g., ACE inhibitors, diuretics) and reminder to get a prescription.
2. **Diet** – DASH diet, sodium limit, potassium-rich foods, what to avoid.
3. **Lifestyle** – Exercise, stress, sleep, smoking/alcohol, weight.
4. **Monitoring** – How often to check BP, when to follow up with a doctor.

{f'{age_note}\n\n' if age_note else ''}Patient assessment:
{user_summary}

Predicted hypertension stage: {predicted_stage}

Optional context from similar cases in our dataset (for pattern awareness only):
{dataset_context[:2000] if dataset_context else "No dataset context."}

Respond in clear sections (Medication, Diet, Lifestyle, Monitoring). Keep it concise and actionable. Do not use markdown headings like ###. Always advise consulting a healthcare provider for diagnosis and prescriptions."""

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        if response and response.text:
            return response.text.strip()
    except Exception as e:
        print(f"Gemini API error: {e}")
    return None


def chat_with_llm(history: list[dict], user_message: str) -> str | None:
    """
    Multi-turn chat: send conversation history + new user message to Gemini, return model reply.
    history = [{"role": "user"|"model", "text": "..."}, ...]
    Returns None if API key missing or request fails.
    """
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    try:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=api_key)
    except Exception as e:
        print(f"Gemini chat setup error: {e}")
        return None

    # Build contents: prior turns + new user message
    contents = []
    for turn in history:
        role = "user" if turn.get("role") == "user" else "model"
        text = (turn.get("text") or "").strip()
        if text:
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message.strip())]))

    system_instruction = (
        "You are a helpful assistant for a hypertension and heart health app. "
        "Answer questions about blood pressure, diet (e.g. DASH), lifestyle, medications (in general terms; always advise seeing a doctor for prescriptions), and related health topics. "
        "Be concise, clear, and supportive. Do not diagnose or prescribe; recommend consulting a healthcare provider when appropriate."
    )

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents,
            config=types.GenerateContentConfig(system_instruction=system_instruction),
        )
        if response and response.text:
            return response.text.strip()
    except Exception as e:
        print(f"Gemini chat API error: {e}")
    return None


def get_daily_health_report(assessments: list[dict], today_date: str) -> dict | None:
    """
    Analyze user's past assessments and generate a daily health report with level, medication, and diet.
    assessments: list of dicts with stage_name, form_data, confidence, created_at.
    today_date: YYYY-MM-DD for "report for today".
    Returns dict with keys: level, daily_report, medication, diet; or None on error.
    """
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    try:
        from google import genai
        client = genai.Client(api_key=api_key)
    except Exception as e:
        print(f"Gemini daily report setup error: {e}")
        return None

    # Build summary of past assessments for context
    history_lines = []
    for i, a in enumerate(assessments[:20], 1):
        stage = a.get("stage_name") or "Unknown"
        conf = a.get("confidence")
        created = a.get("created_at", "")[:10] if a.get("created_at") else ""
        form = a.get("form_data") or {}
        bp = f"Systolic {form.get('Systolic', '')} / Diastolic {form.get('Diastolic', '')}" if form else ""
        history_lines.append(f"{i}. Date: {created} | Stage: {stage} | Confidence: {conf}% | {bp}")

    history_text = "\n".join(history_lines) if history_lines else "No past assessments yet."

    prompt = f"""You are a hypertension and heart-health assistant. Based on the user's PAST assessment history below, produce a DAILY health report for today ({today_date}).

**User's past assessments (newest first):**
{history_text}

**Tasks:**
1. **Current level** – From the most recent assessment, state the user's current hypertension level (e.g. NORMAL, HYPERTENSION Stage-1, Stage-2, HYPERTENSIVE CRISIS). If no assessments, say "No assessment yet".

2. **Daily report** – Write a short, personalized daily report (2–4 sentences) for {today_date}. Summarize trend (improving/stable/needs attention), today's focus, and one concrete action. Change the wording daily so it feels fresh.

3. **Medication & lifestyle** – Based on their level and history: general medication types doctors may consider (e.g. ACE inhibitors, diuretics), lifestyle (exercise, sleep, stress), and reminder to take meds if applicable. Always say to consult a doctor for prescriptions. Keep it actionable.

4. **Diet** – Personalized diet for their level: DASH-style, sodium limit, foods to include/avoid, sample meal ideas. Make it specific to their current level.

**Output format (use exactly these section headers):**
CURRENT_LEVEL: <one line>
DAILY_REPORT: <2-4 sentences>
MEDICATION_AND_LIFESTYLE: <concise bullets or short paragraphs>
DIET: <concise bullets or short paragraphs>

Do not diagnose or prescribe. Advise consulting a healthcare provider. Be supportive and clear."""

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        if not response or not response.text:
            return None
        text = response.text.strip()

        # Parse sections
        def extract_section(name: str) -> str:
            start = text.find(f"{name}:")
            if start == -1:
                return ""
            start += len(name) + 1
            end = text.find("\n\n", start)
            if end == -1:
                end = len(text)
            return text[start:end].strip()

        level = extract_section("CURRENT_LEVEL") or "No assessment yet"
        daily_report = extract_section("DAILY_REPORT") or ""
        medication = extract_section("MEDICATION_AND_LIFESTYLE") or ""
        diet = extract_section("DIET") or ""

        return {
            "level": level,
            "daily_report": daily_report,
            "medication": medication,
            "diet": diet,
        }
    except Exception as e:
        print(f"Gemini daily report API error: {e}")
        return None
