FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml ./
RUN uv sync --no-dev

COPY main.py ./

ENV PORT=8080
EXPOSE 8080

CMD ["uv", "run", "--no-dev", "python", "main.py"]
