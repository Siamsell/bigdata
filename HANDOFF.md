# Passation Partie A : base MongoDB IoT-23

Document pour la Partie B (Neo4j, Redis) et la Partie C (features, classifieurs).

## 1. Connexion
- Base : `iot23`. Collections : `flows` (un document par flux) et `captures` (fiche de provenance par capture).
- Chaîne de connexion (machine de Rania) : `mongodb://localhost:27017`
- Démarrage : `docker compose up -d` dans le dossier du projet.

## 2. Contenu chargé
- Source : fichiers bruts officiels Zeek `conn.log.labeled` (Stratosphere IPS). Aucune version Kaggle ou prétraitée.
- 19 captures chargées, 75 304 710 flux (égal au nombre de lignes conservées par le parseur, 0 écart).
- Période : du 2018-05-09 15:30:31 UTC au 2019-09-21 00:39:50 UTC.
- NON chargées : les 4 plus grosses captures (17-1, 33-1, 39-1, 43-1, environ 35 Go de texte). Raison : temps et espace disque. Le jeu chargé n'est donc pas les 325 millions de flux du jeu complet.
- Taille MongoDB : données 29 789 Mo, stockage compressé 5 423 Mo, index 6 679 Mo (mesure avant le dernier index).

## 3. Schéma d'un document `flows`
`capture_id, uid, ts (date), ts_epoch (nombre), src_ip, src_port, dst_ip, dst_port, proto, service, duration, src_bytes, dst_bytes, conn_state, missed_bytes, history, src_pkts, src_ip_bytes, dst_pkts, dst_ip_bytes, label, detailed_label`
- Un champ manquant dans le fichier brut (`-`) est ABSENT du document (pas de valeur 0 inventée). Cela concerne par exemple `service`, `duration`, `history`.
- `local_orig` et `local_resp` ne sont pas stockés : vides à 100 % dans IoT-23.
- `ts` est une vraie date MongoDB mais n'a que la milliseconde. Pour ordonner des flux de façon exacte, utiliser `ts_epoch` (secondes avec décimales).
- `label` vaut `benign` ou `malicious`. `detailed_label` vaut `none` pour les flux bénins.
- Identifiant unique d'un flux : le couple `(capture_id, uid)`.

## 4. Index existants
| Index | Usage |
|---|---|
| `(capture_id, uid)` unique | pas de doublon si on relance le chargement |
| `(src_ip, ts)` | flux d'une IP source dans le temps |
| `(dst_ip, ts)` | flux vers une IP destination |
| `(label, detailed_label)` | filtres par classe |
| `(ts)` | fenêtres temporelles |
| `(proto, dst_port)` | filtres par service |
| `(capture_id, ts_epoch)` | lire une capture dans l'ordre du temps (rejeu Redis Streams) |

Temps de construction mesurés sur 75 M de flux : `ts` 95,9 s (borne haute, reprise après redémarrage), `proto+dst_port` 113,4 s, `capture_id+ts_epoch` 138,7 s. Les trois autres index n'ont pas été chronométrés (crash de Docker pendant la construction).

## 5. Répartition des classes (chiffres réels)
- benign : 8 866 191 (11,8 %). malicious : 66 438 519 (88,2 %).
- detailed_label : PartOfAHorizontalPortScan 35 611 571 ; Okiru 24 960 141 ; none 8 866 191 ; DDoS 5 817 738 ; C&C-HeartBeat 21 561 ; C&C 16 967 ; Attack 8 717 ; C&C-PartOfAHorizontalPortScan 888 ; C&C-HeartBeat-Attack 834 ; C&C-FileDownload 39 ; C&C-Torii 30 ; FileDownload 17 ; C&C-HeartBeat-FileDownload 11 ; Okiru-Attack 3 ; C&C-Mirai 2.
- Protocoles : tcp 74 714 198 ; udp 554 911 ; icmp 35 601.
- Les classes rares (moins de 100 flux) ne permettent pas un classifieur multi-classe fiable : les regrouper ou les écarter.

## 6. Pour la Partie B (Neo4j, Redis)
- Lire une capture dans l'ordre : `db.flows.find({capture_id: "..."}).sort({ts_epoch: 1})` (index prévu).
- Flux d'une IP : `db.flows.find({src_ip: "192.168.2.5", ts: {$gte: d1, $lt: d2}})`.
- Les IP sont des chaînes de caractères.
- Charger Neo4j par lots (par capture), pas les 75 M d'un coup.

## 7. Pour la Partie C (features, classifieurs)
- Ne PAS utiliser comme features : `src_ip`, `dst_ip`, `ts`, `ts_epoch`, `uid`, `capture_id` (risque de surapprentissage au jeu de données).
- Features numériques possibles : `duration, src_bytes, dst_bytes, src_pkts, dst_pkts, src_ip_bytes, dst_ip_bytes, missed_bytes, dst_port, proto, conn_state`. Pour les valeurs absentes, décider et documenter (par exemple 0 pour `duration` absente, avec un indicateur « absent »).
- Attention au découpage train/test : presque tous les flux bénins sont dans la capture 35-1 (environ 8,26 M sur 8,87 M, calcul fait à partir du tableau qualité). Un découpage par capture mettrait presque tout le bénin d'un seul côté. Proposer un découpage par capture pour les malveillants et un découpage temporel au sein de 35-1, à valider avec Rania.
- Déséquilibre : 88 % de malveillant. Utiliser rappel, précision, F1 et matrice de confusion, pas seulement l'exactitude.
- Les agrégations sur toute la base prennent 76 à 102 s : pré-calculer les résumés pour le tableau de bord.

## 8. Benchmark (médiane de 3 exécutions, 75 304 710 flux)
| Requête | Résultats | Avec index | Scan complet | Gain |
|---|---|---|---|---|
| Une IP source, 1 heure | 7 284 | 0,004 s | 31,1 s | x7 566 |
| Fenêtre de 10 minutes | 1 313 | 0,004 s | 35,9 s | x9 513 |
| tcp vers le port 23 | 33,5 M | 7,3 s | 40,8 s | x5,6 |
| Tous les flux malveillants | 66,4 M | 13,9 s | 43,6 s | x3,1 |

L'index aide beaucoup quand la requête est sélective, peu quand elle touche presque toutes les données.

## 9. Partager la base (commandes NON TESTÉES)
```
docker compose exec -T mongo mongodump --db iot23 --archive --gzip > iot23.archive.gz
docker compose exec -T mongo mongorestore --archive --gzip --drop < iot23.archive.gz
```
Prévoir un fichier de plusieurs Go. Les index sont recréés à la restauration, ce qui prend du temps.