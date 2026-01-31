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


def get_gemini_suggestions(form_data: dict, predicted_stage: str) -> str | None:
    """
    Send user info + dataset context to Gemini and return medication, diet, and lifestyle suggestions.
    Returns None if API key is missing or request fails.
    Uses the google-genai SDK (not the deprecated google-generativeai).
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

    prompt = f"""You are a helpful medical assistant for hypertension. Based on the following patient assessment and predicted hypertension stage, provide clear, practical suggestions. Do NOT diagnose or prescribe; recommend that the user consults a doctor for medication. Focus on:

1. **Medication** – General types that doctors often consider for this stage (e.g., ACE inhibitors, diuretics) and reminder to get a prescription.
2. **Diet** – DASH diet, sodium limit, potassium-rich foods, what to avoid.
3. **Lifestyle** – Exercise, stress, sleep, smoking/alcohol, weight.
4. **Monitoring** – How often to check BP, when to follow up with a doctor.

Patient assessment:
{user_summary}

Predicted hypertension stage: {predicted_stage}

Optional context from similar cases in our dataset (for pattern awareness only):
{dataset_context[:2000] if dataset_context else "No dataset context."}

Respond in clear sections (Medication, Diet, Lifestyle, Monitoring). Keep it concise and actionable. Always advise consulting a healthcare provider for diagnosis and prescriptions."""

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
