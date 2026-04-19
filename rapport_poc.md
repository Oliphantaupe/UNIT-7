# Rapport réflexif — PoC Big Data  
**UNIT-7 — Autonomous Instagram Bot Analytics**  
UE28 Big Data · Bloc 2 Q2 · Arsène Le Blois

---

## 1. Choix du sujet et questions initiales

J'ai créé UNIT-7 : un bot Instagram autonome avec une personnalité persistante. Il scrape des mèmes depuis Reddit, génère des captions via Google Gemini, et poste deux fois par jour en incarnant une entité IA en crise existentielle.

Le sujet est naturellement riche en données : chaque post génère des métadonnées (subreddit source, score Reddit, type de contenu, timestamp), chaque caption génère une observation mémorisée, et le corpus de 21 544 posts Reddit constitue un dataset d'entraînement pour le prédicteur d'engagement.

**Questions que je voulais répondre avec les données :**

- Quels subreddits produisent le contenu le plus engageant (score Reddit le plus élevé) ?
- Les horaires de publication (9h et 19h UTC) sont-ils bien choisis ?
- Le vocabulaire des captions générées évolue-t-il avec le temps ?
- La mémoire d'observation (rolling window de 12 observations) devient-elle plus riche au fil des posts ?
- Peut-on prédire le score Reddit d'un post à partir de son subreddit d'origine et de son âge ?

---

## 2. Architecture des données

Le projet suit une architecture Lambda simplifiée :

**Batch layer** — données historiques Pushshift (2016–2018) + scraping Reddit API  
**Speed layer** — scraping Reddit en temps réel via Kafka + Spark Structured Streaming  
**Serving layer** — SQLite (runtime bot) + Parquet (analytics Databricks)

Les données opérationnelles sont exportées de SQLite vers Parquet via `analytics/export.py` pour être analysées dans Databricks.

---

## 3. Dataset historique : de 36 GB à 0.45 GB

### Source

Le dataset historique provient de [Pushshift](https://huggingface.co/datasets/fddemarco/pushshift-reddit) sur HuggingFace : une archive des soumissions Reddit de 2016 à 2018, répartie en 36 fichiers Parquet mensuels (~1–1.5 GB chacun, soit environ 36–54 GB bruts).

La période 2016–2018 a été choisie délibérément : la plupart des subreddits ciblés (r/cursedmemes, r/okbuddyretard, r/surrealmemes, etc.) n'existaient pas avant 2016. Aller plus loin dans le passé n'aurait rien apporté.

### Comment la réduction a été faite

Le traitement est hybride : **pandas pour le filtrage par shard, Spark pour l'écriture finale**.

**Pourquoi pandas et pas Spark pour l'ingestion ?**  
Chaque shard est traité séquentiellement (download → filter → append). Une fois filtré, un shard de 1.5 GB tient facilement en RAM. Lancer un cluster Spark pour lire 1.5 GB à la fois aurait ajouté de l'overhead sans bénéfice réel. Spark intervient à la fin, pour écrire le parquet consolidé (`build_corpus.py` utilise une `SparkSession` locale avec `local[*]`).

**Filtres appliqués à chaque shard** (`analytics/ingest_pushshift.py`) :

| Filtre | Critère | Justification |
|---|---|---|
| Subreddit | Liste blanche de 63 subs | Pertinence thématique (mèmes, horreur, absurde) |
| Score minimal | ≥ 5 upvotes | Élimine le spam et le contenu jamais vu |
| Titre présent | Non nul, non vide | Requis pour le RAG et l'analyse textuelle |
| Type de post | Image/galerie uniquement | UNIT-7 ne poste que des visuels |
| Domaines bloqués | Alamy, Getty, Shutterstock... | Exclut les images watermarkées |
| Déduplification | Par `id` Reddit | Même post peut apparaître dans plusieurs shards |
| Top-N par score | 50 000 max par subreddit | Garde les meilleurs posts, pas les premiers rencontrés |

**Résultat** : environ 0.45 GB de données — les posts les mieux scorés des 63 subreddits sur 36 mois.

### Comment la qualité et la pertinence ont été analysées

1. **Score Reddit comme proxy de qualité** : un post avec score ≥ 5 a au minimum été vu et approuvé par des humains. Le top-N par score garantit qu'on garde les posts qui ont réellement résonné dans leur communauté.

2. **Distribution par subreddit** : après ingestion, j'ai vérifié que chaque subreddit cible était bien représenté. Les subs avec < 1 000 posts sont signalés (ils ont simplement moins d'historique dans Pushshift).

3. **Cohérence temporelle** : le script signale les subreddits créés après 2016 (peu de données pour des raisons légitimes, pas un problème de pipeline).

4. **Analyse Spark dans le notebook** (section 7) : percentiles de score, distribution par bucket (< 100 / 100–500 / 500–2k / 2k+), et heatmap temporelle — pour s'assurer que le dataset n'est pas biaisé vers une période ou un sub en particulier.

---

## 4. Ce que l'analyse Spark a révélé

**Sur les données opérationnelles (posts UNIT-7) :**
- La distribution horaire confirme que les slots 9h et 19h UTC fonctionnent
- r/hmmm et r/cursedmemes dominent en volume et en score moyen
- Le vocabulaire des captions contient effectivement des termes systémiques ("logged", "observed", "process") — cohérent avec la personnalité
- Les observations s'allongent légèrement avec le temps, signe que le contexte accumulé enrichit les outputs de Gemini

**Sur le corpus Pushshift :**
- Score très asymétrique : médiane ~50, moyenne ~300, max > 100 000 (viral outliers)
- Les subs "absurdist" (r/surrealmemes, r/nukedmemes) ont des scores moyens plus élevés que les subs mainstream
- La similarité cross-subreddit (FAISS neighbors) montre que r/cursedmemes et r/oddlyterrifying partagent souvent les mêmes "voisins" — sens intuitif

**Sur le ML (prédiction de score) :**
- Le R² est faible (~0.05–0.15), ce qui était attendu : le score Reddit dépend de la viralité du moment, pas seulement du subreddit. C'est une observation utile en soi — le subreddit explique peu la performance individuelle.
- Random Forest performe légèrement mieux que la régression linéaire, mais les deux sont limités par la nature très bruitée du signal.

---

## 5. Dashboard (Plotly Dash)

Le dashboard (`dashboard/dash_app.py`) est un panneau de contrôle opérationnel avec :

- **Overview** : 4 KPIs (posts, observations, entités, uptime), graphique d'activité, top subreddits, snapshot de personnalité
- **Posts** : historique des posts avec expand pour voir caption complète, score Reddit, force de contenu
- **Corpus** : distribution des 21 544 posts par subreddit, modèle de prédiction avec résultats predicted vs actual
- **Observations** : timeline des observations mémorisées
- **Entity Brain** : graphe des entités connues avec compteur d'encounters
- **Personality** : version actuelle + historique d'évolution
- **User Profiles** : profils des commentateurs Instagram suivis
- **Replies** : historique des réponses générées
- **Queue** : file d'attente pour les reposts manuels
- **Control** : trigger des runs bot depuis le dashboard, logs live en temps réel

---

## 6. Streaming (Kafka + Spark Structured Streaming)

Le layer streaming (`analytics/streaming/`) simule l'ingestion en temps réel :

- `producer.py` : scrape Reddit en continu et publie dans un topic Kafka `reddit-feed`
- `consumer.py` : Spark Structured Streaming lit le topic, filtre et agrège en micro-batches

En production réelle, ce layer alimenterait le `content_pool` du bot en temps réel plutôt que de dépendre d'un scraping ponctuel au moment du run.

---

## 7. Ce que je referais différemment

- **Spark pour tout le filtrage Pushshift** : même si pandas était pragmatique, refactorer `ingest_pushshift.py` pour utiliser Spark distribué permettrait de traiter tous les shards en parallèle et rendrait le pipeline plus cohérent avec le reste de la stack.
- **Plus de features ML** : longueur du titre, heure de post, présence de mots-clés — le modèle est trop limité avec seulement subreddit + âge.
- **Persist les modèles ML** : les pipelines Spark ML ne sont pas sauvegardés, ce qui force un ré-entraînement à chaque analyse.
- **Meilleure séparation batch/speed** : actuellement le streaming est une démo locale (Docker). Le connecter au vrai runtime bot aurait rendu le projet bout-en-bout.

---

*Le bot tourne actuellement en local, déclenché manuellement (ou depuis le dashboard). Le déploiement sur Render (cron job 9h/19h UTC) est prévu mais pas encore mis en place. Analytics : Databricks Community Edition. Code source : github.com/Oliphantaupe/UNIT-7*
