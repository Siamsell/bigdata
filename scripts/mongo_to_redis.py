
from pymongo import MongoClient
import redis
import os

# Connexions
mongo = MongoClient("mongodb://localhost:27017/")
collection = mongo["iot23"]["flows"]

r = redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)

STREAM_NAME = "iot23:flows"
MAX_EVENTS = 10000
BATCH_SIZE = 500

# Sélection des événements les plus récents
documents = list(
    collection.find(
        {},
        {
            "_id": 0,
            "uid": 1,
            "ts": 1,
            "src_ip": 1,
            "dst_ip": 1,
            "src_port": 1,
            "dst_port": 1,
            "proto": 1,
            "label": 1
        }
    )
    .sort("ts_epoch", -1)
    .limit(MAX_EVENTS)
)

# Les remettre dans l'ordre chronologique
documents.reverse()

pipeline = r.pipeline()
processed = 0

for doc in documents:

    event = {
        "uid": str(doc.get("uid", "")),
        "timestamp": str(doc.get("ts", "")),
        "src_ip": str(doc.get("src_ip", "")),
        "dst_ip": str(doc.get("dst_ip", "")),
        "src_port": str(doc.get("src_port", "")),
        "dst_port": str(doc.get("dst_port", "")),
        "protocol": str(doc.get("proto", "")),
        "label": str(doc.get("label", "unknown"))
    }

    pipeline.xadd(
        STREAM_NAME,
        event,
        maxlen=MAX_EVENTS,
        approximate=True
    )

    processed += 1

    if processed % BATCH_SIZE == 0:
        pipeline.execute()
        print(f"Evenements envoyes : {processed}")

# Exécuter les dernières commandes
pipeline.execute()

print("\nTransfert vers Redis Streams termine.")
print("Evenements traites :", processed)
print("Taille actuelle du Stream :", r.xlen(STREAM_NAME))

mongo.close()
