# Architecture et intégration des bases de données

## 1. Présentation générale

Le projet consiste à développer une plateforme Big Data Analytics permettant d'exploiter le jeu de données IoT-23 afin d'étudier les communications réseau et les différentes catégories de trafic.

L'architecture repose sur trois systèmes de gestion de données NoSQL :

- MongoDB pour le stockage documentaire.
- Neo4j pour la représentation graphique des communications.
- Redis pour les statistiques et le traitement des événements.

Docker Compose permet de déployer les différents services dans un environnement local.

## 2. Architecture globale

```text
                  JEU DE DONNÉES IoT-23
                            |
                            v
                       MongoDB
                    Stockage des flux
                       /       \
                      /         \
                     v           v
                  Neo4j        Redis
                Graphe réseau  Statistiques
                des hôtes      et Streams
```

MongoDB représente la source principale des données.

Des scripts Python assurent l'intégration entre les différents composants.

## 3. Rôle de chaque technologie

| Technologie | Rôle dans la plateforme |
|---|---|
| MongoDB | Stockage des documents représentant les flux réseau. |
| Neo4j | Modélisation des communications sous forme de graphe. |
| Redis | Stockage rapide des statistiques et des événements. |
| Python | Extraction, transformation et transfert des données. |
| Docker Compose | Déploiement et gestion des services. |

## 4. Intégration MongoDB et Neo4j

Le premier mécanisme d'intégration développé permet de transférer des informations depuis MongoDB vers Neo4j.

Le script concerné est :

`transfer.py`

### Fonctionnement

1. Connexion à MongoDB.
2. Récupération des flux réseau.
3. Extraction des adresses IP source et destination.
4. Création ou réutilisation des nœuds `Host`.
5. Création des relations `COMMUNICATES_WITH`.

Cette intégration permet de passer d'une représentation documentaire des communications à une représentation graphique.

### Résultat du premier test

Le transfert initial de 1 000 flux vers Neo4j a été réalisé avec succès.

Le graphe obtenu a été visualisé dans Neo4j Browser.

## 5. Intégration MongoDB et Redis

Le deuxième mécanisme d'intégration permet d'alimenter Redis à partir des données MongoDB.

Deux scripts Python ont été développés.

### 5.1. Transfert des événements

Script :

`mongo_to_redis.py`

Ce script récupère les flux depuis MongoDB et les enregistre dans un Redis Stream nommé :

`iot23:flows`

Le test initial a permis de transférer 100 événements réels.

### 5.2. Calcul des statistiques

Script :

`redis_stats.py`

Ce script calcule les statistiques des catégories de trafic et enregistre les résultats dans un Hash Redis.

Le test initial sur 1 000 flux a produit les résultats suivants :

| Indicateur | Valeur |
|---|---:|
| Total des flux | 1 000 |
| Malveillants | 717 |
| Légitimes | 283 |
| Autres | 0 |

Ces résultats sont limités à l'échantillon traité.

## 6. Environnement technique

Les services sont déployés à l'aide de Docker Compose.

| Service | Port |
|---|---:|
| MongoDB | 27017 |
| Neo4j Browser | 7474 |
| Neo4j Bolt | 7687 |
| Redis | 6379 |

Les bibliothèques Python utilisées sont :

- `pymongo` pour MongoDB.
- `neo4j` pour Neo4j.
- `redis` pour Redis.

## 7. Scripts développés

| Script | Description |
|---|---|
| `transfer.py` | Transfert des flux MongoDB vers Neo4j. |
| `mongo_to_redis.py` | Transfert des événements MongoDB vers Redis Streams. |
| `redis_stats.py` | Calcul et stockage des statistiques dans Redis. |

Les scripts sont exécutés depuis l'environnement Python local.

## 8. Installation et exécution

### Prérequis

- Docker Desktop.
- Python 3.12 ou version ultérieure.
- Git.

### Démarrage des services

```bash
docker compose up -d
```

Vérification :

```bash
docker compose ps
```

### Installation des dépendances

```bash
pip install pymongo neo4j redis
```

### Exécution des scripts

```bash
python transfer.py
```

```bash
python mongo_to_redis.py
```

```bash
python redis_stats.py
```

Les scripts doivent être exécutés depuis leur emplacement réel dans le dépôt et avec une configuration de connexion correspondant à l'environnement local.

## 9. État global de l'implémentation

| Composant | Réalisation |
|---|---|
| Environnement Docker | Configuré et testé |
| MongoDB | Importation et inspection des données |
| Neo4j | Modèle graphique et premier transfert testés |
| Redis Hash | Stockage des statistiques testé |
| Redis Streams | Création et transfert initial testés |
| Intégration Python | Développée et testée sur des échantillons |
| Graphe complet du jeu de données | À réaliser |
| Traitement complet des données dans Redis | À développer selon les besoins |
| Tableau de bord analytique | À développer |
| Évaluation des performances | À réaliser |


## 10. Conclusion

Cette architecture combine trois approches complémentaires de gestion des données.

MongoDB assure le stockage des flux réseau, Neo4j permet d'étudier les relations entre les hôtes et Redis apporte des mécanismes de traitement rapide des statistiques et des événements.

Les premières intégrations ont permis de valider le fonctionnement des composants et constituent une base pour la généralisation du traitement à plus grande échelle.
