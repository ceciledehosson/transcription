# Transcription audio avec Google Colab

## Quelle version ?

- [Transcription simple](https://colab.research.google.com/github/ceciledehosson/transcription/blob/refonte-transcription-v2/colab/transcription_simple.ipynb)
  (Faster-Whisper, sans compte Hugging Face ni diarisation).
- [Transcription avancée par lots](https://colab.research.google.com/github/ceciledehosson/transcription/blob/refonte-transcription-v2/colab/transcription_lots.ipynb)
  (corpus, modèle au choix, diarisation facultative, reprise et exports).
- [Ancienne version AutoTranscript](https://colab.research.google.com/github/ceciledehosson/transcription/blob/main/colab/autotranscript_colab.ipynb)
  : toujours disponible, avec son [mode d'emploi historique](README_ancienne_version.md).

Les nouveaux notebooks sont en **prévisualisation** : les mécanismes de sortie
et de reprise et la syntaxe des cellules ont été testés hors ligne. Le mode
avancé sans diarisation a été exécuté sur GPU Colab avec et sans VAD, après
correction de PyAV. La diarisation reste à valider sur cette version.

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

## Diarisation

Dans le notebook avancé, activer DIARISATION seulement si nécessaire.
Le modèle pyannote community-1 nécessite un compte Hugging Face, un accord
aux conditions d'accès du modèle et un token de lecture enregistré dans
les Secrets Colab sous `HF_TOKEN`. Ne pas saisir le token en clair dans
le notebook. Laisser NOMBRE_LOCUTEURS à 0 pour estimer le nombre ; le fixer à 2
uniquement si l'on souhaite réellement imposer deux locuteurs.

Ne pas publier le notebook exécuté s'il affiche les données ou des noms de
fichiers sensibles.

Pour les détails des sorties et des paramètres : [documentation du moteur par lots](../batch/README.md).

## Choisir le VAD et comparer les sorties

Le VAD reste activé par défaut avec `BATCH=4` pour obtenir une première transcription rapide. Il n'est pas toujours préférable pour les voix faibles ; le mode sans VAD n'est pas systématiquement plus fidèle non plus. Les réglages activent deux pipelines différents (batché et standard). Pour comparer l'effet du VAD seul, effectuer un petit essai avec `BATCH=1`, VAD activé puis désactivé. Les sorties ne sont pas écrasées si les réglages changent. Pour les différences textuelles, voir le [script d'audit](../batch/README.md#comparer-deux-transcriptions). Vérifier toute divergence importante à l'écoute.
