# MongoDB – Stockage des données IoT-23

## 1. Présentation

MongoDB est utilisé comme système principal de stockage des données dans notre plateforme Big Data Analytics basée sur le jeu de données IoT-23.

Son rôle est de stocker les enregistrements des communications réseau sous forme de documents BSON.

Ce choix permet de gérer efficacement des données volumineuses et structurées autour des flux réseau, sans imposer un schéma relationnel classique.

## 2. Organisation de la base de données

La base de données utilisée est :

`iot23`

Elle contient principalement deux collections :

| Collection | Description |
|---|---|
| `captures` | Contient les informations relatives aux captures réseau. |
| `flows` | Contient les enregistrements individuels des communications réseau. |

La collection `flows` constitue la principale source de données exploitée par les autres composants de la plateforme.

## 3. Structure d'un document réseau

Chaque document représente un flux de communication entre deux hôtes.

Exemple :

```json
{
  "capture_id": "CTU-IoT-Malware-Capture-60-1",
  "ts": "2019-09-21T00:39:50.773Z",
  "uid": "ChLFLFZumxpFdFbV8",
  "src_ip": "192.168.1.195",
  "src_port": 123,
  "dst_ip": "212.111.30.190",
  "dst_port": 123,
  "proto": "udp",
  "duration": 0.007994,
  "src_bytes": 96,
  "dst_bytes": 96,
  "conn_state": "SF",
  "missed_bytes": 0,
  "src_pkts": 2,
  "dst_pkts": 2,
  "label": "benign",
  "detailed_label": "none"
}
```

### Description des principaux attributs

| Attribut | Description |
|---|---|
| `capture_id` | Identifiant de la capture réseau. |
| `ts` | Date et heure du flux. |
| `uid` | Identifiant de connexion fourni par le jeu de données. |
| `src_ip` | Adresse IP source. |
| `dst_ip` | Adresse IP destination. |
| `src_port` | Port source. |
| `dst_port` | Port destination. |
| `proto` | Protocole de communication, par exemple TCP ou UDP. |
| `duration` | Durée de la communication. |
| `src_bytes` | Nombre d'octets envoyés par la source. |
| `dst_bytes` | Nombre d'octets envoyés par la destination. |
| `src_pkts` | Nombre de paquets envoyés par la source. |
| `dst_pkts` | Nombre de paquets envoyés par la destination. |
| `label` | Classification principale du trafic. |
| `detailed_label` | Classification détaillée du trafic. |

## 4. Importation et inspection des données

Le jeu de données IoT-23 a été importé dans MongoDB.

Plusieurs vérifications ont été réalisées afin de contrôler :

- La disponibilité de la base et des collections.
- La structure des documents.
- La présence des attributs réseau.
- Les différentes catégories de trafic.
- Les informations relatives aux captures.

Commandes utilisées :

```javascript
use iot23

show collections

db.flows.findOne()

db.captures.findOne()
```

Pour obtenir une estimation du nombre de documents :

```javascript
db.flows.estimatedDocumentCount()
```

Pour examiner la répartition des catégories :

```javascript
db.flows.aggregate([
  {
    $group: {
      _id: "$label",
      total: { $sum: 1 }
    }
  }
])
```

## 5. Intégration avec les autres technologies

MongoDB représente la source centrale des données de la plateforme.

Des scripts Python utilisant PyMongo permettent de récupérer les flux et de transmettre les informations nécessaires aux autres composants :

- **Neo4j :** construction d'un graphe représentant les communications entre les hôtes.
- **Redis :** stockage des statistiques de trafic et alimentation d'un flux d'événements avec Redis Streams.

Cette organisation permet de séparer le stockage documentaire, l'analyse des relations et le traitement rapide des statistiques.


## 6. Conclusion

MongoDB constitue la couche de stockage documentaire de notre plateforme. Il centralise les flux réseau et fournit les données nécessaires aux scripts Python ainsi qu'aux autres systèmes de gestion de données utilisés dans le projet.
