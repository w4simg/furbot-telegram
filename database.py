"""
Database Manager for FurBot
Supports MongoDB with automatic local JSON fallback (thread-safe).
"""

import os
import json
import time
import datetime
import threading

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Read configuration from env
MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb+srv://w4simpy_db_user:uiatytlIEyk47tnt@furemover.ereiufe.mongodb.net/?appName=furemover"
)
ADMIN_ID = int(os.getenv("ADMIN_ID", "1447828370"))


class DatabaseManager:
    def __init__(self, uri=MONGO_URI):
        self.uri = uri
        self.use_mongo = False
        self.client = None
        self.db = None
        self.lock = threading.Lock()
        self.fallback_file = os.path.join(os.path.dirname(__file__), "db_fallback.json")
        self._init_db()

    def _init_db(self):
        try:
            import pymongo
            import certifi
            self.client = pymongo.MongoClient(
                self.uri,
                serverSelectionTimeoutMS=3000,
                tlsCAFile=certifi.where()
            )
            # Test connection
            self.client.admin.command('ping')
            self.db = self.client.get_database("fur_bot")
            self.use_mongo = True
            print("[DB] Successfully connected to MongoDB Atlas!")
            # Ensure indexes
            self.db.vips.create_index("user_id", unique=True)
            self.db.users.create_index("user_id", unique=True)
            self.db.usage.create_index([("user_id", 1), ("date", 1)], unique=True)
        except Exception as e:
            print(f"[DB WARN] MongoDB not reachable ({e}). Using thread-safe local JSON fallback database.")
            self.use_mongo = False
            self._init_fallback_file()

    def _init_fallback_file(self):
        with self.lock:
            if not os.path.exists(self.fallback_file):
                initial_data = {
                    "vips": [ADMIN_ID],
                    "users": {},
                    "usage": {},
                    "stats": {"total_runs": 0, "total_changes": 0}
                }
                with open(self.fallback_file, "w", encoding="utf-8") as f:
                    json.dump(initial_data, f, indent=2)

    def _read_fallback(self):
        with self.lock:
            try:
                with open(self.fallback_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {
                    "vips": [ADMIN_ID],
                    "users": {},
                    "usage": {},
                    "stats": {"total_runs": 0, "total_changes": 0}
                }

    def _write_fallback(self, data):
        with self.lock:
            try:
                with open(self.fallback_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            except Exception as e:
                print(f"[DB ERROR] Failed to write fallback db: {e}")

    # --- USER REGISTRATION & RETRIEVAL ---

    def register_user(self, user_id, username=None, first_name=None):
        u_int = int(user_id)
        u_str = str(user_id)
        now = time.time()

        if self.use_mongo:
            try:
                self.db.users.update_one(
                    {"user_id": u_int},
                    {"$set": {
                        "user_id": u_int,
                        "username": username or "",
                        "first_name": first_name or "",
                        "last_seen": now
                    }},
                    upsert=True
                )
            except Exception as e:
                print(f"[DB ERROR] Mongo register_user: {e}")

        data = self._read_fallback()
        if "users" not in data:
            data["users"] = {}
        data["users"][u_str] = {
            "user_id": u_int,
            "username": username or "",
            "first_name": first_name or "",
            "last_seen": now
        }
        self._write_fallback(data)

    def get_all_user_ids(self):
        user_ids = set([ADMIN_ID])
        if self.use_mongo:
            try:
                docs = self.db.users.find({}, {"user_id": 1})
                for d in docs:
                    user_ids.add(int(d["user_id"]))
            except Exception:
                pass

        data = self._read_fallback()
        users = data.get("users", {})
        for uid in users:
            try:
                user_ids.add(int(uid))
            except ValueError:
                pass

        return sorted(list(user_ids))

    # --- VIP MANAGEMENT ---

    def is_vip(self, user_id):
        user_id = int(user_id)
        if user_id == ADMIN_ID:
            return True

        if self.use_mongo:
            try:
                doc = self.db.vips.find_one({"user_id": user_id})
                return doc is not None
            except Exception:
                pass

        data = self._read_fallback()
        vips = [int(v) for v in data.get("vips", [])]
        return user_id in vips

    def grant_vip(self, user_id, granted_by=ADMIN_ID):
        user_id = int(user_id)
        if self.use_mongo:
            try:
                self.db.vips.update_one(
                    {"user_id": user_id},
                    {"$set": {"user_id": user_id, "granted_by": granted_by, "granted_at": time.time()}},
                    upsert=True
                )
            except Exception as e:
                print(f"[DB ERROR] Mongo grant_vip: {e}")

        data = self._read_fallback()
        vips = set(int(v) for v in data.get("vips", []))
        vips.add(user_id)
        data["vips"] = list(vips)
        self._write_fallback(data)
        return True

    def revoke_vip(self, user_id):
        user_id = int(user_id)
        if user_id == ADMIN_ID:
            return False

        if self.use_mongo:
            try:
                self.db.vips.delete_one({"user_id": user_id})
            except Exception as e:
                print(f"[DB ERROR] Mongo revoke_vip: {e}")

        data = self._read_fallback()
        vips = set(int(v) for v in data.get("vips", []))
        if user_id in vips:
            vips.remove(user_id)
            data["vips"] = list(vips)
            self._write_fallback(data)
        return True

    def list_vips(self):
        vips = set([ADMIN_ID])
        if self.use_mongo:
            try:
                docs = self.db.vips.find({})
                for d in docs:
                    vips.add(int(d["user_id"]))
            except Exception:
                pass

        data = self._read_fallback()
        for v in data.get("vips", []):
            vips.add(int(v))
        return sorted(list(vips))

    # --- DAILY USAGE LIMITS (2/day for FREE Users) ---

    def get_daily_usage(self, user_id):
        """Returns tuple (used_count, remaining_count). VIP/Admin gets remaining = 9999."""
        user_id = int(user_id)
        if self.is_vip(user_id):
            return (0, 9999)  # Unlimited for VIP & Admin

        today_str = datetime.datetime.utcnow().strftime("%Y-%m-%d")
        used = 0

        if self.use_mongo:
            try:
                doc = self.db.usage.find_one({"user_id": user_id, "date": today_str})
                if doc:
                    used = doc.get("count", 0)
            except Exception:
                pass
        else:
            data = self._read_fallback()
            usage = data.get("usage", {})
            user_key = f"{user_id}_{today_str}"
            used = usage.get(user_key, 0)

        remaining = max(0, 2 - used)
        return (used, remaining)

    def increment_daily_usage(self, user_id):
        user_id = int(user_id)
        if self.is_vip(user_id):
            return True  # Unlimited

        today_str = datetime.datetime.utcnow().strftime("%Y-%m-%d")

        if self.use_mongo:
            try:
                self.db.usage.update_one(
                    {"user_id": user_id, "date": today_str},
                    {"$inc": {"count": 1}},
                    upsert=True
                )
            except Exception as e:
                print(f"[DB ERROR] Mongo increment_daily_usage: {e}")

        data = self._read_fallback()
        if "usage" not in data:
            data["usage"] = {}
        user_key = f"{user_id}_{today_str}"
        data["usage"][user_key] = data["usage"].get(user_key, 0) + 1
        self._write_fallback(data)
        return True

    # --- STATISTICS ---

    def record_run(self, changes_completed):
        if self.use_mongo:
            try:
                self.db.stats.update_one(
                    {"_id": "global_stats"},
                    {"$inc": {"total_runs": 1, "total_changes": changes_completed}},
                    upsert=True
                )
            except Exception:
                pass

        data = self._read_fallback()
        stats = data.get("stats", {"total_runs": 0, "total_changes": 0})
        stats["total_runs"] = stats.get("total_runs", 0) + 1
        stats["total_changes"] = stats.get("total_changes", 0) + changes_completed
        data["stats"] = stats
        self._write_fallback(data)

    def get_stats(self):
        if self.use_mongo:
            try:
                doc = self.db.stats.find_one({"_id": "global_stats"})
                if doc:
                    return {
                        "total_runs": doc.get("total_runs", 0),
                        "total_changes": doc.get("total_changes", 0),
                        "total_vips": len(self.list_vips()),
                        "total_users": len(self.get_all_user_ids()),
                        "storage": "MongoDB Atlas"
                    }
            except Exception:
                pass

        data = self._read_fallback()
        stats = data.get("stats", {"total_runs": 0, "total_changes": 0})
        return {
            "total_runs": stats.get("total_runs", 0),
            "total_changes": stats.get("total_changes", 0),
            "total_vips": len(self.list_vips()),
            "total_users": len(self.get_all_user_ids()),
            "storage": "Local JSON"
        }


# Global db singleton instance
db = DatabaseManager()
