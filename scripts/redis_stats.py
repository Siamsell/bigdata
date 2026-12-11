
from pymongo import MongoClient
import redis
from datetime import datetime, timezone

# Connexion MongoDB
mongo = MongoClient("mongodb://localhost:27017/")
collection = mongo["iot23"]["flows"]

# Connexion Redis
r = redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)

# Agrégation des labels
pipeline = [
    {
        "$group": {
            "_id": {
                "$toLower": {
                    "$convert": {
                        "input": "$label",
                        "to": "string",
                        "onError": "other",
                        "onNull": "other"
                    }
                }
            },
            "count": {"$sum": 1}
        }
    }
]

results = collection.aggregate(
    pipeline,
    allowDiskUse=True
)

stats = {
    "total_flows": 0,
    "malicious": 0,
    "benign": 0,
    "other": 0
}

for item in results:
    label = item["_id"]
    count = item["count"]

    stats["total_flows"] += count

    if label == "malicious":
        stats["malicious"] += count
    elif label == "benign":
        stats["benign"] += count
    else:
        stats["other"] += count

# Pourcentages
total = stats["total_flows"]

if total > 0:
    stats["malicious_percent"] = round(
        stats["malicious"] * 100 / total, 2
    )
    stats["benign_percent"] = round(
        stats["benign"] * 100 / total, 2
    )
    stats["other_percent"] = round(
        stats["other"] * 100 / total, 2
    )

stats["computed_at"] = datetime.now(
    timezone.utc
).isoformat()

# Enregistrement dans Redis
r.hset("iot23:stats", mapping={
    key: str(value) for key, value in stats.items()
})

print("Statistiques calculees et stockees dans Redis :")
print(stats)

mongo.close()
