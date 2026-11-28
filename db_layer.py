"""Optional asynchronous MongoDB persistence for NewPvt.

Session SQLite files remain on disk. This module stores metadata only.
"""
import asyncio
import os
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING

_client = None
_db = None
_lock = asyncio.Lock()

COLLECTIONS = (
    "users", "packs", "accounts", "twofa_timers", "mail_settings",
    "force_join", "audit_logs", "ownership_audits", "meta_state",
)

async def initialize():
    global _client, _db
    async with _lock:
        if _db is not None:
            return _db
        uri = os.getenv("MONGODB_URI", "").strip()
        name = os.getenv("MONGODB_DATABASE", "").strip()
        if not uri or not name:
            return None
        _client = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=8000,
                                     connectTimeoutMS=8000, retryWrites=True)
        await _client.admin.command("ping")
        _db = _client[name]
        for collection in COLLECTIONS:
            await _db[collection].create_index([("owner_id", ASCENDING)])
        await _db["twofa_timers"].create_index(
            [("owner_id", ASCENDING), ("account_key", ASCENDING)], unique=True,
            partialFilterExpression={"account_key": {"$type": "string"}}
        )
        await _db["users"].create_index("user_id", unique=True)
        await _db["packs"].create_index([("pack_id", ASCENDING), ("owner_id", ASCENDING)], unique=True)
        await _db["force_join"].create_index("scope", unique=True)
        return _db

def database():
    return _db

async def ping():
    if _client is None:
        return False
    try:
        await _client.admin.command("ping")
        return True
    except Exception:
        return False

async def close():
    global _client, _db
    if _client is not None:
        _client.close()
    _client = None
    _db = None

async def upsert_user(user_id, **fields):
    if _db is None:
        return False
    await _db.users.update_one({"user_id": int(user_id)},
        {"$set": {**fields, "updated_at": datetime.now(timezone.utc)},
         "$setOnInsert": {"created_at": datetime.now(timezone.utc)}}, upsert=True)
    return True

async def get_user_language(user_id):
    if _db is None:
        return "en"
    row = await _db.users.find_one({"user_id": int(user_id)}, {"language": 1})
    return (row or {}).get("language", "en")

async def set_user_language(user_id, language):
    if language not in {"en", "hi", "ru", "bn", "ur"}:
        raise ValueError("Unsupported language")
    return await upsert_user(user_id, language=language)

async def list_timers(owner_id):
    if _db is None:
        return []
    cursor = _db.twofa_timers.find({"owner_id": int(owner_id)}).sort("created_at", DESCENDING)
    return await cursor.to_list(length=500)

async def upsert_timer(owner_id, account_key, **fields):
    if _db is None:
        raise RuntimeError("MongoDB is not configured")
    now = datetime.now(timezone.utc)
    return await _db.twofa_timers.update_one(
        {"owner_id": int(owner_id), "account_key": str(account_key)},
        {"$set": {**fields, "updated_at": now},
         "$setOnInsert": {"created_at": now, "status": "pending"}},
        upsert=True)

async def set_force_join(scope, destinations, enabled, actor_id):
    if _db is None:
        raise RuntimeError("MongoDB is not configured")
    return await _db.force_join.update_one({"scope": scope},
        {"$set": {"destinations": destinations, "enabled": bool(enabled),
                  "updated_by": int(actor_id), "updated_at": datetime.now(timezone.utc)}},
        upsert=True)

async def get_force_join():
    if _db is None:
        return {"enabled": False, "destinations": []}
    row = await _db.force_join.find_one({"scope": "global"})
    return row or {"enabled": False, "destinations": []}
