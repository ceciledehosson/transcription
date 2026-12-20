# Transcription audio — outils pour l'enseignement et la recherche

Transcrire automatiquement des enregistrements oraux, du fichier isolé au corpus
de recherche, avec des modèles Whisper. Les transcriptions automatiques sont des
documents de travail : les vérifier et les corriger en réécoutant l'audio.

## Choisir une méthode

| Besoin | Solution |
|---|---|
| Transcrire un fichier rapidement, sans distinguer les locuteurs | [Colab simple](colab/transcription_simple.ipynb) |
| Transcrire un corpus, choisir le modèle et éventuellement la diarisation | [Colab par lots](colab/transcription_lots.ipynb) |
| Travailler sans transmettre les fichiers à un service distant | [Local : Windows, macOS, Linux](local/README.md) |
| Lancer le traitement sur une machine de recherche ou une station GPU | [Mode par lots et HPC](hpc/README.md) |

## 1. Google Colab

Les deux notebooks ci-dessous sont une **version de prévisualisation** sur la
branche `refonte-transcription-v2`. Le moteur de traitement et ses exports sont
testés hors ligne avec un moteur simulé. Le mode corpus sans diarisation a aussi
été exécuté avec succès sur GPU Colab, après correction de la dépendance PyAV,
avec et sans VAD. Les autres configurations, notamment la diarisation et NOVA,
restent à valider.

- [Ouvrir la transcription simple dans Colab](https://colab.research.google.com/github/ceciledehosson/transcription/blob/refonte-transcription-v2/colab/transcription_simple.ipynb)
  : Faster-Whisper, sans compte Hugging Face ni diarisation, modèle `small` initial.
- [Ouvrir la transcription par lots dans Colab](https://colab.research.google.com/github/ceciledehosson/transcription/blob/refonte-transcription-v2/colab/transcription_lots.ipynb)
  : modèle `large-v3` initial, choix du modèle, diarisation facultative,
  reprise sur résultats vérifiés et export ZIP.
- [Ancien notebook AutoTranscript](https://colab.research.google.com/github/ceciledehosson/transcription/blob/main/colab/autotranscript_colab.ipynb)
  : conservé pour maintenir la compatibilité des liens antérieurs.

[Mode d'emploi Colab](colab/README.md). Pour une comparaison reproductible des
sorties de deux traitements, utiliser le [script d'audit textuel](batch/README.md#comparer-deux-transcriptions).

## 2. Transcription locale

L'outil **Streamlit** existant est conservé. La procédure détaillée pour
les systèmes Windows, macOS et Linux est dans [local/README.md](local/README.md).

Pour un corpus volumineux, le [moteur par lots](batch/README.md) peut aussi
être exécuté sur la machine locale, avec ou sans GPU.

## 3. Serveur de calcul GPU

La même chaîne de transcription et les mêmes formats de sortie peuvent
servir sur un serveur institutionnel (exemple : NOVA, Université Paris Cité).
Voir les [instructions HPC](hpc/README.md). L'accès, les modules CUDA et les droits
de traitement doivent être confirmés avec les administrateurs.

## Données de recherche et confidentialité

**Ne jamais déposer les enregistrements, les transcriptions, les noms de
participant·es, les jetons ou les données de recherche dans GitHub.** Ce dépôt
public contient uniquement le code et la documentation.

Une voix peut rester identifiante sans nom apparent. Utiliser Colab, même en
stockage temporaire, signifie transférer et traiter l'audio sur des serveurs
Google. Le recours à Colab, à Drive ou à une autre infrastructure distante doit
être autorisé par le protocole de recherche et le cadre de traitement des
données. Le stockage sur Drive n'est pas activé par défaut dans les nouveaux
notebooks. Pour les données qui doivent rester locales, utiliser le mode local,
ou une infrastructure institutionnelle autorisée.

La diarisation indique des changements probables de locuteurs, pas des
identités fiables. Les chevauchements de parole, les voix faibles, le bruit et
le vocabulaire disciplinaire peuvent modifier la qualité des transcriptions.
Conserver le signal original, les sorties brutes et les traces des paramètres ;
ne pas confondre absence de texte reconnu et absence de parole.

## Licence et crédits

Code et documentation sous licence MIT (voir [LICENSE](LICENSE)). Les modèles,
bibliothèques et services employés gardent leurs propres licences et conditions.

Conception et adaptation pédagogique : **Cécile de Hosson**.
Aide à la structuration technique, à la rédaction des modes d'emploi et au
débogage : ChatGPT (OpenAI).
