import os
import json
from typing import Optional
import firebase_admin
from firebase_admin import credentials, auth
from fastapi import HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

# Initialize Firebase Admin SDK
def initialize_firebase():
    """
    Initialize Firebase Admin SDK
    
    Two options:
    1. Use service account key file (set FIREBASE_SERVICE_ACCOUNT_KEY_PATH env variable)
    2. Use service account key JSON (set FIREBASE_SERVICE_ACCOUNT_KEY env variable)
    """
    if not firebase_admin._apps:
        # Option 1: From file path
        service_account_path = os.getenv('FIREBASE_SERVICE_ACCOUNT_KEY_PATH')
        if service_account_path and os.path.exists(service_account_path):
            cred = credentials.Certificate(service_account_path)
            firebase_admin.initialize_app(cred)
            print("✅ Firebase Admin initialized from file")
            return
        
        # Option 2: From environment variable (JSON string)
        service_account_json = os.getenv('FIREBASE_SERVICE_ACCOUNT_KEY')
        if service_account_json:
            try:
                service_account_dict = json.loads(service_account_json)
                cred = credentials.Certificate(service_account_dict)
                firebase_admin.initialize_app(cred)
                print("✅ Firebase Admin initialized from environment variable")
                return
            except json.JSONDecodeError:
                print("❌ Failed to parse FIREBASE_SERVICE_ACCOUNT_KEY")
        
        # Option 3: Development mode (if no credentials provided)
        print("⚠️  WARNING: No Firebase credentials found. Using default initialization.")
        print("   For production, set FIREBASE_SERVICE_ACCOUNT_KEY_PATH or FIREBASE_SERVICE_ACCOUNT_KEY")
        # This will work if running on Google Cloud with Application Default Credentials
        firebase_admin.initialize_app()

# Initialize on import
initialize_firebase()

# Security scheme for bearer token
security = HTTPBearer()

async def verify_firebase_token(
    credentials: HTTPAuthorizationCredentials = Security(security)
) -> dict:
    """
    Verify Firebase JWT token and return decoded token with user info
    
    Usage in routes:
        @app.get("/protected")
        async def protected_route(token_data: dict = Depends(verify_firebase_token)):
            user_id = token_data["uid"]
            email = token_data["email"]
            # ... your logic
    
    Args:
        credentials: HTTPAuthorizationCredentials from request header
        
    Returns:
        dict: Decoded token containing user information (uid, email, etc.)
        
    Raises:
        HTTPException: 401 if token is invalid or expired
    """
    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Authorization header missing"
        )
    
    token = credentials.credentials
    
    try:
        # Verify the Firebase ID token
        decoded_token = auth.verify_id_token(token)
        return decoded_token
    except auth.ExpiredIdTokenError:
        raise HTTPException(
            status_code=401,
            detail="Token has expired"
        )
    except auth.RevokedIdTokenError:
        raise HTTPException(
            status_code=401,
            detail="Token has been revoked"
        )
    except auth.InvalidIdTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )
    except Exception as e:
        raise HTTPException(
            status_code=401,
            detail=f"Authentication failed: {str(e)}"
        )

async def get_current_user_uid(
    token_data: dict = Security(verify_firebase_token)
) -> str:
    """
    Extract user UID from verified token
    
    Usage in routes:
        @app.get("/my-profile")
        async def get_profile(user_id: str = Depends(get_current_user_uid)):
            # user_id is the Firebase UID
            return {"user_id": user_id}
    
    Args:
        token_data: Decoded token from verify_firebase_token
        
    Returns:
        str: User's Firebase UID
    """
    uid = token_data.get("uid")
    if uid is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token: missing UID"
        )
    return uid

async def get_current_user_email(
    token_data: dict = Security(verify_firebase_token)
) -> Optional[str]:
    """
    Extract user email from verified token
    
    Args:
        token_data: Decoded token from verify_firebase_token
        
    Returns:
        Optional[str]: User's email if available
    """
    return token_data.get("email")

class CurrentUser:
    """
    Convenience class to get full user info
    
    Usage:
        @app.get("/user-info")
        async def user_info(user: dict = Depends(CurrentUser())):
            return {
                "uid": user["uid"],
                "email": user.get("email"),
                "name": user.get("name")
            }
    """
    def __call__(self, token_data: dict = Security(verify_firebase_token)) -> dict:
        return token_data
