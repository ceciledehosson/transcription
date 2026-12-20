# Serveur de calcul et station GPU

La transcription par lots utilise le même [script](../batch/transcribe_batch.py)
que les notebooks. La procédure n'est pas propre à NOVA et demande confirmation
des modalités du serveur.

## Pour NOVA (Université Paris Cité)

1. Obtenir un compte, une allocation GPU et une autorisation de traiter les
   données concernées. Voir le [site NOVA](https://nova.mi.parisdescartes.fr/).
2. Se connecter selon les consignes du service (réseau universitaire ou VPN,
   puis SSH). Vérifier les espaces de stockage et les règles de conservation.
3. Vérifier avec l'équipe HPC la version de Python et les modules CUDA/cuDNN.
   Installer les dépendances dans un environnement privé (voir
   [batch/README.md](../batch/README.md)).
4. Transférer les fichiers audio autorisés vers un espace institutionnel prévu
   pour ces données, distinct du dépôt GitHub.
5. Pour une machine virtuelle GPU, lancer directement la commande de
   transcription par lots. Pour un cluster Slurm, adapter le modèle de job
   ci-dessous aux contraintes de NOVA, notamment partition, compte, ressources
   et durée autorisée.

Ne pas exécuter de calcul lourd sur un nœud de connexion, ni conserver un jeton
dans un job partagé. Les espaces scratch peuvent être temporaires : exporter et
sauvegarder les résultats conformément aux règles institutionnelles.

## Exemple Slurm (à adapter, non testé sur NOVA)

Depuis la racine du dépôt, dans un environnement validé par le service :

```bash
sbatch hpc/transcription.slurm /chemin/audio /chemin/outputs /chemin/venv
```

Le script par défaut ne demande pas de diarisation. Si elle est autorisée,
configurer WhisperX et `HF_TOKEN` de manière compatible avec la politique de
gestion des secrets de l'infrastructure ; adapter la commande du job.

Une allocation typique pour un premier essai serait un GPU, quatre à huit
cœurs CPU, 32 Go de RAM et une durée à ajuster après chronométrage sur un
fichier représentatif. Ce n'est pas une garantie de performance.
