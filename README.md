# Hypertension Prediction

## Project structure

- `app.py` – Flask application backend
- `templates/` – HTML templates (e.g. `index.html` – landing page)
- `static/` – CSS, JS, images (`style.css` – application styling)
- `logreg_model.pkl` – Trained model file
- `datasets/` – `patient_data.csv` (raw), `patient_data_cleaned.csv` (after running data prep)

## Activity 1.2: Data preparation (Anaconda)

1. Open **Anaconda Prompt** (or a terminal with `conda`).
2. Go to the project folder:
   ```bash
   cd "path\to\HYPERTENSION PREDECTION"
   ```
3. Install dependencies if needed:
   ```bash
   pip install pandas numpy
   ```
4. Run the data preparation script:
   ```bash
   python data_preparation.py
   ```
   This loads `datasets/patient_data.csv`, applies cleaning (missing values check, rename C→Gender, fix inconsistencies, remove duplicates), and saves `datasets/patient_data_cleaned.csv`.

Or use the Jupyter notebook:

1. Start Jupyter from the project folder:
   ```bash
   jupyter notebook
   ```
2. Open `notebooks/activity_1_2_data_preparation.ipynb` and run all cells.

## Run everything in one notebook

Open **`notebooks/hypertension_prediction_full_pipeline.ipynb`** and run all cells. It runs:

- **Milestone 1:** Data preparation (load, clean, save `patient_data_cleaned.csv`)
- **Milestone 2:** EDA (Gender, Stages, BP correlation, TakeMedication vs Severity, Age vs Stages, pairplot)
- **Milestone 3:** Encode, split, train 7 models, compare
- **Milestone 4:** Model comparison table, overfitting rationale, Logistic Regression KPIs
- **Deployment:** Save `logreg_model.pkl` for the Flask app

Then run the Flask app: `python app.py`.

## Google Sign-In and MongoDB Atlas

- **Google Sign-In:** The app uses Google Identity Services (GSI). Set `GOOGLE_CLIENT_ID` in the project `.env` (same value for backend token verification). In the frontend, copy `frontend/.env.example` to `frontend/.env.local` and set `VITE_GOOGLE_CLIENT_ID` to the same client ID so the “Sign in with Google” button works.
- **MongoDB Atlas:** User data (after Google sign-in) is stored in MongoDB Atlas.
  1. Create a free cluster at [https://cloud.mongodb.com](https://cloud.mongodb.com).
  2. Create a database user (Database Access → Add New Database User) and note username/password.
  3. In Network Access, allow your IP (or `0.0.0.0/0` for dev only).
  4. Get the connection string: Clusters → Connect → “Drivers” → copy the URI (e.g. `mongodb+srv://USER:PASSWORD@CLUSTER.mongodb.net/`).
  5. In the project root `.env`, set:
     - `MONGODB_URI=mongodb+srv://USER:PASSWORD@CLUSTER.mongodb.net/`
     - Optionally `MONGODB_DB_NAME=hypertension_app` (default).
  The app uses the `users` collection; documents include `google_id`, `email`, `name`, `picture`, `last_login`, `created_at`, `updated_at`.

## React frontend (main page hero)

The **main page** can be the React hero component instead of the Flask form.

- **Stack:** Vite + React + TypeScript + Tailwind CSS; components in `frontend/src/components/ui/`.
- **Setup:**
  ```bash
  cd frontend
  npm install
  cp .env.example .env.local
  npm run dev
  ```
  Open the URL shown (e.g. http://localhost:5173). The hero is the main page content. Sign in with Google appears in the header when `VITE_GOOGLE_CLIENT_ID` is set.
- **Build:** `npm run build` → output in `frontend/dist/`.
- See **`frontend/README.md`** for shadcn setup and component paths.
