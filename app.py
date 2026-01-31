"""
Milestone 5: Model Deployment and Web Application
Hypertension Prediction – Flask app with persisted model.
Flow: user info → save to dataset → ML prediction → Gemini LLM → medication, diet, lifestyle suggestions.
"""
import os
import numpy as np
import pandas as pd
import joblib
from flask import Flask, render_template, request, flash, session, jsonify

from gemini_service import save_user_to_dataset, get_gemini_suggestions, chat_with_llm

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "your-secret-key-change-in-production")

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
    return val


@app.route("/")
def home():
    return render_template("index.html", prediction_text=None, result_color=None, recommendation=None, form_data=None, gemini_suggestions=None)


@app.route("/predict", methods=["POST"])
def predict():
    feature_columns = get_feature_columns()
    form_data = {}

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

    # Use saved encoder and model if available
    if pipeline and "encoder" in pipeline and "model" in pipeline and "label_encoder" in pipeline:
        enc = pipeline["encoder"]
        model = pipeline["model"]
        le = pipeline["label_encoder"]
        try:
            row = pd.DataFrame([form_data])
            # Ensure column order matches training
            row = row[feature_columns]
            X = enc.transform(row)
            pred = model.predict(X)[0]
            stage_name = le.inverse_transform([pred])[0]
            try:
                confidence = float(model.predict_proba(X)[0].max() * 100)
            except Exception:
                confidence = 85.0
        except Exception as e:
            flash(f"Prediction error: {str(e)}. Check that form values match training options.", "error")
            return render_template("index.html", form_data=form_data)
    else:
        # Dummy prediction when model not loaded
        import random
        pred = random.randint(0, 3)
        stage_name = STAGE_NAMES[pred] if pred < len(STAGE_NAMES) else "NORMAL"
        confidence = 87.5
        flash("Demo mode: Using simulated prediction. Train and save the model in Activity 3 for real predictions.", "info")

    result_color = COLOR_MAP.get(stage_name, "#6B7280")
    recommendation = RECOMMENDATIONS.get(stage_name, RECOMMENDATIONS["NORMAL"])

    # Save user submission to dataset (user info → dataset)
    try:
        save_user_to_dataset(form_data, stage_name)
    except Exception as e:
        print(f"Could not save to dataset: {e}")

    # Send user info + dataset context to Gemini for medication, diet, lifestyle suggestions
    gemini_suggestions = None
    try:
        gemini_suggestions = get_gemini_suggestions(form_data, stage_name)
    except Exception as e:
        print(f"Gemini suggestions error: {e}")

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


if __name__ == "__main__":
    app.run(debug=True)
