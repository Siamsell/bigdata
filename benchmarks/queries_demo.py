"""Quelques requêtes MongoDB de base (à étendre + mesurer les temps pour le rapport de perf)."""
import time
from pymongo import MongoClient

db = MongoClient("mongodb://localhost:27017")["iot23"]
flows = db["flows"]

def timed(name, fn):
    t = time.perf_counter(); r = fn(); print(f"{name}: {time.perf_counter()-t:.3f}s"); return r

print(timed("distribution labels", lambda: list(flows.aggregate([{"$group": {"_id": "$label", "n": {"$sum": 1}}}]))))
print(timed("top 10 src malveillantes", lambda: list(flows.aggregate([
    {"$match": {"label": "malicious"}},
    {"$group": {"_id": "$src_ip", "flows": {"$sum": 1}, "bytes": {"$sum": "$src_bytes"}}},
    {"$sort": {"flows": -1}}, {"$limit": 10}]))))
print(timed("flux par proto/label", lambda: list(flows.aggregate([
    {"$group": {"_id": {"proto": "$proto", "label": "$label"}, "n": {"$sum": 1}}}]))))
