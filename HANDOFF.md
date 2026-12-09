# Passation Partie A : base MongoDB IoT-23

## Connexion
- URI : `mongodb://localhost:27017` (Docker Compose, MongoDB 7), base `iot23`
- Collections : `flows` (325 309 946 documents, 23 captures) et `captures` (1 document de provenance par capture)
- Source : fichiers bruts Zeek `conn.log.labeled` (Stratosphere), aucune copie Kaggle.

## Schéma d'un flux (collection `flows`)
capture_id, ts (datetime), ts_epoch (float, secondes), uid, src_ip, src_port, dst_ip, dst_port, proto, service, duration, src_bytes, dst_bytes, conn_state, missed_bytes, history, src_pkts, src_ip_bytes, dst_pkts, dst_ip_bytes, label (benign/malicious), detailed_label.
Champs absents = valeur manquante (ex. `service`, `history`, `duration` parfois). `local_orig` et `local_resp` sont toujours vides et ne sont pas stockés.

## Index disponibles
capture_id+uid, src_ip+ts, dst_ip+ts, ts, ts_epoch+capture_id, label+detailed_label, proto+dst_port.
Toujours filtrer sur un index : un scan complet prend environ 2 à 3 minutes.

## Exemples de requêtes (pymongo)
- Flux d'une capture : `flows.find({"capture_id": "CTU-IoT-Malware-Capture-1-1"})`
- Flux d'une IP sur une plage : `flows.find({"src_ip": ip, "ts": {"$gte": t0, "$lt": t1}}).sort("ts", 1)`
- Flux d'une capture dans l'ordre du temps : `flows.find({"capture_id": c}).sort("ts_epoch", 1)`

## Partie B (Neo4j / Redis)
Nœuds : src_ip, dst_ip. Relations : un flux. Champs utiles : dst_port, proto, src_bytes, dst_bytes, label. `ts` est un vrai datetime, utilisable pour les fenêtres temporelles et le rejeu Redis Streams (trier par ts_epoch). Lire par capture, jamais toute la collection d'un coup.

## Partie C (classifieurs)
- Déséquilibre global : 294 449 255 malveillants (90,5 %) contre 30 860 691 bénins (9,5 %). Voir `clean/desequilibre_par_capture.csv`.
- 12 captures sont à plus de 99 % malveillantes : accuracy trompeuse, utiliser précision, rappel, F1 et matrice de confusion.
- Découpage conseillé SANS fuite : par capture (par exemple test sur 35-1 et 43-1, qui sont les seules avec beaucoup de bénins).
- À NE PAS utiliser comme features : src_ip, dst_ip, ts, ts_epoch, uid, capture_id (risque de surapprentissage propre à ce jeu de données). `detailed_label` n'est qu'une cible (multi-classe), jamais une feature.
- Valeurs manquantes : à imputer ou à encoder explicitement (ex. service manquant = "none", duration/octets manquants = 0 avec un indicateur).