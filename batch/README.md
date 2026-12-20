# Transcription d'un corpus entier

Le script `transcribe_batch.py` est indépendant de Colab et peut fonctionner
sur un ordinateur local ou un serveur. Il recharge le modèle au début d'un
lancement, puis le réutilise pour les fichiers du lot.

## Installer (Python 3.12 conseillé)

Dans un environnement virtuel dédié :

```bash
python -m pip install -r batch/requirements-fast.txt
```

Pour la diarisation par WhisperX, utiliser à la place un environnement
séparé et les dépendances de `colab/requirements-colab.txt`.
La version de PyAV est fixée dans les deux fichiers de dépendances pour éviter
une incompatibilité connue entre Faster-Whisper 1.2.1 et PyAV 19.
Le GPU nécessite des bibliothèques NVIDIA compatibles avec CTranslate2
(CUDA 12 et cuDNN 9) ; vérifier les prérequis selon la machine.
Pour WhisperX, FFmpeg est requis. Voir aussi la [documentation Faster-Whisper](https://github.com/SYSTRAN/faster-whisper)
et [WhisperX](https://github.com/m-bain/whisperX).

## Commandes

Depuis la racine du dépôt, sur un lot stocké dans un dossier audio :

```bash
# Inventaire : aucune transcription, aucun modèle chargé
python batch/transcribe_batch.py /chemin/audio --dry-run

# GPU : transcription seule
python batch/transcribe_batch.py /chemin/audio --output-dir /chemin/outputs --model large-v3 --batch-size 4

# CPU, exemple pour ordinateur sans GPU
python batch/transcribe_batch.py /chemin/audio --output-dir /chemin/outputs --device cpu --model small

# Variante sans préfiltrage de parole (pas de parallélisation des segments)
python batch/transcribe_batch.py /chemin/audio --output-dir /chemin/outputs --model large-v3 --no-vad
```

Avec diarisation, il faut accepter les conditions d'accès du modèle
[pyannote community-1](https://huggingface.co/pyannote/speaker-diarization-community-1)
et disposer d'un jeton Hugging Face de lecture dans la variable d'environnement
`HF_TOKEN`. Ne pas placer le jeton dans le code ou les commandes conservées
dans l'historique.

```bash
# Dans un environnement WhisperX, après configuration sécurisée du jeton
python batch/transcribe_batch.py /chemin/audio --output-dir /chemin/outputs --model large-v3 --diarize
```

Par défaut, le moteur estime le nombre de locuteurs. Ajouter
`--num-speakers 2` seulement si deux voix distinctes sont effectivement attendues
dans tout le fichier (pas d'enseignant ou de groupe voisin).
WhisperX utilise sa propre détection de parole.

## Sorties et traçabilité

Exemple de sortie :

```text
outputs/
  run_<empreinte_configuration>/
    configuration.json
    bilan_dernier_lancement.json
    C1/
      S1/
        B01.wav/
          segments.json
          segments.csv
          transcription.txt
          sous_titres.srt
          termine.json
```

- **segments.json** : résultat brut du moteur, horodatage, mapping des locuteurs
  s'il y a diarisation ; les valeurs numériques non finies sont représentées par
  null.
- **segments.csv** : fichier, segment, début et fin en secondes, locuteur, texte.
- **transcription.txt** et **sous_titres.srt** : lecture humaine avec temps.
- **configuration.json** : modèle, moteur, réglages, empreinte du script, versions.
- **termine.json** : empreinte de l'audio, empreintes des sorties, durée et
  date de traitement ; écrit seulement à la fin.
- **erreur.json** (si échec) : diagnostic pour le fichier, sans validation de la
  transcription. Le traitement continue avec les autres fichiers.

**Reprise :** relancer la même commande sur les mêmes fichiers et le même
dossier de résultats. Seuls les résultats terminés dont les empreintes
correspondent seront sautés. Toute modification d'une configuration ou du
moteur produit un nouveau dossier `run_...`. Cette séparation évite de
mélanger des versions de transcription. Si le fichier est modifié mais conserve
son nom, son résultat dans le run correspondant est recalculé : garder les
originaux immuables. Une interruption pendant un fichier oblige à reprendre
ce fichier depuis le début.

Sur GPU, diminuer la taille des batches si nécessaire. Commencer par un
échantillon représentatif pour estimer le temps et la qualité. Le VAD
peut omettre des paroles faibles ; le mode sans VAD peut aussi produire des
omissions, répétitions ou substitutions. Le pipeline par segments batchés
(VAD actif + batch > 1) diffère du pipeline standard, utilisé sans VAD ou
avec batch = 1. Pour isoler l'effet du VAD, comparer les deux réglages
avec `--batch-size 1` et un même modèle.
 La qualité de reconnaissance des termes scientifiques, des nombres et
des voix doit être contrôlée à l'écoute. Les scores éventuels du moteur ne
sont pas des estimations validées du taux d'erreur.

Les tests hors ligne sont reproductibles sans modèle ni GPU :

```bash
python -m unittest discover -s tests -v
```

Ils contrôlent les exports et la reprise, pas l'exactitude de la
reconnaissance vocale ou la compatibilité de l'environnement GPU.

## Comparer deux transcriptions

Le script `compare_runs.py` produit un rapport textuel privé des différences
entre deux sorties du même fichier audio, sans données d'entraînement ni
service distant. Il vérifie que les empreintes des fichiers source sont
identiques, aligne les tokens normalisés et indique les intervalles non
couverts par les segments. L'alignement n'établit pas quelle version est vraie.

```bash
python batch/compare_runs.py /chemin/run_A/fichier.wav/segments.json /chemin/run_B/fichier.wav/segments.json --output /chemin/prive/comparaison.txt
```

Ne jamais déposer ce rapport, les transcriptions ni les enregistrements dans
GitHub. Les différences doivent être vérifiées à l'écoute. La similarité
textuelle n'est pas un taux d'erreur ni une mesure de la fidélité acoustique.
