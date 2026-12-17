FROM python:3.11-slim AS api
WORKDIR /app
ARG PIP_NO_INDEX=0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN --mount=type=bind,source=deployment/wheels,target=/wheels pip install --find-links=/wheels --timeout=180 --retries=1 --disable-pip-version-check -r requirements.txt && pip check && useradd --create-home --uid 10001 reviewer && mkdir data && chown reviewer data
COPY app app
USER reviewer
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]

FROM api AS dashboard
USER root
RUN --mount=type=bind,source=deployment/wheels,target=/wheels pip install --find-links=/wheels --timeout=180 --retries=1 --disable-pip-version-check streamlit==1.38.0 && pip check
COPY dashboard dashboard
COPY evaluation/__init__.py evaluation/metrics.py evaluation/
USER reviewer
EXPOSE 8501
CMD ["streamlit","run","dashboard/dashboard_app.py","--server.address=0.0.0.0","--browser.gatherUsageStats=false"]

FROM api AS runtime
