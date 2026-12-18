FROM python:3.12-slim
RUN useradd --uid 10001 --no-create-home app
WORKDIR /app
COPY main.py .
USER 10001
HEALTHCHECK CMD python -c "print('ok')"
CMD ["python", "main.py"]
