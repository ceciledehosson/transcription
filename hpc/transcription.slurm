#!/bin/bash
#SBATCH --job-name=transcription
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --output=transcription-%j.log
# Adapter au serveur : partition, compte, durée, modules et ressources.
set -euo pipefail
if [ "$#" -ne 3 ]; then
    echo "Usage : sbatch hpc/transcription.slurm DOSSIER_AUDIO DOSSIER_SORTIE VENV"
    exit 2
fi
cd "${SLURM_SUBMIT_DIR:?Soumettre le job depuis la racine du dépôt}"
source "$3/bin/activate"
nvidia-smi
python -u batch/transcribe_batch.py "$1" --output-dir "$2" \
    --model large-v3 --device cuda --batch-size 4 --cpu-threads 8
