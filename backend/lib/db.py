"""Shared Mongo handle — import `client`/`db` from here (server.py, routers, seed.py)."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
import pymongo
from motor.motor_asyncio import AsyncIOMotorClient

logger = logging.getLogger("db")
load_dotenv(Path(__file__).parent.parent / ".env")

mongo_url = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
db_name = os.environ.get("DB_NAME", "skillgap_app")

# Probe whether MongoDB is accessible
_use_mongo = False
try:
    _probe = pymongo.MongoClient(mongo_url, serverSelectionTimeoutMS=1000)
    _probe.admin.command("ping")
    _probe.close()
    _use_mongo = True
except Exception:
    _use_mongo = False

if _use_mongo:
    logger.info("Connected to MongoDB at %s", mongo_url)
    client = AsyncIOMotorClient(mongo_url)
    db = client[db_name]
else:
    from lib.local_db import LocalClient, LocalDatabase
    logger.warning("MongoDB is not running at %s. Using persistent local file storage.", mongo_url)
    db = LocalDatabase()
    client = LocalClient(db)
