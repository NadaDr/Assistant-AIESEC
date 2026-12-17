# Assistant AIESEC

Un assistant de discussion sur AIESEC : ses programmes (Global Volunteer, Global Talent, Global Teacher),
la façon de partir à l'étranger, l'accompagnement et AIESEC en Tunisie.

Un LLM ouvert (Llama 3.2 3B) est servi par Ollama sur une instance EC2, derrière une API FastAPI et une
interface web. Le modèle est spécialisé par fine-tuning LoRA et complété par une recherche documentaire (RAG).
L'infrastructure est décrite par CloudFormation, et chaque `git push` passe par un pipeline GitHub Actions :
tests, image dans ECR, déploiement du modèle et de l'application, vérification.

## Contenu du dépôt

| Chemin | Rôle |
| --- | --- |
| `app/main.py` | API : `/`, `/api/health`, `/api/chat` (réponse en flux), `/api/recherche` (RAG) |
| `app/static/index.html` | Interface : tableau de bord et discussion, avec les sources des réponses |
| `app/connaissances.md` | Connaissances de l'assistant : un paragraphe par information sur AIESEC |
| `app/Dockerfile`, `docker-compose.yml` | Image de l'API, pile Ollama + API |
| `tests/` | Tests avec un faux serveur de modèle et de faux embeddings |
| `infra/stack.yaml` | CloudFormation : groupe de sécurité + instance auto-configurée |
| `pipeline/ci-cd.yml` | Pipeline : tests, image vers ECR, déploiement, vérification. À copier dans `.github/workflows/` |
| `docker-compose.local.yml`, `.env.exemple` | Travail sur son propre poste |
| `finetune/donnees.py` | Les faits AIESEC et les refus ; produit `train.jsonl` et `test.jsonl` |
| `finetune/fine_tuning_colab.ipynb` | Entraînement LoRA dans Google Colab, mesure, export GGUF, envoi vers S3 |
| `finetune/` (autres fichiers) | Entraînement, fusion et conversion en local, création du modèle Ollama, évaluation |

## Les données

Les faits viennent de pages publiques d'aiesec.org et de sites nationaux d'AIESEC, consultées en décembre 2026.
Ils sont au même endroit sous deux formes : `finetune/donnees.py` pour l'entraînement, `app/connaissances.md`
pour le RAG. Pour en ajouter un, modifiez les deux, puis lancez `python donnees.py` dans `finetune/`.

L'assistant ne connaît pas les opportunités ouvertes du jour : elles changent chaque jour et se consultent
sur [aiesec.org](https://aiesec.org/search).

## Démarrage rapide, sur son poste

```bash
cp .env.exemple .env
docker compose up -d --build
docker compose exec ollama ollama pull llama3.2:3b
```

Puis ouvrez http://localhost et saisissez le code d'accès de `.env`.

## Tests

```bash
pip install -r app/requirements.txt pytest
pytest -q
```


