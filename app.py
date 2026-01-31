"""
Milestone 5: Model Deployment and Web Application
Hypertension Prediction – Flask app with persisted model.
Flow: user info → save to dataset → ML prediction → Gemini LLM → medication, diet, lifestyle suggestions.
Google Sign-In + MongoDB Atlas for user storage.
"""
import os
import numpy as np
import pandas as pd
import joblib
from flask import Flask, render_template, request, flash, session, jsonify, redirect
from flask_cors import CORS
from urllib.parse import urlencode

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
except ImportError:
    pass

from gemini_service import save_user_to_dataset, get_gemini_suggestions, chat_with_llm, get_daily_health_report
from db import upsert_user, get_user_by_google_id, save_assessment, get_assessments_by_user_id, get_daily_report, save_daily_report

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "your-secret-key-change-in-production")

# CORS: required for frontend (e.g. Vite on 5173) calling this API with credentials (cookies/session).
# Explicit methods/headers so preflight (OPTIONS) and POST for Google Sign-In succeed.
CORS(
    app,
    origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    supports_credentials=True,
    allow_headers=["Content-Type", "Authorization", "Accept"],
    methods=["GET", "POST", "OPTIONS", "PUT", "PATCH", "DELETE"],
    expose_headers=["Content-Type"],
)

# Load model and encoders (saved from Activity 3 notebook)
MODEL_PATH = os.path.join(os.path.dirname(__file__), "logreg_model.pkl")
pipeline = None
try:
    pipeline = joblib.load(MODEL_PATH)
    print("Model and encoders loaded from logreg_model.pkl")
except FileNotFoundError:
    print("Warning: logreg_model.pkl not found. Run Activity 3 notebook to train and save the model. Using dummy predictions.")

# Stage labels (from training) – used if pkl has label_encoder
STAGE_NAMES = ["NORMAL", "HYPERTENSION (Stage-1)", "HYPERTENSION (Stage-2)", "HYPERTENSIVE CRISIS"]

# Medical-grade color mapping by stage name
COLOR_MAP = {
    "NORMAL": "#10B981",
    "HYPERTENSION (Stage-1)": "#F59E0B",
    "HYPERTENSION (Stage-2)": "#F97316",
    "HYPERTENSIVE CRISIS": "#EF4444",
}

# Detailed medical recommendations by stage name
RECOMMENDATIONS = {
    "NORMAL": {
        "title": "Normal Blood Pressure",
        "description": "Your cardiovascular risk assessment indicates normal blood pressure levels.",
        "actions": [
            "Maintain current healthy lifestyle",
            "Regular physical activity (150 minutes/week)",
            "Continue balanced, low-sodium diet",
            "Annual blood pressure monitoring",
            "Regular health check-ups",
        ],
        "priority": "Low Risk",
    },
    "HYPERTENSION (Stage-1)": {
        "title": "Stage 1 Hypertension",
        "description": "Mild elevation detected requiring lifestyle modifications and medical consultation.",
        "actions": [
            "Schedule appointment with healthcare provider",
            "Implement DASH diet plan",
            "Increase physical activity gradually",
            "Monitor blood pressure bi-weekly",
            "Reduce sodium intake (<2300mg/day)",
            "Consider stress management techniques",
        ],
        "priority": "Moderate Risk",
    },
    "HYPERTENSION (Stage-2)": {
        "title": "Stage 2 Hypertension",
        "description": "Significant hypertension requiring immediate medical intervention and treatment.",
        "actions": [
            "URGENT: Consult physician within 1–2 days",
            "Likely medication therapy required",
            "Comprehensive cardiovascular assessment",
            "Daily blood pressure monitoring",
            "Strict dietary sodium restriction",
            "Lifestyle modification counseling",
        ],
        "priority": "High Risk",
    },
    "HYPERTENSIVE CRISIS": {
        "title": "Hypertensive Crisis",
        "description": "CRITICAL: Dangerously elevated blood pressure requiring emergency medical care.",
        "actions": [
            "EMERGENCY: Seek immediate medical attention",
            "Call 911 if experiencing symptoms",
            "Do not delay treatment",
            "Monitor for stroke/heart attack signs",
        ],
        "priority": "Critical",
    },
}


def get_feature_columns():
    """Return list of feature names in order expected by the encoder."""
    if pipeline and "feature_columns" in pipeline:
        return pipeline["feature_columns"]
    return [
        "Gender", "Age", "History", "Patient", "TakeMedication", "Severity",
        "BreathShortness", "VisualChanges", "NoseBleeding", "Whendiagnoused",
        "Systolic", "Diastolic", "ControlledDiet",
    ]


def normalize_form_value(val):
    """Normalize form values to match training data (e.g. strip, fix Sever -> Severe)."""
    if val is None or not isinstance(val, str):
        return val
    val = val.strip()
    if val == "Sever":
        return "Severe"
    if val == "121- 130":
        return "121-130"
    # Model was trained on 18+; map Under 18 to 18-34 for prediction (pediatric use a doctor)
    if val == "Under 18":
        return "18-34"
    return val


@app.route("/")
def home():
    """Redirect to the React frontend; do not serve the old HTML form."""
    return redirect(FRONTEND_URL)


@app.route("/predict", methods=["POST"])
def predict():
    feature_columns = get_feature_columns()
    form_data = {}
    raw_age = (request.form.get("Age") or "").strip()

    if request.method != "POST":
        return render_template("index.html", form_data=form_data)

    # Collect and validate required fields
    for field in feature_columns:
        value = request.form.get(field) or request.form.get("whendiagnoused" if field == "Whendiagnoused" else None)
        value = normalize_form_value(value)
        if not value:
            flash(f"Please complete all required fields: {field}", "error")
            return render_template("index.html", form_data=request.form)
        form_data[field] = value

    try:
        stage_name, confidence, recommendation, gemini_suggestions = _run_prediction(form_data, raw_age=raw_age)
    except ValueError as e:
        flash(f"Prediction error: {e}. Check that form values match training options.", "error")
        return render_template("index.html", form_data=form_data)
    if not pipeline or "model" not in pipeline:
        flash("Demo mode: Using simulated prediction. Train and save the model in Activity 3 for real predictions.", "info")

    result_color = COLOR_MAP.get(stage_name, "#6B7280")

    return render_template(
        "index.html",
        prediction_text=stage_name,
        result_color=result_color,
        confidence=round(confidence, 1),
        recommendation=recommendation,
        form_data=form_data,
        gemini_suggestions=gemini_suggestions,
    )


# Chat: keep last N turns to avoid token limits
CHAT_HISTORY_LIMIT = 20


@app.route("/chat", methods=["POST"])
def chat():
    """Accept user message, call LLM with conversation history, return reply."""
    data = request.get_json() or {}
    user_message = (data.get("message") or "").strip()
    if not user_message:
        return jsonify({"ok": False, "error": "Message is required", "response": None}), 400

    chat_history = session.get("chat_history") or []
    reply = chat_with_llm(chat_history, user_message)

    if reply is None:
        return jsonify({
            "ok": False,
            "error": "Could not get a response. Check that GEMINI_API_KEY is set.",
            "response": None,
        }), 503

    # Append user message and model reply to history; cap length
    chat_history.append({"role": "user", "text": user_message})
    chat_history.append({"role": "model", "text": reply})
    if len(chat_history) > CHAT_HISTORY_LIMIT * 2:
        chat_history = chat_history[-CHAT_HISTORY_LIMIT * 2 :]
    session["chat_history"] = chat_history

    return jsonify({"ok": True, "error": None, "response": reply})


@app.route("/chat/clear", methods=["POST"])
def chat_clear():
    """Clear conversation history for this session."""
    session["chat_history"] = []
    return jsonify({"ok": True})


def _run_prediction(form_data, raw_age=None):
    """Run ML prediction and optional Gemini. Returns (stage_name, confidence, recommendation, gemini_suggestions)."""
    feature_columns = get_feature_columns()
    if pipeline and "encoder" in pipeline and "model" in pipeline and "label_encoder" in pipeline:
        enc = pipeline["encoder"]
        model = pipeline["model"]
        le = pipeline["label_encoder"]
        try:
            row = pd.DataFrame([form_data])
            row = row[feature_columns]
            X = enc.transform(row)
            pred = model.predict(X)[0]
            stage_name = le.inverse_transform([pred])[0]
            try:
                confidence = float(model.predict_proba(X)[0].max() * 100)
            except Exception:
                confidence = 85.0
        except Exception as e:
            raise ValueError(str(e))
    else:
        import random
        pred = random.randint(0, 3)
        stage_name = STAGE_NAMES[pred] if pred < len(STAGE_NAMES) else "NORMAL"
        confidence = 87.5
    result_color = COLOR_MAP.get(stage_name, "#6B7280")
    recommendation = RECOMMENDATIONS.get(stage_name, RECOMMENDATIONS["NORMAL"])
    try:
        save_user_to_dataset(form_data, stage_name)
    except Exception as e:
        print(f"Could not save to dataset: {e}")
    gemini_suggestions = None
    is_under_18 = (raw_age or "").strip().lower() == "under 18"
    try:
        gemini_suggestions = get_gemini_suggestions(form_data, stage_name, is_under_18=is_under_18)
    except Exception as e:
        print(f"Gemini suggestions error: {e}")
    return stage_name, confidence, recommendation, gemini_suggestions


@app.route("/api/predict", methods=["POST"])
def api_predict():
    """JSON API for prediction (for React frontend). Accepts JSON body with same field names as form."""
    feature_columns = get_feature_columns()
    data = request.get_json() or {}
    raw_age = (data.get("Age") or "").strip()
    form_data = {}
    for field in feature_columns:
        value = data.get(field) or (data.get("Whendiagnoused") if field == "Whendiagnoused" else None)
        value = normalize_form_value(str(value).strip() if value is not None else "")
        if not value:
            return jsonify({"ok": False, "error": f"Missing or invalid field: {field}"}), 400
        form_data[field] = value
    try:
        stage_name, confidence, recommendation, gemini_suggestions = _run_prediction(form_data, raw_age=raw_age)
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    result_color = COLOR_MAP.get(stage_name, "#6B7280")
    # Store in MongoDB when user is signed in
    user_id = session.get("user_id")
    if user_id:
        save_assessment(
            user_id,
            form_data,
            stage_name,
            round(confidence, 1),
            recommendation,
            gemini_suggestions,
        )
    return jsonify({
        "ok": True,
        "prediction_text": stage_name,
        "result_color": result_color,
        "confidence": round(confidence, 1),
        "recommendation": recommendation,
        "gemini_suggestions": gemini_suggestions,
    })


GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
FRONTEND_URL = (os.environ.get("FRONTEND_URL", "http://localhost:5173") or "http://localhost:5173").rstrip("/")


# ---- Redirect-based Google Sign-In (no FedCM/CORS popup) ----
# Use this exact URI in Google Console → Credentials → your OAuth client → Authorized redirect URIs
REDIRECT_URI = f"{FRONTEND_URL}/api/auth/google/callback"


@app.route("/api/auth/redirect-uri", methods=["GET"])
def api_auth_redirect_uri():
    """Return the exact redirect_uri to add in Google Console (fixes redirect_uri_mismatch)."""
    return jsonify({"redirect_uri": REDIRECT_URI})


@app.route("/api/auth/google", methods=["GET"])
def api_auth_google_redirect():
    """Redirect user to Google sign-in. Callback URL is frontend origin so session cookie is same-origin."""
    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        return jsonify({"ok": False, "error": "Google OAuth not configured"}), 503
    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "consent",
    }
    return redirect("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params))


@app.route("/api/auth/google/callback", methods=["GET"])
def api_auth_google_callback():
    """Exchange code for tokens, verify, set session, redirect to frontend."""
    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        return redirect(f"{FRONTEND_URL}/?error=oauth_not_configured")
    code = (request.args.get("code") or "").strip()
    if not code:
        return redirect(f"{FRONTEND_URL}/?error=missing_code")
    import requests as req_lib
    try:
        r = req_lib.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": REDIRECT_URI,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=10,
        )
        r.raise_for_status()
        data = r.json()
    except Exception:
        return redirect(f"{FRONTEND_URL}/?error=token_exchange_failed")
    id_token_jwt = (data.get("id_token") or "").strip()
    if not id_token_jwt:
        return redirect(f"{FRONTEND_URL}/?error=no_id_token")
    try:
        from google.oauth2 import id_token
        from google.auth.transport import requests as google_requests
        req = google_requests.Request()
        # Verify signature and issuer; audience=None then we check aud ourselves (handles single or list)
        idinfo = id_token.verify_oauth2_token(
            id_token_jwt,
            req,
            audience=None,
            clock_skew_in_seconds=60,
        )
        aud = idinfo.get("aud")
        allowed = [GOOGLE_CLIENT_ID]
        if isinstance(aud, list):
            if not any(a in allowed for a in aud):
                print(f"[OAuth callback] Token audience {aud} not in {allowed}")
                return redirect(f"{FRONTEND_URL}/?error=invalid_token")
        elif aud not in allowed:
            print(f"[OAuth callback] Token audience {aud} not in {allowed}")
            return redirect(f"{FRONTEND_URL}/?error=invalid_token")
    except ValueError as e:
        print(f"[OAuth callback] ID token verification failed (ValueError): {e}")
        return redirect(f"{FRONTEND_URL}/?error=invalid_token")
    except Exception as e:
        print(f"[OAuth callback] ID token verification failed: {type(e).__name__}: {e}")
        return redirect(f"{FRONTEND_URL}/?error=invalid_token")
    google_id = idinfo.get("sub")
    email = idinfo.get("email") or ""
    name = idinfo.get("name") or ""
    picture = idinfo.get("picture") or ""
    user = upsert_user(google_id, email, name, picture)
    if not user:
        # MongoDB failed (connection, .env, or permission) – still sign in with session-only user
        print("[OAuth callback] MongoDB upsert_user failed; signing in with session-only user.")
        user_id = f"google_{google_id}"
    else:
        user_id = user.get("id")
    session["user_id"] = user_id
    session["google_id"] = google_id
    session["user_email"] = email
    session["user_name"] = name
    session["user_picture"] = picture
    return redirect(f"{FRONTEND_URL}/#profile")


@app.route("/api/auth/google", methods=["POST"])
def api_auth_google():
    """Verify Google ID token, store/update user in MongoDB, set session."""
    data = request.get_json() or {}
    id_token = (data.get("credential") or data.get("id_token") or "").strip()
    if not id_token:
        return jsonify({"ok": False, "error": "Missing credential or id_token"}), 400
    if not GOOGLE_CLIENT_ID:
        return jsonify({"ok": False, "error": "GOOGLE_CLIENT_ID not configured"}), 503
    try:
        from google.oauth2 import id_token
        from google.auth.transport import requests as google_requests
        idinfo = id_token.verify_oauth2_token(
            id_token,
            google_requests.Request(),
            GOOGLE_CLIENT_ID,
        )
        google_id = idinfo.get("sub")
        email = idinfo.get("email") or ""
        name = idinfo.get("name") or ""
        picture = idinfo.get("picture") or ""
    except Exception as e:
        return jsonify({"ok": False, "error": "Invalid token"}), 401
    user = upsert_user(google_id, email, name, picture)
    if not user:
        return jsonify({"ok": False, "error": "Failed to save user"}), 503
    session["user_id"] = user.get("id")
    session["google_id"] = google_id
    session["user_email"] = email
    session["user_name"] = name
    session["user_picture"] = picture
    return jsonify({
        "ok": True,
        "user": {
            "id": user.get("id"),
            "email": email,
            "name": name,
            "picture": picture,
        },
    })


@app.route("/api/auth/me", methods=["GET"])
def api_auth_me():
    """Return current user from session."""
    if not session.get("user_id"):
        return jsonify({"ok": False, "user": None}), 200
    return jsonify({
        "ok": True,
        "user": {
            "id": session.get("user_id"),
            "email": session.get("user_email"),
            "name": session.get("user_name"),
            "picture": session.get("user_picture"),
        },
    })


@app.route("/api/auth/logout", methods=["POST"])
def api_auth_logout():
    """Clear session (sign out)."""
    session.clear()
    return jsonify({"ok": True})


@app.route("/api/profile/assessments", methods=["GET"])
def api_profile_assessments():
    """Return only the current user's assessments (user-scoped; session user_id)."""
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"ok": False, "error": "Not signed in", "assessments": []}), 200
    assessments = get_assessments_by_user_id(user_id, limit=50)
    return jsonify({"ok": True, "assessments": assessments})


@app.route("/api/profile/daily-report", methods=["GET"])
def api_profile_daily_report():
    """
    Return user's daily health report: level, daily_report, medication, diet.
    Cached per user per day; regenerates with Gemini if not cached.
    """
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"ok": False, "error": "Not signed in"}), 401

    from datetime import date
    today = date.today().isoformat()

    cached = get_daily_report(user_id, today)
    if cached:
        return jsonify({
            "ok": True,
            "level": cached.get("level", ""),
            "daily_report": cached.get("daily_report", ""),
            "medication": cached.get("medication", ""),
            "diet": cached.get("diet", ""),
            "date": today,
            "cached": True,
        })

    assessments = get_assessments_by_user_id(user_id, limit=30)
    report = get_daily_health_report(assessments, today)
    if not report:
        return jsonify({
            "ok": True,
            "level": "No assessment yet",
            "daily_report": "Complete an assessment to get a personalized daily report.",
            "medication": "Consult your doctor for medication advice.",
            "diet": "A DASH-style diet and low sodium are generally recommended for heart health.",
            "date": today,
            "cached": False,
        })

    save_daily_report(
        user_id,
        today,
        report.get("level", ""),
        report.get("daily_report", ""),
        report.get("medication", ""),
        report.get("diet", ""),
    )
    return jsonify({
        "ok": True,
        "level": report.get("level", ""),
        "daily_report": report.get("daily_report", ""),
        "medication": report.get("medication", ""),
        "diet": report.get("diet", ""),
        "date": today,
        "cached": False,
    })


if __name__ == "__main__":
    app.run(debug=True)
