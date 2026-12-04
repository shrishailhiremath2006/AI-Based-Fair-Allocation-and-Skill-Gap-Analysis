"""Local file-backed async storage fallback when MongoDB is not running.
Implements the exact async Motor interface used by SkillGap AI collections.
"""

import copy
import json
import logging
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("local_db")

DATA_DIR = Path(__file__).parent.parent / ".data"
DB_FILE = DATA_DIR / "local_db.json"


def _json_serialize(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return {"$datetime": obj.isoformat()}
    return obj


def _json_deserialize(obj: Any) -> Any:
    if isinstance(obj, dict):
        if "$datetime" in obj:
            return datetime.fromisoformat(obj["$datetime"])
        return {k: _json_deserialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_deserialize(v) for v in obj]
    return obj


class Cursor:
    def __init__(self, docs: List[Dict[str, Any]]):
        self._docs = docs

    def sort(self, field: str, direction: int = 1):
        def sort_key(d: Dict[str, Any]):
            v = d.get(field)
            if isinstance(v, datetime):
                return v.timestamp()
            return v if v is not None else 0

        self._docs.sort(key=sort_key, reverse=(direction == -1))
        return self

    async def to_list(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        docs = copy.deepcopy(self._docs)
        if limit is not None:
            docs = docs[:limit]
        return docs


class LocalCollection:
    def __init__(self, db: "LocalDatabase", name: str):
        self._db = db
        self._name = name

    def _matches(self, doc: Dict[str, Any], filter_dict: Dict[str, Any]) -> bool:
        for k, v in filter_dict.items():
            if doc.get(k) != v:
                return False
        return True

    async def find_one(self, filter_dict: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        items = self._db._data.get(self._name, [])
        for doc in items:
            if self._matches(doc, filter_dict):
                return copy.deepcopy(doc)
        return None

    def find(self, filter_dict: Optional[Dict[str, Any]] = None) -> Cursor:
        items = self._db._data.get(self._name, [])
        if not filter_dict:
            matched = list(items)
        else:
            matched = [doc for doc in items if self._matches(doc, filter_dict)]
        return Cursor(matched)

    async def insert_one(self, doc: Dict[str, Any]):
        if self._name not in self._db._data:
            self._db._data[self._name] = []
        cloned = copy.deepcopy(doc)
        self._db._data[self._name].append(cloned)
        self._db._save()
        return type("InsertResult", (), {"inserted_id": cloned.get("id")})

    async def update_one(self, filter_dict: Dict[str, Any], update_dict: Dict[str, Any]):
        items = self._db._data.get(self._name, [])
        matched = 0
        modified = 0
        for doc in items:
            if self._matches(doc, filter_dict):
                matched = 1
                if "$set" in update_dict:
                    for k, v in update_dict["$set"].items():
                        doc[k] = copy.deepcopy(v)
                    modified = 1
                break
        if modified:
            self._db._save()
        return type("UpdateResult", (), {"matched_count": matched, "modified_count": modified})

    async def delete_one(self, filter_dict: Dict[str, Any]):
        items = self._db._data.get(self._name, [])
        before = len(items)
        self._db._data[self._name] = [doc for doc in items if not self._matches(doc, filter_dict)]
        deleted = before - len(self._db._data[self._name])
        if deleted:
            self._db._save()
        return type("DeleteResult", (), {"deleted_count": deleted})

    async def count_documents(self, filter_dict: Optional[Dict[str, Any]] = None) -> int:
        items = self._db._data.get(self._name, [])
        if not filter_dict:
            return len(items)
        return sum(1 for doc in items if self._matches(doc, filter_dict))


class LocalDatabase:
    def __init__(self):
        self._data: Dict[str, List[Dict[str, Any]]] = {}
        self._load()
        self._seed_default_if_empty()

    def _load(self):
        if DB_FILE.exists():
            try:
                with open(DB_FILE, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                self._data = _json_deserialize(raw)
            except Exception as e:
                logger.warning(f"Could not load {DB_FILE}: {e}")
                self._data = {}
        else:
            self._data = {}

    def _save(self):
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(DB_FILE, "w", encoding="utf-8") as f:
                json.dump(self._data, f, default=_json_serialize, indent=2)
        except Exception as e:
            logger.error(f"Could not save {DB_FILE}: {e}")

    def _seed_default_if_empty(self):
        """Seed demo user (demo@skillgap.ai / demo1234) if users table is empty."""
        users = self._data.setdefault("users", [])
        if not any(u.get("email") == "demo@skillgap.ai" for u in users):
            try:
                from passlib.context import CryptContext
                _pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
                from lib.engine import analyze, extract_skills
                from models.schemas import _uid, Analysis

                demo_email = "demo@skillgap.ai"
                demo_pwd = "demo1234"
                resume = """Associate Software Developer.
Built REST APIs with Java, Spring Boot and MySQL. Wrote SQL queries and stored procedures.
Frontend work in HTML, CSS, JavaScript and Bootstrap. Version control with Git, builds with Maven.
Wrote unit tests, worked in an Agile/Scrum team. 2 years experience."""
                skills = extract_skills(resume)
                user_id = _uid()
                demo_user = {
                    "id": user_id,
                    "name": "Demo Candidate",
                    "email": demo_email,
                    "password_hash": _pwd.hash(demo_pwd[:72]),
                    "skills": skills,
                    "experience_years": 2,
                    "resume_text": resume,
                    "created_at": datetime.now(timezone.utc),
                }
                users.append(demo_user)

                # Seed sample jobs
                jobs = [
                    (
                        "Associate Software Developer",
                        "Infosys",
                        "Requirements: Java, Spring Boot, Hibernate, JPA, Microservices, Docker, AWS, Kafka, SQL, REST API, JUnit.",
                    ),
                    (
                        "Backend Engineer (Java)",
                        "Zeta Payments",
                        "Must have: Java, Spring Boot, Spring Security, Microservices, REST API, PostgreSQL, Redis, Docker, Kubernetes, Kafka, JUnit, CI/CD.",
                    ),
                    (
                        "Full Stack Developer",
                        "Nexturn Labs",
                        "Requirements: Java, Spring Boot, REST API, MySQL, React, JavaScript, TypeScript, HTML, CSS, Git, Docker, JUnit.",
                    ),
                ]
                analyses = self._data.setdefault("analyses", [])
                for title, company, jd in jobs:
                    res = analyze(jd, title, skills, 2)
                    doc = Analysis(user_id=user_id, company=company, jd_text=jd, **res).model_dump()
                    analyses.append(doc)

                # Seed progress history
                progress = self._data.setdefault("progress", [])
                now = datetime.now(timezone.utc)
                progress.append({
                    "id": _uid(),
                    "user_id": user_id,
                    "at": now - timedelta(weeks=2),
                    "average_match": 60,
                    "skills_count": 6,
                    "jobs_count": 3,
                    "event": "seed_snapshot",
                })
                progress.append({
                    "id": _uid(),
                    "user_id": user_id,
                    "at": now - timedelta(weeks=1),
                    "average_match": 72,
                    "skills_count": 8,
                    "jobs_count": 3,
                    "event": "seed_snapshot",
                })
                self._save()
                logger.info("Local storage seeded with demo account: demo@skillgap.ai")
            except Exception as e:
                logger.warning(f"Could not seed local storage: {e}")

    def __getattr__(self, name: str) -> LocalCollection:
        return LocalCollection(self, name)

    def __getitem__(self, name: str) -> LocalCollection:
        return LocalCollection(self, name)


class LocalClient:
    def __init__(self, db: LocalDatabase):
        self._db = db

    def __getitem__(self, name: str) -> LocalDatabase:
        return self._db

    def close(self):
        pass
