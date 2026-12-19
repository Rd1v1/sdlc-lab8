FROM postgres:17-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325
# The entrypoint uses gosu only when started as root. This image starts as postgres.
RUN apk upgrade --no-cache && rm /usr/local/bin/gosu
USER 70:70
HEALTHCHECK --interval=4s --timeout=3s --retries=12 CMD ["pg_isready", "-h", "127.0.0.1", "-U", "postgres", "-d", "lab8"]
