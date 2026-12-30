FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/app/.config/Ultralytics \
    COMPTAGE_MODEL=yolo26n.pt

WORKDIR /app

# bibliothèques système demandées par OpenCV
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# PyTorch en version processeur (beaucoup plus léger que la version GPU), puis YOLO
RUN pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
COPY requirements-image.txt .
RUN pip install -r requirements-image.txt

# le modèle est téléchargé à la construction : l'image marche ensuite sans Internet
# (la remontée de statistiques d'Ultralytics est coupée)
RUN yolo settings sync=False \
    && python -c "import os; from ultralytics import YOLO; YOLO(os.environ['COMPTAGE_MODEL'])"

# modèle fine-tuné (candidat C4) : c'est lui qui est utilisé par l'application
ENV COMPTAGE_MODEL=/app/models/comptage-yolo.pt
COPY models ./models

# lignes de comptage de chaque séquence : l'interface s'en sert pour régler les vidéos de démonstration
ENV COMPTAGE_LIGNES=/app/lignes.json
COPY lignes.json ./

COPY pyproject.toml ./
COPY comptage ./comptage
COPY ui ./ui
RUN pip install --no-deps .

RUN mkdir -p /app/data
EXPOSE 8000 8501
CMD ["python", "-m", "uvicorn", "comptage.api:app", "--host", "0.0.0.0", "--port", "8000"]
