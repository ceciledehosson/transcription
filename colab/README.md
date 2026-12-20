# Transcription audio avec Google Colab

## Quelle version ?

- [Transcription simple](https://colab.research.google.com/github/ceciledehosson/transcription/blob/main/colab/transcription_simple.ipynb)
  (Faster-Whisper, sans compte Hugging Face ni diarisation).
- [Transcription avancée par lots](https://colab.research.google.com/github/ceciledehosson/transcription/blob/main/colab/transcription_lots.ipynb)
  (corpus, modèle au choix, reprise et exports ; diarisation expérimentale).
- [Ancienne version AutoTranscript](https://colab.research.google.com/github/ceciledehosson/transcription/blob/main/colab/autotranscript_colab.ipynb)
  : toujours disponible, avec son [mode d'emploi historique](README_ancienne_version.md).

La transcription par lots sans diarisation a été testée sur GPU Colab. Les
exports, la reprise et la syntaxe des deux notebooks ont été testés hors ligne.
Le notebook simple reste à tester de bout en bout. Le VAD est activé par défaut.
Aucun compte Hugging Face n'est nécessaire tant que la diarisation est désactivée.

## Avant de commencer

Utiliser des données de démonstration ou dont le traitement sur les serveurs de
Google est explicitement autorisé. Le stockage temporaire dans Colab est
également un traitement distant. Pour les données confidentielles qui doivent
rester locales, choisir la procédure [locale](../local/README.md) ou une
infrastructure institutionnelle autorisée. Ne pas mettre de données ou de
jetons dans GitHub.

1. Ouvrir le notebook retenu puis **Exécution → Modifier le type d'exécution**.
2. Choisir un GPU.
3. Choisir le modèle et les paramètres ; `small` pour commencer en mode
   simple, `large-v3` pour tester la qualité sur un corpus. Ces modèles n'ont
   pas été évalués sur le corpus cible.
4. Exécuter les cellules dans l'ordre et suivre les indications de dépôt,
   de transcription et d'export ZIP.

## Pour les gros corpus

Déposer les fichiers dans le répertoire d'entrée de la VM, ou dans un Drive
uniquement si le stockage est autorisé. Traiter les fichiers par lots,
idéalement après un test sur un ou deux enregistrements.
Télécharger les résultats de chaque lot. Un GPU gratuit n'est pas garanti
et la session peut être interrompue ; le fichier en cours sera à recommencer.

Le ZIP de sortie ne contient pas les audios. Il contient les résultats et
les dossiers de traçabilité. Pour un nouvel enregistrement, choisir un nom
stable (classe, séance, binôme, par exemple), sans nom de participant.
Pour relancer un lot commencé, réutiliser les mêmes chemins relatifs,
paramètres et versions, et remettre le ZIP antérieur dans le dossier des
sorties si l'environnement a été réinitialisé.

## Diarisation (option expérimentale)

Cette option n'a pas encore été validée sur GPU Colab dans cette version.
Dans le notebook avancé, laisser DIARISATION décochée pour une transcription seule.
Le modèle pyannote community-1 nécessite un compte Hugging Face, un accord
aux conditions d'accès du modèle et un token de lecture enregistré dans
les Secrets Colab sous `HF_TOKEN`. Ne pas saisir le token en clair dans
le notebook. Laisser NOMBRE_LOCUTEURS à 0 pour estimer le nombre ; le fixer à 2
uniquement si l'on souhaite réellement imposer deux locuteurs.

Ne pas publier le notebook exécuté s'il affiche les données ou des noms de
fichiers sensibles.

Pour les détails des sorties et des paramètres : [documentation du moteur par lots](../batch/README.md).
