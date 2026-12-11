

from pymongo import MongoClient
from neo4j import GraphDatabase

# Connexions
mongo = MongoClient("mongodb://localhost:27017/")
collection = mongo["iot23"]["flows"]

NEO4J_URI = "bolt://localhost:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "password123"

driver = GraphDatabase.driver(
    NEO4J_URI,
    auth=(NEO4J_USER, NEO4J_PASSWORD)
)

BATCH_SIZE = 500

# Création de la contrainte d'unicité des hôtes
with driver.session() as session:
    session.run("""
        CREATE CONSTRAINT host_ip IF NOT EXISTS
        FOR (h:Host)
        REQUIRE h.ip IS UNIQUE
    """)

# Agrégation de toutes les communications disponibles
pipeline = [
    {
        "$match": {
            "src_ip": {"$exists": True, "$ne": None},
            "dst_ip": {"$exists": True, "$ne": None}
        }
    },
    {
        "$group": {
            "_id": {
                "src_ip": "$src_ip",
                "dst_ip": "$dst_ip",
                "proto": {"$ifNull": ["$proto", "unknown"]},
                "label": {"$ifNull": ["$label", "unknown"]}
            },
            "flow_count": {"$sum": 1},
            "src_bytes": {"$sum": {"$ifNull": ["$src_bytes", 0]}},
            "dst_bytes": {"$sum": {"$ifNull": ["$dst_bytes", 0]}}
        }
    }
]

cursor = collection.aggregate(
    pipeline,
    allowDiskUse=True,
    batchSize=BATCH_SIZE
)

query = """
UNWIND $rows AS row

MERGE (src:Host {ip: row.src_ip})
MERGE (dst:Host {ip: row.dst_ip})

MERGE (src)-[r:COMMUNICATES_WITH {key: row.key}]->(dst)

SET r.protocol = row.protocol,
    r.label = row.label,
    r.flow_count = row.flow_count,
    r.src_bytes = row.src_bytes,
    r.dst_bytes = row.dst_bytes
"""

batch = []
total = 0

try:
    with driver.session() as session:

        for item in cursor:
            group = item["_id"]

            src_ip = str(group["src_ip"])
            dst_ip = str(group["dst_ip"])
            protocol = str(group["proto"])
            label = str(group["label"])

            row = {
                "key": f"{src_ip}|{dst_ip}|{protocol}|{label}",
                "src_ip": src_ip,
                "dst_ip": dst_ip,
                "protocol": protocol,
                "label": label,
                "flow_count": item["flow_count"],
                "src_bytes": item["src_bytes"],
                "dst_bytes": item["dst_bytes"]
            }

            batch.append(row)

            if len(batch) >= BATCH_SIZE:
                session.run(query, rows=batch).consume()
                total += len(batch)
                print(f"Relations traitees : {total}")
                batch.clear()

        # Dernier lot
        if batch:
            session.run(query, rows=batch).consume()
            total += len(batch)

    print("\nTransfert termine.")
    print("Groupes de communications traites :", total)

finally:
    cursor.close()
    driver.close()
    mongo.close()
