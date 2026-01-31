from typing import Optional
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
from app.auth import get_current_user_uid, get_current_user_email, CurrentUser

# Initialize FastAPI app
app = FastAPI(
    title="FIZI Fitness Trainer API",
    description="Backend API for FIZI Fitness Trainer with ML integration and Firebase Auth",
    version="1.0.0"
)

# Configure CORS
origins = [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://localhost:5175",
    "http://localhost:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Models
class HealthCheck(BaseModel):
    status: str
    message: str

class WorkoutRequest(BaseModel):
    user_id: str
    fitness_level: str
    goal: str

class UserProfile(BaseModel):
    uid: str
    email: str
    display_name: Optional[str] = None

# Public Routes
@app.get("/", response_model=HealthCheck)
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "message": "FIZI Fitness Trainer API is running!"
    }

@app.get("/api/health", response_model=HealthCheck)
async def health_check():
    """API health check"""
    return {
        "status": "healthy",
        "message": "API is operational"
    }

# Protected Routes - Require Firebase Authentication

@app.get("/api/user/profile")
async def get_user_profile(user_id: str = Depends(get_current_user_uid), 
                          email: str = Depends(get_current_user_email)):
    """
    Get current user profile (protected route)
    Requires valid Firebase JWT token in Authorization header
    """
    return {
        "uid": user_id,
        "email": email,
        "message": "Successfully retrieved user profile"
    }

@app.get("/api/user/me")
async def get_current_user_info(user: dict = Depends(CurrentUser())):
    """
    Get full current user information from Firebase token
    Requires valid Firebase JWT token in Authorization header
    """
    return {
        "user": user,
        "message": "Successfully retrieved user information"
    }

@app.post("/api/workout/generate")
async def generate_workout(
    request: WorkoutRequest,
    user_id: str = Depends(get_current_user_uid)
):
    """
    Generate a personalized workout plan (protected route)
    This will later integrate with ML models
    Requires valid Firebase JWT token in Authorization header
    """
    # Verify that the request is for the authenticated user
    if request.user_id != user_id:
        return {
            "error": "Cannot generate workout for another user",
            "authenticated_user": user_id,
            "requested_user": request.user_id
        }
    
    return {
        "user_id": user_id,
        "fitness_level": request.fitness_level,
        "goal": request.goal,
        "workout_plan": {
            "exercises": [
                {"name": "Push-ups", "sets": 3, "reps": 10},
                {"name": "Squats", "sets": 3, "reps": 15},
                {"name": "Plank", "sets": 3, "duration": "30s"}
            ]
        },
        "message": "Workout plan generated successfully!"
    }

@app.get("/api/protected/demo")
async def protected_demo(user: dict = Depends(CurrentUser())):
    """
    Demo protected endpoint showing how to use Firebase auth
    Requires valid Firebase JWT token in Authorization header
    """
    return {
        "message": "This is a protected endpoint!",
        "user_uid": user.get("uid"),
        "user_email": user.get("email"),
        "auth_provider": user.get("firebase", {}).get("sign_in_provider"),
        "token_info": {
            "issued_at": user.get("iat"),
            "expires_at": user.get("exp"),
            "audience": user.get("aud")
        }
    }

# Include persistence router
from app.routers.persistence import router as persistence_router
app.include_router(persistence_router)

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
