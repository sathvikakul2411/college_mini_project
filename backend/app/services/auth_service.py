import os
import shutil
from datetime import datetime, timezone
from fastapi import HTTPException, status
from app.schemas.auth import RegisterRequest, LoginRequest, ChangePasswordRequest, UpdateProfileRequest
from app.database.mongodb import get_database
from app.utils.security import hash_password, verify_password, create_token
from app.models.user import user_response
from app.config.settings import settings

async def register_user(data: RegisterRequest) -> dict:
    db = get_database()
    if await db.users.find_one({"email": data.email}):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    user_doc = {
        "name": data.name,
        "email": data.email,
        "password_hash": hash_password(data.password),
        "created_at": datetime.now(timezone.utc)
    }
    
    result = await db.users.insert_one(user_doc)
    user_doc["_id"] = result.inserted_id
    return user_response(user_doc)

async def login_user(data: LoginRequest) -> dict:
    db = get_database()
    user = await db.users.find_one({"email": data.email})
    
    if not user or not verify_password(data.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    access_token = create_token({"sub": str(user["_id"])})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user_response(user)
    }

async def get_profile(user: dict) -> dict:
    return user_response(user)

async def update_profile(user: dict, data: UpdateProfileRequest) -> dict:
    if data.name is not None:
        db = get_database()
        await db.users.update_one({"_id": user["_id"]}, {"$set": {"name": data.name}})
        user["name"] = data.name
    return user_response(user)

async def change_password(user: dict, data: ChangePasswordRequest) -> dict:
    db = get_database()
    user_doc = await db.users.find_one({"_id": user["_id"]})
    
    if not verify_password(data.current_password, user_doc["password_hash"]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect current password")

    await db.users.update_one(
        {"_id": user["_id"]}, 
        {"$set": {"password_hash": hash_password(data.new_password)}}
    )
    return {"message": "Password updated successfully"}

async def delete_account(user: dict):
    db = get_database()
    user_oid = ObjectId(user["_id"])
    user_id_str = str(user["_id"])

    await db.documents.delete_many({"user_id": user_oid})
    
    conversations = await db.conversations.find({"user_id": user_oid}).to_list(length=None)
    conv_ids = [c["_id"] for c in conversations]
    if conv_ids:
        await db.messages.delete_many({"conversation_id": {"$in": conv_ids}})
    await db.conversations.delete_many({"user_id": user_oid})
        
    await db.research_tasks.delete_many({"user_id": user_oid})
    await db.users.delete_one({"_id": user_oid})

    chroma_path = os.path.join(settings.CHROMA_PERSIST_DIRECTORY, user_id_str)
    if os.path.exists(chroma_path):
        shutil.rmtree(chroma_path, ignore_errors=True)

    return {"message": "Account deleted successfully"}
