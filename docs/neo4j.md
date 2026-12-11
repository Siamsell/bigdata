# Neo4j – Modélisation des communications réseau

## 1. Présentation

Neo4j est utilisé comme système de gestion de base de données orientée graphe dans notre projet Big Data Analytics.

Son objectif est de représenter les communications réseau sous forme de relations entre différents hôtes.

Cette approche facilite l'exploration des interactions entre les adresses IP et l'analyse des structures de communication.

## 2. Modèle de données

Le modèle de graphe repose sur deux éléments principaux.

### 2.1. Les nœuds Host

Chaque nœud `Host` représente un hôte du réseau, identifié par son adresse IP.

Exemple :

```cypher
(:Host {ip: "192.168.1.195"})
```

### 2.2. Les relations COMMUNICATES_WITH

La relation `COMMUNICATES_WITH` représente une communication orientée entre deux hôtes.

Exemple :

```cypher
(source:Host)-[:COMMUNICATES_WITH]->(destination:Host)
```

L'orientation de la relation permet de distinguer l'émetteur du destinataire.

## 3. Schéma du graphe

```text
          COMMUNICATES_WITH
   (Host) --------------------> (Host)
  Source IP                   Destination IP
```

Les relations peuvent contenir des propriétés supplémentaires :

- Identifiant de connexion.
- Protocole utilisé.
- Port source.
- Port destination.
- Classification du trafic.

## 4. Création de la contrainte d'unicité

Une contrainte d'unicité a été créée sur la propriété `ip` des nœuds `Host`.

```cypher
CREATE CONSTRAINT host_ip IF NOT EXISTS
FOR (h:Host)
REQUIRE h.ip IS UNIQUE;
```

Cette contrainte permet d'éviter la création de plusieurs nœuds représentant la même adresse IP.

## 5. Intégration MongoDB vers Neo4j

Un script Python nommé `transfer.py` a été développé pour transférer les informations des flux réseau depuis MongoDB vers Neo4j.

Les bibliothèques utilisées sont :

- **PyMongo :** connexion et récupération des documents MongoDB.
- **Neo4j Python Driver :** connexion et interaction avec Neo4j.
- **Python :** extraction et transformation des informations.

### Déroulement du transfert

1. Connexion à MongoDB.
2. Récupération des documents représentant les flux réseau.
3. Extraction des adresses IP source et destination.
4. Extraction des attributs de communication.
5. Création ou réutilisation des nœuds `Host`.
6. Création des relations de communication dans Neo4j.

### Premier test d'intégration

Le premier test a permis de transférer avec succès :

**1 000 flux réseau vers Neo4j.**

Ce test a permis de valider la connexion entre les deux bases, le modèle de graphe et le fonctionnement du transfert Python.

## 6. Visualisation du graphe

La visualisation est réalisée directement dans Neo4j Browser.

Requête utilisée :

```cypher
MATCH (s:Host)-[r:COMMUNICATES_WITH]->(d:Host)
RETURN s, r, d
LIMIT 50;
```

Cette requête affiche les hôtes sources, les hôtes destinataires et leurs relations de communication.

Pour examiner les résultats sous forme de tableau :

```cypher
MATCH (s:Host)-[r:COMMUNICATES_WITH]->(d:Host)
RETURN
    s.ip AS source,
    d.ip AS destination,
    r.label AS classification,
    r.proto AS protocole
LIMIT 50;
```

## 7. Intérêt de Neo4j dans le projet

Neo4j complète MongoDB en apportant une représentation orientée relations des communications réseau.

Alors que MongoDB stocke les enregistrements individuels, Neo4j permet d'explorer les relations entre les différents hôtes.

Cette représentation pourra servir à :

- Identifier les hôtes ayant de nombreuses connexions.
- Explorer les relations entre les machines.
- Étudier les comportements de communication.
- Rechercher des structures de communication inhabituelles.
- Analyser les relations associées au trafic malveillant.

## 8. État actuel de l'implémentation

| Fonctionnalité | État |
|---|---|
| Déploiement de Neo4j avec Docker | Réalisé |
| Connexion à la base | Testée |
| Contrainte d'unicité des hôtes | Créée |
| Script Python d'intégration | Développé |
| Transfert initial de 1 000 flux | Réussi |
| Visualisation du graphe | Testée |
| Construction du graphe complet | À réaliser |

Le graphe actuel constitue une première validation sur un échantillon limité. Il ne représente pas encore l'ensemble des communications du jeu de données IoT-23.

## 9. Conclusion

Neo4j constitue la couche de modélisation graphique de notre plateforme. Il transforme les informations des flux réseau en relations entre hôtes et permet leur exploration à l'aide du langage de requête Cypher.
