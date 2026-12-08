# Assistant Mawqif : service Python (FastAPI + LangGraph ; Ollama local ou Claude), port 8090.
FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY mawqif_assistant ./mawqif_assistant
COPY knowledge ./knowledge
COPY prompts ./prompts
# Utilisateur sans privilèges
RUN useradd --create-home assistant
USER assistant
EXPOSE 8090
CMD ["uvicorn", "mawqif_assistant.app:app", "--host", "0.0.0.0", "--port", "8090"]
