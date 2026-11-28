#!/usr/bin/env python3
"""Idempotently migrate accstore_data/registry.json metadata into MongoDB."""
import asyncio
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from db_layer import initialize, close, database

async def migrate():
    path = Path(os.getenv("REGISTRY_FILE", "accstore_data/registry.json"))
    if not path.exists():
        raise FileNotFoundError(path)
    db = await initialize()
    if db is None:
        raise RuntimeError("Set MONGODB_URI and MONGODB_DATABASE first")
    backup = path.with_name(path.name + ".pre-mongodb.bak")
    if not backup.exists():
        shutil.copy2(path, backup)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("registry.json root must be an object")

    users = data.get("users", {})
    if isinstance(users, dict):
        for key, value in users.items():
            doc = dict(value) if isinstance(value, dict) else {"legacy_value": value}
            doc["user_id"] = int(key)
            await db.users.update_one({"user_id": int(key)}, {"$set": doc}, upsert=True)

    packs = data.get("zips", {})
    if isinstance(packs, dict):
        for key, value in packs.items():
            doc = dict(value) if isinstance(value, dict) else {"legacy_value": value}
            doc["pack_id"] = str(key)
            owner = doc.get("owner_id", doc.get("owner"))
            if owner is not None:
                try: doc["owner_id"] = int(owner)
                except (TypeError, ValueError): pass
            await db.packs.update_one({"pack_id": str(key), "owner_id": doc.get("owner_id")},
                                      {"$set": doc}, upsert=True)

    # Preserve per-user preferences/settings independently where legacy data exists.
    user_settings = data.get("user_settings", {})
    if isinstance(user_settings, dict):
        for uid, settings in user_settings.items():
            if isinstance(settings, dict):
                await db.users.update_one({"user_id": int(uid)},
                    {"$set": {"legacy_settings": settings}}, upsert=True)

    # Copy known metadata buckets into their corresponding collections.
    for source_key, collection_name in (
        ("mail_settings", "mail_settings"),
        ("force_join", "force_join"),
        ("twofa_timers", "twofa_timers"),
        ("audit_logs", "audit_logs"),
        ("ownership_audits", "ownership_audits"),
        ("accounts", "accounts"),
    ):
        value = data.get(source_key)
        if value is None:
            continue
        if isinstance(value, dict):
            rows = value.items()
        elif isinstance(value, list):
            rows = enumerate(value)
        else:
            rows = [("legacy", value)]
        for key, item in rows:
            await db[collection_name].update_one(
                {"legacy_key": str(key)},
                {"$set": {"legacy_value": item, "migrated_from": source_key}},
                upsert=True,
            )

    # Preserve the complete legacy document, including keys unknown to this version.
    await db.meta_state.update_one({"_id": "legacy_registry"},
        {"$set": {"data": data, "migrated_at": datetime.now(timezone.utc),
                  "source": str(path), "backup": str(backup)}}, upsert=True)

    checks = {
        "users": await db.users.count_documents({}),
        "packs": await db.packs.count_documents({}),
        "meta_state": await db.meta_state.count_documents({"_id": "legacy_registry"}),
    }
    if checks["meta_state"] != 1:
        raise RuntimeError(f"Migration verification failed: {checks}")
    print(json.dumps({"backup": str(backup), "counts": checks}, indent=2))
    await close()

if __name__ == "__main__":
    asyncio.run(migrate())
