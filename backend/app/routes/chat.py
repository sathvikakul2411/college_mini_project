from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone
from bson import ObjectId
from app.utils.dependencies import get_current_user
from app.schemas.chat import ChatRequest, RenameConversationRequest
from app.database.mongodb import get_database
from app.models.conversation import conversation_response, message_response
from app.ai import rag_chain

router = APIRouter(prefix="/api/chat", tags=["chat"])

@router.post("/")
async def chat(request: ChatRequest, user: dict = Depends(get_current_user)):
    db = get_database()
    user_id = str(user["_id"])
    now = datetime.now(timezone.utc)
    
    conversation_id = request.conversation_id
    if not conversation_id:
        title = request.message[:50]
        conv = {
            "user_id": ObjectId(user_id),
            "title": title,
            "created_at": now,
            "updated_at": now
        }
        res = await db.conversations.insert_one(conv)
        conversation_id = str(res.inserted_id)
    else:
        conv = await db.conversations.find_one({"_id": ObjectId(conversation_id)})
        if not conv or str(conv["user_id"]) != user_id:
            raise HTTPException(status_code=403, detail="Forbidden")

    cursor = db.messages.find({"conversation_id": ObjectId(conversation_id)}).sort("created_at", -1).limit(10)
    recent_msgs = await cursor.to_list(length=10)
    recent_msgs.reverse()
    
    history = [{"role": m["role"], "content": m["content"]} for m in recent_msgs]
    
    answer_data = await rag_chain.ask_question(user_id, request.message, request.document_ids or [], history)
    answer = answer_data.get("answer", "")
    sources = answer_data.get("sources", [])

    user_msg = {
        "conversation_id": ObjectId(conversation_id),
        "role": "user",
        "content": request.message,
        "created_at": datetime.now(timezone.utc)
    }
    await db.messages.insert_one(user_msg)
    
    asst_msg = {
        "conversation_id": ObjectId(conversation_id),
        "role": "assistant",
        "content": answer,
        "sources": sources,
        "created_at": datetime.now(timezone.utc)
    }
    await db.messages.insert_one(asst_msg)
    
    await db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"updated_at": datetime.now(timezone.utc)}}
    )
    
    return {
        "answer": answer,
        "sources": sources,
        "conversation_id": conversation_id
    }

@router.get("/conversations")
async def get_conversations(user: dict = Depends(get_current_user)):
    db = get_database()
    cursor = db.conversations.find({"user_id": ObjectId(user["_id"])}).sort("updated_at", -1)
    convs = await cursor.to_list(length=None)
    return [conversation_response(c) for c in convs]

@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, user: dict = Depends(get_current_user)):
    db = get_database()
    conv = await db.conversations.find_one({"_id": ObjectId(conversation_id)})
    if not conv or str(conv["user_id"]) != str(user["_id"]):
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    cursor = db.messages.find({"conversation_id": ObjectId(conversation_id)}).sort("created_at", 1)
    msgs = await cursor.to_list(length=None)
    
    res = conversation_response(conv)
    res["messages"] = [message_response(m) for m in msgs]
    return res

@router.put("/conversations/{conversation_id}")
async def rename_conversation(conversation_id: str, request: RenameConversationRequest, user: dict = Depends(get_current_user)):
    db = get_database()
    conv = await db.conversations.find_one({"_id": ObjectId(conversation_id)})
    if not conv or str(conv["user_id"]) != str(user["_id"]):
        raise HTTPException(status_code=404, detail="Conversation not found")
        
    await db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"title": request.title, "updated_at": datetime.now(timezone.utc)}}
    )
    return {"success": True}

@router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str, user: dict = Depends(get_current_user)):
    db = get_database()
    conv = await db.conversations.find_one({"_id": ObjectId(conversation_id)})
    if not conv or str(conv["user_id"]) != str(user["_id"]):
        raise HTTPException(status_code=404, detail="Conversation not found")
        
    await db.messages.delete_many({"conversation_id": ObjectId(conversation_id)})
    await db.conversations.delete_one({"_id": ObjectId(conversation_id)})
    return {"success": True}
