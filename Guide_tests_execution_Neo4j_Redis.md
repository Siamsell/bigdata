# Guide de test et d’exécution — Neo4j et Redis

Ce document regroupe les commandes pour démarrer les services, exécuter les scripts et vérifier les résultats de la partie **Neo4j + Redis** du projet IoT-23.

> Les commandes sont prévues pour Windows (CMD) et pour le dossier `C:\Users\hp\bigdata`.
> Elles supposent que les trois scripts déjà créés sont placés à la racine du projet :
> `transfer.py`, `redis_stats.py` et `mongo_to_redis.py`.
> Si tu les ranges dans `scripts\`, ajoute simplement `scripts\` devant leur nom.

---

## 1. Ouvrir le dossier du projet

```cmd
cd /d C:\Users\hp\bigdata
```

Vérifier que les scripts sont présents :

```cmd
dir
dir transfer.py redis_stats.py mongo_to_redis.py
```

## 2. Démarrer les conteneurs Docker

Démarrer MongoDB, Neo4j et Redis :

```cmd
docker compose up -d
```

Vérifier leur état :

```cmd
docker compose ps
```

Les trois services doivent être indiqués comme `Up` ou `running`.

Afficher les journaux en cas de problème :

```cmd
docker compose logs mongo
docker compose logs neo4j
docker compose logs redis
```

## 3. Vérifier les connexions

### 3.1 Vérifier MongoDB

```cmd
docker exec -it bigdata-mongo-1 mongosh
```

Dans `mongosh` :

```javascript
show dbs
use iot23
db.flows.countDocuments()
db.flows.findOne()
```

La commande `countDocuments()` affiche le nombre de documents actuellement importés. Il ne faut pas le présenter comme le nombre complet du dataset si l’import n’est pas terminé.

Quitter :

```javascript
exit
```

### 3.2 Vérifier Neo4j

Ouvrir Neo4j Browser :

```text
http://localhost:7474
```

Connexion :
- Username : `neo4j`
- Password : `password123`

Tester avec cette requête Cypher dans Neo4j Browser :

```cypher
RETURN "Neo4j fonctionne !" AS message;
```

Vérifier les nœuds et relations déjà présents :

```cypher
MATCH (n)
RETURN count(n) AS nombre_de_noeuds;
```

```cypher
MATCH ()-[r]->()
RETURN count(r) AS nombre_de_relations;
```

### 3.3 Vérifier Redis

```cmd
docker exec -it bigdata-redis-1 redis-cli PING
```

Résultat attendu :

```text
PONG
```

## 4. Exécuter le script Neo4j

Le script `transfer.py` transfère les communications agrégées depuis MongoDB vers Neo4j.

Depuis le dossier du projet :

```cmd
python transfer.py
```

Attendre la fin du traitement. Le temps d’exécution dépend du nombre de documents et des ressources de la machine.

### Vérifier le graphe dans Neo4j Browser

Nombre de machines représentées :

```cypher
MATCH (h:Host)
RETURN count(h) AS nombre_hosts;
```

Nombre de communications représentées :

```cypher
MATCH (:Host)-[r:COMMUNICATES]->(:Host)
RETURN count(r) AS nombre_communications;
```

Afficher un extrait du graphe :

```cypher
MATCH (a:Host)-[r:COMMUNICATES]->(b:Host)
RETURN a, r, b
LIMIT 100;
```

Afficher les communications les plus fréquentes :

```cypher
MATCH (a:Host)-[r:COMMUNICATES]->(b:Host)
RETURN a.ip AS source,
       b.ip AS destination,
       r.protocol AS protocole,
       r.label AS label,
       r.count AS nombre_flux
ORDER BY nombre_flux DESC
LIMIT 20;
```

> Si une propriété n’apparaît pas dans le résultat, vérifie les noms de propriétés réellement créés par ton script. Ne modifie pas les données pour faire correspondre artificiellement cette requête.

## 5. Exécuter le script des statistiques Redis

Le script `redis_stats.py` calcule les statistiques à partir des données MongoDB et les enregistre dans Redis.

```cmd
python redis_stats.py
```

Vérifier les statistiques enregistrées :

```cmd
docker exec -it bigdata-redis-1 redis-cli HGETALL iot23:stats
```

Vérifier une valeur précise :

```cmd
docker exec -it bigdata-redis-1 redis-cli HGET iot23:stats total_flows
```

Les champs attendus selon le script sont notamment :
- `total_flows`
- `malicious`
- `benign`
- `other`

Les valeurs doivent correspondre au périmètre réellement traité par l’agrégation MongoDB.

## 6. Exécuter le script Redis Streams

Le script `mongo_to_redis.py` envoie un lot limité de flux vers Redis Streams. Il sert à tester le traitement d’événements ; le Stream n’est pas destiné à conserver les 161 millions de documents en mémoire.

```cmd
python mongo_to_redis.py
```

Vérifier le nombre d’événements dans le Stream :

```cmd
docker exec -it bigdata-redis-1 redis-cli XLEN iot23:flows
```

Afficher quelques événements :

```cmd
docker exec -it bigdata-redis-1 redis-cli XREVRANGE iot23:flows + - COUNT 5
```

La longueur du Stream peut inclure un événement de test ajouté manuellement auparavant. Compare le résultat avec le nombre d’événements annoncé par le script.

## 7. Vérification finale

Exécuter ces commandes pour contrôler les trois composants :

```cmd
docker compose ps
docker exec -it bigdata-redis-1 redis-cli PING
docker exec -it bigdata-redis-1 redis-cli HGETALL iot23:stats
docker exec -it bigdata-redis-1 redis-cli XLEN iot23:flows
```

Puis, dans Neo4j Browser :

```cypher
MATCH (h:Host)
RETURN count(h) AS hosts;
```

```cypher
MATCH ()-[r:COMMUNICATES]->()
RETURN count(r) AS communications;
```

---

## 8. Ordre conseillé pour la démonstration

1. `docker compose up -d` — démarrer les services.
2. Vérifier MongoDB, Neo4j et Redis.
3. `python transfer.py` — construire/mettre à jour le graphe Neo4j.
4. Exécuter les requêtes Cypher et afficher le graphe.
5. `python redis_stats.py` — calculer et stocker les statistiques.
6. `python mongo_to_redis.py` — alimenter le Redis Stream avec un lot.
7. Vérifier le Hash et le Stream avec `redis-cli`.

## 9. Arrêter les services

Pour arrêter les conteneurs sans supprimer les volumes :

```cmd
docker compose stop
```

Pour les redémarrer plus tard :

```cmd
docker compose start
```

**Attention :** ne lance pas `docker compose down -v` pour un simple arrêt. L’option `-v` peut supprimer les volumes et donc les données persistantes des bases.

---

## 10. Points à signaler dans le rapport

- MongoDB est la source des données utilisée par les scripts de cette partie.
- Neo4j représente les hôtes et leurs communications sous forme de graphe.
- Redis conserve les statistiques calculées et permet de tester le traitement d’événements avec Redis Streams.
- Le Stream est limité à un lot/une fenêtre d’événements pour éviter de charger tout le dataset dans Redis.
- Le nombre de documents MongoDB observé doit être indiqué comme le nombre effectivement importé au moment du test. Ne pas annoncer que les 23 captures sont intégralement traitées sans avoir vérifié l’import complet.
- Conserver les sorties des commandes, les captures Neo4j Browser et les résultats Redis comme preuves de test.
