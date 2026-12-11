# Redis – Statistiques et traitement des événements

## 1. Présentation

Redis est utilisé comme composant de traitement en mémoire dans notre plateforme Big Data Analytics.

Son rôle est différent de celui de MongoDB et Neo4j :

- MongoDB assure le stockage des documents réseau.
- Neo4j représente les relations entre les hôtes.
- Redis permet de gérer rapidement les statistiques et les événements réseau.

Redis est particulièrement adapté au stockage de compteurs et au traitement de flux d'événements.

## 2. Configuration de Redis

Redis a été déployé à l'aide de Docker Compose.

La connexion au service a été vérifiée avec la commande suivante :

```bash
docker compose exec redis redis-cli PING
```

Résultat attendu :

```text
PONG
```

Ce résultat confirme que le service Redis est accessible.

## 3. Structures de données utilisées

Deux structures principales ont été utilisées dans le cadre de cette première implémentation.

### 3.1. Redis Hash : stockage des statistiques

Un Hash Redis a été créé pour stocker les statistiques du trafic réseau.

La clé utilisée est :

`iot23:stats`

Exemple de commande :

```bash
docker compose exec redis redis-cli HSET iot23:stats total_flows 1000 malicious 717 benign 283
```

Pour consulter les valeurs :

```bash
docker compose exec redis redis-cli HGETALL iot23:stats
```

Les champs utilisés sont :

| Champ | Description |
|---|---|
| `total_flows` | Nombre total de flux traités. |
| `malicious` | Nombre de flux malveillants. |
| `benign` | Nombre de flux légitimes. |
| `other` | Nombre de flux appartenant à d'autres catégories. |

### 3.2. Redis Streams : gestion des événements réseau

Redis Streams a été utilisé pour stocker des événements représentant les communications réseau.

Le nom du Stream utilisé est :

`iot23:flows`

Exemple d'ajout d'un événement :

```bash
docker compose exec redis redis-cli XADD iot23:flows "*" src_ip "0.0.0.0" dst_ip "255.255.255.255" proto "udp" label "benign"
```

Pour consulter les événements :

```bash
docker compose exec redis redis-cli XRANGE iot23:flows - + COUNT 5
```

Pour connaître le nombre d'événements stockés :

```bash
docker compose exec redis redis-cli XLEN iot23:flows
```

Redis Streams fournit une structure adaptée à l'enregistrement séquentiel des événements et pourra servir de base à un futur traitement par consommateurs.

## 4. Intégration MongoDB vers Redis

Un script Python nommé `mongo_to_redis.py` a été développé pour transférer les flux réseau depuis MongoDB vers Redis Streams.

Le script utilise :

- PyMongo pour récupérer les documents MongoDB.
- Le client Python Redis pour établir la connexion.
- Redis Streams pour enregistrer les événements.

### Informations transférées

Chaque événement peut contenir les informations suivantes :

- Identifiant du flux.
- Horodatage.
- Adresse IP source.
- Adresse IP destination.
- Protocole.
- Classification du trafic.
- Identifiant de la capture.

### Premier test d'intégration

Le premier test a permis de transférer avec succès :

**100 flux réels provenant de MongoDB vers Redis Streams.**

La taille du Stream a ensuite été vérifiée à l'aide de la commande `XLEN`.

## 5. Calcul des statistiques du trafic

Un deuxième script Python nommé `redis_stats.py` a été développé pour calculer les statistiques du trafic à partir des données MongoDB et enregistrer les résultats dans Redis.

Le script effectue notamment :

1. La récupération des flux réseau.
2. Le comptage des différentes catégories de trafic.
3. Le calcul du nombre total de flux.
4. Le stockage des résultats dans un Hash Redis.

### Résultats du test initial

Le premier test statistique a porté sur 1 000 flux.

| Indicateur | Résultat |
|---|---:|
| Nombre total de flux | 1 000 |
| Flux malveillants | 717 |
| Flux légitimes | 283 |
| Autres catégories | 0 |

Ces résultats correspondent uniquement à l'échantillon testé et non à l'ensemble du jeu de données.

Les statistiques ont été calculées et stockées avec succès dans Redis.

## 6. Principales commandes Redis utilisées

| Commande | Fonction |
|---|---|
| `PING` | Vérifier la disponibilité du service. |
| `HSET` | Enregistrer des statistiques dans un Hash. |
| `HGETALL` | Récupérer les champs et les valeurs d'un Hash. |
| `XADD` | Ajouter un événement dans un Stream. |
| `XRANGE` | Lire les événements d'un Stream. |
| `XLEN` | Connaître le nombre d'événements d'un Stream. |

## 7. Intérêt de Redis dans le projet

Redis complète les fonctionnalités de MongoDB et Neo4j en fournissant une couche de traitement rapide.

Les Hash permettent de consulter rapidement les statistiques sans recalculer systématiquement toutes les valeurs.

Les Streams permettent de préparer un mécanisme de traitement événementiel, de rejeu des événements et d'analyse temporelle.

Redis fonctionnant principalement en mémoire, l'objectif actuel n'est pas d'y stocker durablement les 161 millions de flux. MongoDB reste la base de stockage principale.

## 8. État actuel de l'implémentation

| Fonctionnalité | État |
|---|---|
| Déploiement Redis avec Docker | Réalisé |
| Test de connexion | Réussi |
| Création du Hash des statistiques | Réalisée |
| Création du Redis Stream | Réalisée |
| Transfert MongoDB vers Redis | Testé sur 100 flux |
| Calcul des statistiques | Testé sur 1 000 flux |
| Traitement complet du jeu de données | À réaliser |
| Analyse temporelle avancée | À développer |

## 9. Conclusion

Redis constitue la couche de traitement rapide de notre plateforme. Son utilisation permet de gérer des statistiques et des événements réseau, tout en préparant l'évolution vers des traitements plus avancés et temporels.
