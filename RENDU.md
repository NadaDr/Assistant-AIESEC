# Rendu — Assistant AIESEC : déploiement d'un LLM affiné sur AWS

**Étudiante** : Nada · **Dépôt** : `NadaDr/Assistant-AIESEC` · **Compte AWS** : `477137202620` · **Région** : `us-east-1`

Mon assistant porte sur **AIESEC** (programmes d'échange, conditions, accompagnement, AIESEC en Tunisie). Le modèle Llama 3.2 3B est affiné par LoRA dans Google Colab, servi par Ollama sur une instance EC2, déployé par un pipeline GitHub Actions depuis un registre de modèles S3, et complété par une recherche documentaire (RAG).

| Partie | État |
| --- | --- |
| Étapes 1 à 5 (labs 4 à 7) | Faites |
| Parties 1 à 9 | Faites |
| Bonus A | Non réalisé |
| Bonus B | Fait (voie A, modèle entraîné par moi) |

> Les marqueurs **📸 À insérer** indiquent l'emplacement d'une capture : dans l'éditeur GitHub, faites glisser l'image à cet endroit.

---

## Étape 1 — Repartir de zéro

Nouveau dépôt, sans aucun contenu de l'école : interface, connaissances (`app/connaissances.md`), données d'entraînement (`finetune/donnees.py`) et notebook portent sur AIESEC.

📸 À insérer : la sortie des trois commandes de vérification (numéro de compte `477137202620`, `Stack with id llm-lab does not exist`, ligne vide).

## Étape 2 — Lab 4 : la pile CloudFormation

📸 À insérer : la sortie de `describe-stacks` (lignes `InstanceId` et `Url`).

📸 À insérer : l'interface qui répond à une question.

## Étape 3 — Lab 5 : le pipeline CI/CD

L'exécuteur GitHub est installé sur l'instance (état **Idle**). Chaque `git push` sur `main` lance les tests sur une machine GitHub, puis, sur l'instance, construit l'image dans ECR, la déploie et vérifie la version en service.

La tâche 4 a montré le pipeline bloquer une erreur : avec `MAX_CARACTERES = 400000`, le test `test_message_trop_long` échoue et le job `deploy` est ignoré ; la version en service ne change pas. Remettre `4000` a rendu le pipeline vert.

📸 À insérer : l'historique de l'onglet Actions, avec l'exécution rouge de la tâche 4 et les exécutions vertes.

## Étape 4 — Lab 6 : spécialiser l'assistant

Mon modèle affiné, **`aiesec-assistant`**, a été entraîné dans Colab sur **42 faits et 5 refus** sur AIESEC (188 exemples d'entraînement, 47 questions de test jamais vues). Il est en service sous le nom `aiesec-assistant:v2`.

Mesures du notebook, sur 10 questions de test :

| | Rappel moyen | Réponses à plus de 80 % |
| --- | --- | --- |
| Llama 3.2 3B, avant l'entraînement | 37,5 % | 0/10 |
| Après l'entraînement LoRA | **81,2 %** | **7/10** |

Le modèle de base obtient déjà 37,5 % parce qu'AIESEC est une organisation connue : il en a une idée générale, mais il ignore les faits précis (dates, durées, chiffres). Le fine-tuning lui apprend ces faits.

Mesure sur l'instance (`evaluer.py`, 5 questions) :

```
✍️ À compléter : les deux lignes « rappel moyen » de
docker compose run --rm -v /opt/llm/finetune:/f -w /f app python evaluer.py llama3.2:3b aiesec-assistant:v2 --url http://ollama:11434 --n 5
```

**Limites (tâche 6).** À « Y a-t-il des opportunités en Italie ? », le modèle répond qu'il ne connaît pas la liste des opportunités ouvertes et renvoie vers aiesec.org : c'est un des refus appris, au lieu d'inventer des offres.

📸 À insérer : l'en-tête « aiesec-assistant:v2 · modèle prêt » et la réponse « AIESEC est établie en Tunisie depuis 1962. ».

📸 À insérer : la réponse de refus sur les opportunités en Italie.

## Étape 5 — Lab 7 : la recherche documentaire (RAG)

`app/connaissances.md` contient **42 passages AIESEC**, un par paragraphe. Après activation (`RAG=1`, modèle d'embedding `bge-m3`) :

```
{"ok":true,"version":"1c98461","modele":"llama3.2:3b","modele_pret":true,"rag":true,"embedding":"bge-m3","embedding_pret":true,"passages":43}
```

Ce que la recherche trouve (`/api/recherche`, seuil 0,45) :

| Question | Premier passage | Similarité |
| --- | --- | --- |
| Combien de temps dure un stage Global Teacher ? | [21] Global Teacher : « de 9 à 78 semaines » | 0,848 |
| Explique le cloud en une phrase. | aucun au-dessus du seuil (0,431 au plus) | — |
| Combien de membres compte AIESEC en Tunisie ? | [43] Implantation en Tunisie | 0,739 |

Pour le cloud, aucun passage ne dépasse 0,45 : l'application ne donne rien au modèle, qui répond avec ses connaissances générales.

**Mise à jour sans réentraînement (tâche 7).** J'ai ajouté à `app/connaissances.md` une information vérifiée (commit `1c98461`) :

> En 2019, AIESEC en Tunisie comptait 11 comités locaux et plus de 1 200 membres dans le pays.

Après le pipeline, l'application est passée de 42 à **43 passages**, et l'assistant répond à « Combien de membres compte AIESEC en Tunisie ? » avec la source [43]. Aucun modèle n'a été réentraîné.

📸 À insérer : la réponse avant l'ajout (l'assistant ne sait pas).

📸 À insérer : la réponse après l'ajout, avec sa ligne « Sources ».

Les quatre rappels (`evaluer.py --api`, 5 questions) :

| | Sans RAG | Avec RAG |
| --- | --- | --- |
| llama3.2:3b (modèle d'origine) | ✍️ % | ✍️ % |
| aiesec-assistant:v2 (modèle affiné) | ✍️ % | ✍️ % |

---

## Partie 1 — Le registre de modèles S3

```
{
    "Location": "/llm-lab-modeles-477137202620",
    "BucketArn": "arn:aws:s3:::llm-lab-modeles-477137202620"
}
{
    "Status": "Enabled"
}
```

![Parties 1 et 2 : versionnage activé et contenu du registre](rendu/captures/parties-1-2-registre.png)

Le registre est créé hors de la pile CloudFormation : il doit garder les versions des modèles même quand l'infrastructure est supprimée et reconstruite.

## Partie 2 — Publier v1

```
08cf3dd18ab37ae4392fb490059ac1f1e30cf8935749f8a8d4a341b1cbf86d36  /opt/llm/v1.gguf
upload: ./v1.gguf to s3://llm-lab-modeles-477137202620/eps-assistant/v1/model.gguf
2026-12-18 00:34:42    1.9 GiB eps-assistant/v1/model.gguf
```

## Partie 3 — Décrire le modèle dans le dépôt

`deploy/modele.env` (commit `c2c5e59`) décrit v1 : nom, version, emplacement S3, empreinte SHA-256 et prompt système. Le fichier du modèle (2 Go) n'est pas dans Git.

## Partie 4 — Le script de déploiement

`deploy/deployer_modele.sh` (commit `e7796bb`).

**Pourquoi le script ne télécharge-t-il rien quand le modèle est déjà dans Ollama ? Qu'est-ce que cela apporte pour un retour en arrière ?**
Le test `ollama list | grep "^$NOM "` saute le téléchargement si la version existe déjà sur l'instance. Un retour à une version déjà installée ne recopie pas 2 Go depuis S3 : il ne fait que basculer `.env` et redémarrer l'application, en quelques secondes.

**Que se passe-t-il si `MODEL_SHA256` ne correspond pas au fichier téléchargé ? Le `.env` est-il modifié ?**
`sha256sum -c` échoue : le script supprime le fichier, affiche « Empreinte différente » et s'arrête avec `exit 1`, avant la bascule. Le `.env` n'est pas modifié, l'application garde l'ancien modèle, et le pipeline passe au rouge.

**Le modèle est créé sous le nom `eps-assistant:v1`, et non `eps-assistant`. Pourquoi est-ce utile ?**
Chaque version a son propre nom dans Ollama : plusieurs versions coexistent sur l'instance, on bascule de l'une à l'autre sans rien recréer, et l'interface affiche exactement la version en service.

## Partie 5 — Déploiement par le pipeline

Le pipeline (commit `07374f3`) a téléchargé v1 depuis le registre, vérifié son empreinte (`/opt/llm/.modele-en-cours.gguf: OK`), créé `eps-assistant:v1` dans Ollama et basculé l'application. En-tête de l'interface : `version 07374f3 · eps-assistant:v1 · modèle prêt`.

![Partie 5 : étape « Déployer le modèle » dépliée (run #14)](rendu/captures/partie-5-deployer-modele-v1.png)

![Partie 5 : vérification, version 07374f3, modèle eps-assistant:v1 en service](rendu/captures/partie-5-verification.png)

## Partie 6 — Publier v2 (voie A : mon propre modèle)

Le modèle `aiesec-assistant` a été entraîné dans le notebook Colab (`SOURCE = "perso"`, 47 faits et refus, six époques) puis envoyé dans le registre par l'étape 10, avec une URL d'envoi générée dans CloudShell :

```
Envoi : 1.9 Go en 29 s vers s3://llm-lab-modeles-477137202620/aiesec-assistant/v2/model.gguf
MODEL_SHA256=467dcc882a87ef0b36692fe5e4feeff067ac111a99c3ec31f89a300b12d3ac09
```

![Partie 6 : le registre contient eps-assistant/v1 et aiesec-assistant/v2](rendu/captures/partie-6-registre-v1-v2.png)

Le registre contient aussi `aiesec-recherche/v1/model.gguf` : c'est le modèle de la recherche en direct, présenté à la fin de ce rendu.

## Partie 7 — Déployer v2 par un commit, puis revenir en arrière

`deploy/modele.env` décrit maintenant v2 (commit `80a4116`) :

```
MODEL_NOM=aiesec-assistant
MODEL_VERSION=v2
MODEL_S3=s3://llm-lab-modeles-477137202620/aiesec-assistant/v2/model.gguf
MODEL_SHA256=467dcc882a87ef0b36692fe5e4feeff067ac111a99c3ec31f89a300b12d3ac09
```

Le pipeline a téléchargé v2, vérifié l'empreinte (`: OK`) et basculé : l'en-tête affiche `version 80a4116 · aiesec-assistant:v2 · modèle prêt`.

![Partie 7 : premier déploiement de v2 par un commit (run #17)](rendu/captures/partie-7-deploiement-v2.png)

**Retour arrière.** *Re-run all jobs* du run #14 (tentative 2) : l'étape « Déployer le modèle » affiche `Déjà présent dans Ollama : rien à télécharger` et bascule sur `eps-assistant:v1` en **1 seconde**, sans aucun téléchargement.

![Partie 7 : retour à v1, « Déjà présent dans Ollama » (run #14, tentative 2)](rendu/captures/partie-7-retour-v1.png)

Puis *Re-run* du dernier run (#19) : l'interface affiche de nouveau `aiesec-assistant:v2 · modèle prêt`.

![Partie 7 : retour à v2, interface sur aiesec-assistant:v2](rendu/captures/partie-7-retour-v2-interface.png)

Les avertissements `The "T" variable is not set` visibles dans le journal du retour à v1 venaient d'une ligne mal formée dans le `.env` de l'instance, corrigée ensuite ; ils n'ont eu aucun effet sur le déploiement.

## Partie 8 — Personnaliser l'interface

L'interface a été refaite en tableau de bord : barre latérale bleue avec icônes (tableau de bord, assistant, opportunités, aide), cartes d'accès rapide, questions fréquentes cliquables, bulles de discussion, et statut du modèle dans l'en-tête.

Titre de l'onglet : **« Assistant de Nada · AIESEC »**. Le commit `702a90f` a fait échouer le test `test_page_accueil`, qui vérifiait « LLM Lab » : `deploy` a été ignoré. Le commit `e159950` a mis le test à jour (`"Assistant de" in r.text`) et le pipeline est repassé au vert.

📸 À insérer : l'interface avant la partie 8.

![Partie 8 : l'interface après personnalisation](rendu/captures/partie-7-retour-v2-interface.png)

📸 À insérer : le journal du test en échec (commit `702a90f`).

## Partie 9 — Questions de synthèse

**1. Pourquoi le fichier du modèle n'est-il pas dans le dépôt Git ? Qu'est-ce qui y est à la place ?**
Un modèle pèse 2 Go : Git n'est pas fait pour de gros fichiers binaires (GitHub refuse les fichiers de plus de 100 Mo), et chaque version alourdirait l'historique pour toujours. Le dépôt contient seulement sa description, `deploy/modele.env` : nom, version, emplacement dans S3, empreinte SHA-256 et prompt système. Changer de modèle revient à changer ce petit fichier.

**2. À quoi sert l'empreinte SHA-256 ? Que se passerait-il si quelqu'un remplaçait le fichier dans S3 sans changer `deploy/modele.env` ?**
Elle garantit que le fichier déployé est exactement celui qui a été décrit et validé. Si le fichier dans S3 était remplacé (corruption, erreur ou malveillance), l'empreinte calculée ne correspondrait plus : le script arrêterait le déploiement avant la bascule, et le pipeline passerait au rouge. Le service garderait l'ancien modèle.

**3. Pourquoi générer une URL d'envoi dans CloudShell plutôt que coller des identifiants AWS dans Colab ?**
Les identifiants du Learner Lab donnent accès à tout le compte. Collés dans un notebook, ils pourraient fuiter, par exemple quand le notebook est publié sur GitHub. L'URL d'envoi n'autorise qu'une action (déposer un fichier), à un seul emplacement, pendant une heure. J'en ai fait l'expérience : une URL expirée ou incomplète est simplement refusée par S3.

**4. Le chemin S3 contient déjà la version. À quoi sert alors le versionnage du bucket ?**
Il protège contre l'écrasement d'un fichier : si on renvoie un fichier sur un chemin existant, l'ancien contenu reste récupérable avec sa date. C'est aussi un historique : `list-object-versions` montre quand chaque modèle a été déposé. J'ai envoyé par erreur un mauvais fichier sur `aiesec-recherche/v1/model.gguf`, puis le bon au même chemin : les deux dépôts restent visibles, avec leur date.

**5. Pourquoi le retour à v1 a-t-il été si rapide ? Que faudrait-il prévoir pour 20 versions successives ?**
v1 était encore installée dans Ollama : le script n'a rien téléchargé, il a seulement basculé `.env` et redémarré l'application. Avec 20 versions, il faudrait 40 Go sur l'instance (disque de 30 Go) : il faudrait supprimer les vieilles versions d'Ollama (`ollama rm`) et ne garder sur l'instance que les deux ou trois dernières, et dans S3 une règle de cycle de vie qui archive ou supprime les plus anciennes.

---

## Bonus A — Bascule directe entre v1 et v2

Non réalisé.

## Bonus B — Mon fine-tuning dans Colab

Notebook exécuté : [`rendu/fine_tuning_colab_execute.ipynb`](rendu/fine_tuning_colab_execute.ipynb).

Il montre `SOURCE = "perso"` et mes faits AIESEC (`MES_FAITS`), les six époques avec une perte finale de **0,002**, le rappel avant (37,5 %) et après (81,2 %), et l'envoi de l'étape 10 vers le registre.

Mon empreinte :

```
MODEL_SHA256=467dcc882a87ef0b36692fe5e4feeff067ac111a99c3ec31f89a300b12d3ac09
```

Elle diffère de celles des modèles fournis (`08cf3dd1…` pour v1, `1c66c4ac…` pour la voie B). Elle figure dans la sortie de l'étape 10 du notebook, dans `deploy/modele.env` (commit `80a4116`) et ici, et le pipeline de la partie 7 l'a vérifiée sur le fichier du registre (`: OK`).

Le registre montre un seul dépôt de `aiesec-assistant/v2/model.gguf`, le 18/12/2026 à 12:59:03 UTC (capture de la partie 6), avant le commit de la partie 7 (`80a4116`).

📸 À insérer : la sortie de `aws s3api list-object-versions --bucket llm-lab-modeles-477137202620 --prefix aiesec-assistant/ --query "Versions[].[Key,LastModified,Size]" --output table`.

Vérification de l'empreinte par le pipeline : voir la capture du run #17 dans la partie 7 (`/opt/llm/.modele-en-cours.gguf: OK`).

📸 À insérer : l'interface qui répond à une question sur AIESEC avec `aiesec-assistant:v2` dans l'en-tête.

---

## Au-delà de l'évaluation : la recherche d'opportunités en direct

L'assistant affiné ne connaît pas les opportunités ouvertes du jour : elles changent chaque jour. J'ai donc ajouté une recherche en direct dans l'API AIESEC (GraphQL `gis-api.aiesec.org`), activée par `RECHERCHE=1` dans le `.env` de l'instance :

1. Pour une question sur des stages ou des opportunités, un second modèle affiné, `aiesec-recherche:v1` (registre : `aiesec-recherche/v1/model.gguf`, empreinte `63e3f500…`), traduit la question en critères : `SEARCH {"programme": …, "country": …, "field": …, "lang": …}`.
2. `app/aiesec_agent.py` interroge l'API et filtre les opportunités ouvertes.
3. La réponse est rédigée à partir des vraies données, avec le lien de chaque opportunité : aucun lien ne peut être inventé.
4. Les autres questions vont au modèle `aiesec-assistant:v2`, comme avant.

Mesures dans le notebook de ce modèle, sur 12 questions jamais vues : critères de recherche corrects **0/12 avant, 11/12 après** l'entraînement, aucun lien inventé.

Le jeton de l'API n'est jamais dans Git : il est seulement dans `/opt/llm/.env` sur l'instance, et le script `/opt/llm/changer_jeton.sh` le remplace quand il expire. La fonction est couverte par 6 tests (`tests/test_recherche.py`, avec un faux modèle et une fausse API).

📸 À insérer : une réponse avec des opportunités et leurs liens.
