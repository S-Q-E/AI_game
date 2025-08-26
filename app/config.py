import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./aethel.db")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000")

# AI: прямое использование OpenAI из бота/внешнего сервиса.
# Бэкенд только формирует AIRequest и принимает /api/ai_response.
N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL")  # опционально