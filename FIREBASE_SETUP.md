# Firebase Authentication Setup Guide

This guide will help you set up Firebase Authentication for the FIZI Fitness Trainer application.

## Step 1: Create a Firebase Project

1. Go to [Firebase Console](https://console.firebase.google.com/)
2. Click "Add project" or "Create a project"
3. Enter project name: `FIZI Fitness Trainer` (or your preferred name)
4. Follow the setup wizard (you can disable Google Analytics if not needed)

## Step 2: Enable Authentication Methods

1. In Firebase Console, go to **Build > Authentication**
2. Click "Get started" if this is your first time
3. Go to the **Sign-in method** tab
4. Enable the following providers:
   - **Email/Password**: Click, toggle "Enable", and Save
   - **Google**: Click, toggle "Enable", enter support email, and Save

## Step 3: Get Firebase Configuration for Frontend

1. In Firebase Console, go to **Project Settings** (gear icon)
2. Scroll down to "Your apps" section
3. Click the **Web** icon (`</>`) to add a web app
4. Register app with nickname: `FIZI Web App`
5. Copy the `firebaseConfig` object
6. Create a `.env` file in the `frontend` folder with these values:

```env
VITE_FIREBASE_API_KEY=your_api_key_here
VITE_FIREBASE_AUTH_DOMAIN=your_project_id.firebaseapp.com
VITE_FIREBASE_PROJECT_ID=your_project_id
VITE_FIREBASE_STORAGE_BUCKET=your_project_id.appspot.com
VITE_FIREBASE_MESSAGING_SENDER_ID=your_sender_id
VITE_FIREBASE_APP_ID=your_app_id
VITE_API_URL=http://localhost:8000
```

## Step 4: Get Firebase Admin SDK Credentials for Backend

1. In Firebase Console, go to **Project Settings > Service accounts**
2. Click **"Generate new private key"**
3. Save the downloaded JSON file as `firebase-service-account.json`
4. Move this file to the `backend` folder

**IMPORTANT**: Add `firebase-service-account.json` to `.gitignore` (already done)

5. Create a `.env` file in the `backend` folder:

```env
FIREBASE_SERVICE_ACCOUNT_KEY_PATH=./firebase-service-account.json
```

### Alternative: Use Environment Variable (for Cloud Deployment)

Instead of a file, you can set the entire JSON as an environment variable:

```env
FIREBASE_SERVICE_ACCOUNT_KEY='{"type": "service_account", "project_id": "...", ...}'
```

## Step 5: Configure Authorized Domains

1. In Firebase Console, go to **Authentication > Settings > Authorized domains**
2. Add your frontend domain (default `localhost` is already there)
3. For production, add your actual domain

## Step 6: Test the Setup

### Frontend:
```bash
cd frontend
npm run dev
```

Visit `http://localhost:5173` and test:
- Register with email/password
- Login with email/password
- Login with Google

### Backend:
```bash
# Activate virtual environment
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # macOS/Linux

cd backend
python main.py
```

Visit `http://localhost:8000/docs` to see API documentation.

## Step 7: Test Protected Routes

Once logged in, the frontend automatically includes the Firebase JWT token in all API requests.

Test protected endpoints:
- `GET /api/user/profile` - Returns current user info
- `GET /api/user/me` - Returns full token data
- `GET /api/protected/demo` - Demo protected endpoint
- `POST /api/workout/generate` - Generate workout (protected)

## Architecture Overview

### Frontend Flow:
1. User logs in via Firebase Auth (email/password or Google)
2. Firebase returns an ID token (JWT)
3. `AuthContext` manages user state
4. API client (`src/api/client.js`) automatically attaches token to requests
5. Protected routes use `ProtectedRoute` component

### Backend Flow:
1. FastAPI receives request with `Authorization: Bearer <token>` header
2. `verify_firebase_token()` dependency validates the token
3. If valid, extracts user info (UID, email, etc.)
4. Injects user info into route handler
5. Route handler can access authenticated user's data

## Security Best Practices

1. ✅ **Never commit** `firebase-service-account.json` to git
2. ✅ **Use environment variables** for all sensitive data
3. ✅ **Enable CORS** only for trusted domains in production
4. ✅ **Validate user permissions** on the backend, not just frontend
5. ✅ **Refresh tokens** are handled automatically by Firebase
6. ✅ **Use HTTPS** in production

## Common Issues & Solutions

### Issue: "No Firebase credentials found"
**Solution**: Ensure `.env` file exists in `backend` folder with `FIREBASE_SERVICE_ACCOUNT_KEY_PATH` set correctly.

### Issue: "CORS error"
**Solution**: Add your frontend URL to the `origins` list in `backend/main.py`.

### Issue: "Token expired"
**Solution**: Firebase tokens expire after 1 hour. The app automatically refreshes them.

### Issue: "Cannot read properties of null (reading 'getIdToken')"
**Solution**: User is not authenticated. Wrap component with `ProtectedRoute`.

## Useful Commands

```bash
# Frontend
cd frontend
npm run dev          # Start dev server
npm run build        # Build for production
npm run lint         # Run ESLint

# Backend
cd backend
python main.py       # Start FastAPI server
pip freeze > requirements.txt  # Update requirements

# Install dependencies
cd frontend && npm install
cd backend && pip install -r requirements.txt
```

## Next Steps

1. Add user profile management
2. Implement role-based access control (RBAC)
3. Add database integration for user data
4. Implement refresh token handling
5. Add email verification flow
6. Add password reset flow

## Resources

- [Firebase Auth Documentation](https://firebase.google.com/docs/auth)
- [Firebase Admin SDK](https://firebase.google.com/docs/admin/setup)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)
- [React Router](https://reactrouter.com/)

---

Need help? Check the Firebase Console for detailed error messages and logs.
