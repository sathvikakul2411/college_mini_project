from datetime import datetime, timezone
from bson import ObjectId
from fastapi import HTTPException
from app.database.mongodb import get_database
from app.ai import graph

async def start_research(user_id: str, question: str, document_ids: list[str], mode: str) -> dict:
    db = get_database()
    now = datetime.now(timezone.utc)
    
    task = {
        "user_id": ObjectId(user_id),
        "question": question,
        "document_ids": [ObjectId(doc_id) for doc_id in document_ids] if document_ids else [],
        "mode": mode,
        "status": "running",
        "created_at": now,
        "updated_at": now
    }
    
    result = await db.research_tasks.insert_one(task)
    task_id = result.inserted_id
    task["_id"] = task_id
    
    try:
        res = await graph.run_research(question, user_id, document_ids)
        await db.research_tasks.update_one(
            {"_id": task_id},
            {"$set": {"status": "complete", "result": res, "updated_at": datetime.now(timezone.utc)}}
        )
        task["status"] = "complete"
        task["result"] = res
    except Exception as e:
        await db.research_tasks.update_one(
            {"_id": task_id},
            {"$set": {"status": "failed", "error": str(e), "updated_at": datetime.now(timezone.utc)}}
        )
        task["status"] = "failed"
        task["error"] = str(e)
        
    task["id"] = str(task["_id"])
    task["user_id"] = str(task["user_id"])
    task["document_ids"] = [str(did) for did in task.get("document_ids", [])]
    del task["_id"]
    return task

async def get_research_list(user_id: str) -> list:
    db = get_database()
    cursor = db.research_tasks.find({"user_id": ObjectId(user_id)}).sort("created_at", -1)
    tasks = await cursor.to_list(length=None)
    res = []
    for t in tasks:
        t["id"] = str(t["_id"])
        t["user_id"] = str(t["user_id"])
        t["document_ids"] = [str(did) for did in t.get("document_ids", [])]
        del t["_id"]
        res.append(t)
    return res

async def get_research(research_id: str, user_id: str) -> dict:
    db = get_database()
    task = await db.research_tasks.find_one({"_id": ObjectId(research_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Research task not found")
    if str(task["user_id"]) != user_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    task["id"] = str(task["_id"])
    task["user_id"] = str(task["user_id"])
    task["document_ids"] = [str(did) for did in task.get("document_ids", [])]
    del task["_id"]
    return task
