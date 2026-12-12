# syntax=docker/dockerfile:1
# HueTweaker (Discord). Token/konfiguracja bazy (assets/token.yml), logi i dane analityki
# są montowane z hosta - patrz compose.yaml. Submoduł core musi być pobrany przed buildem.
FROM python:3.13-slim-trixie

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_ROOT_USER_ACTION=ignore \
    HOME=/tmp

WORKDIR /app

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

COPY . .
RUN test -f core/bot.py || (echo "Brak submodułu core - uruchom: git submodule update --init" >&2; exit 1)

CMD ["python", "-m", "core.bot"]
