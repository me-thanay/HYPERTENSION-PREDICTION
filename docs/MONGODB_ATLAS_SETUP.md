# MongoDB Atlas Setup for Hypertension App

The app stores **users** (from Google Sign-In) and **assessments** (when a signed-in user submits the form) in MongoDB Atlas.

## 1. Create a MongoDB Atlas account and cluster

1. Go to [https://cloud.mongodb.com](https://cloud.mongodb.com) and sign up or log in.
2. Click **Build a Database** → choose **M0 FREE** (shared).
3. Pick a cloud provider and region, then **Create**.
4. Create a database user:
   - **Database Access** → **Add New Database User**
   - Choose **Password** auth, set username and password (save them).
   - User privileges: **Atlas admin** or **Read and write to any database**.
5. Allow network access:
   - **Network Access** → **Add IP Address**
   - For local dev: **Allow Access from Anywhere** (`0.0.0.0/0`).
   - For production, add only your server IP(s).

## 2. Get the connection string

1. In the Atlas dashboard, click **Connect** on your cluster.
2. Choose **Connect your application** → **Driver: Python**, **Version: 3.12 or later**.
3. Copy the connection string. It looks like:
   ```text
   mongodb+srv://<username>:<password>@<cluster>.mongodb.net/
   ```
4. Replace `<username>` and `<password>` with your database user and password (URL-encode special characters in the password).

## 3. Configure the app

**Backend (project root `.env`):**

```env
MONGODB_URI=mongodb+srv://YOUR_USER:YOUR_PASSWORD@YOUR_CLUSTER.mongodb.net/
MONGODB_DB_NAME=hypertension_app
```

The app will use database `hypertension_app` and create these collections automatically when data is written:

- **users** – Google Sign-In profile (google_id, email, name, picture, last_login, etc.)
- **assessments** – One document per assessment when the user is signed in (user_id, form_data, stage_name, confidence, recommendation, gemini_suggestions, created_at)

## 4. Google Sign-In (already configured)

- **Backend:** Set `GOOGLE_CLIENT_ID` in `.env` (same as your OAuth 2.0 Client ID from Google Cloud Console).
- **Frontend:** Set `VITE_GOOGLE_CLIENT_ID` in `frontend/.env` or `frontend/.env.local` so the Google button works.

If `MONGODB_URI` is not set, the app still runs; Google Sign-In will work (session only), but users and assessments will not be stored in MongoDB.
