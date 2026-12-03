---
title: Permis de travail — Démonstration
emoji: 🦺
colorFrom: green
colorTo: blue
sdk: streamlit
sdk_version: "1.68.0"
app_file: app.py
pinned: false
license: mit
---

# Permis de travail — version web de démonstration

Démonstration publique et interactive d'un progiciel de délivrance
des permis de travail : chaque demande est évaluée à partir d'une
analyse préliminaire des risques (APR), croisée avec les règles
d'incompatibilité entre travaux simultanés, et l'autorisation est
refusée automatiquement quand une combinaison critique est détectée.

Conçu par **Alicia Joyce Olama**, ingénieure QHSE
(contact : olamaaliciajoyce@gmail.com).

⚠️ **Données entièrement fictives.** Cette démonstration n'utilise
aucune donnée réelle et ne remplace pas un système de production.

## Ce que fait l'application

- **Accueil** : présentation du principe et scénario guidé en un
  clic (travaux à chaud demandés pendant un nettoyage actif, refus
  critique en dix secondes).
- **Demande de permis** : formulaire complet, évaluation automatique
  affichée (niveau de risque, conflits et sévérité, décision motivée),
  permis PDF téléchargeable si l'autorisation est accordée.
- **Registre de session** : les permis accordés pendant la session
  occupent leur zone et bloquent les demandes incompatibles
  suivantes, comme en conditions réelles.
- **Tableau de bord** : zones, activités et répartition des risques
  APR du jeu de démonstration.

## Lancer en local

```bash
pip install -r requirements.txt
streamlit run app.py
```

Puis ouvrir http://localhost:8501.

## Architecture

| Fichier | Rôle |
|---|---|
| `app.py` | Interface Streamlit (3 pages) |
| `service.py` | Couche service pure : évaluation, registre de session, PDF, tableau de bord |
| `moteur/` | Moteur métier du logiciel de bureau, copié à l'identique (`data_manager`, `risk_evaluator`, `compatibility`, `pdf_generator`) |
| `data/` | Jeu de données de démonstration, entièrement fictif |
| `tests/` | Tests automatisés de la couche service et de l'application |

## Déploiement gratuit — option 1 : Streamlit Community Cloud

1. Créer un compte gratuit sur https://share.streamlit.io avec le
   compte GitHub d'Alicia, puis créer un dépôt GitHub (public ou
   privé) contenant le contenu de ce dossier `version_web/`
   (`app.py`, `service.py`, `moteur/`, `data/`, `requirements.txt`,
   `.streamlit/`).
2. Sur Streamlit Community Cloud, cliquer **New app**, choisir le
   dépôt et la branche, fichier principal : `app.py`.
3. Cliquer **Deploy**. L'application est publiée sous une adresse du
   type `https://<nom>.streamlit.app`.
4. Aucune variable d'environnement ni secret n'est nécessaire.

## Déploiement gratuit — option 2 : Hugging Face Spaces

1. Créer un compte gratuit sur https://huggingface.co, puis
   **New Space** : nom libre, SDK = **Streamlit**, visibilité
   publique.
2. Envoyer le contenu de ce dossier `version_web/` dans le Space
   (par l'interface web ou par `git push`). Le présent `README.md`
   contient déjà l'en-tête de configuration attendu par Spaces
   (`sdk: streamlit`, `app_file: app.py`) : ne pas le retirer.
3. Le Space construit et démarre automatiquement ; l'application est
   publiée sous `https://huggingface.co/spaces/<utilisateur>/<nom>`.

## Limites de la démonstration

- Hébergement gratuit : l'application peut se mettre en veille
  après une période d'inactivité et redémarrer à la visite suivante.
- Le registre de session est propre à chaque visiteur et disparaît
  à la fermeture de la session ; rien n'est persisté.
- Outil de démonstration : pas de comptes, pas de chaîne de
  validation par rôles (ces fonctions existent dans la version de
  bureau complète).
