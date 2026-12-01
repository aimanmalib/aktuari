# Aktuari web container: the static site plus the live proof endpoint (`aktuari layan`), Python standard library only.
# Built by deploy/deploy.sh from a clean `git archive` of HEAD, so untracked and ignored files never reach it.
# The base image is the same pinned digest as the offline demo (demo/demo.conf).
FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY . .

# The site built from the bundled sample model (labelled "Sample build" on every page). It is served until a real
# snapshot has been built into data/site by the daily refresh (deploy/refresh.sh).
RUN python -m aktuari semak && python -m aktuari bina --fixture --out /app/_site

# Precompile the standard library. The base image ships without its bytecode, and the container runs read-only
# with PYTHONDONTWRITEBYTECODE, so every health check would otherwise compile urllib and its imports from source.
RUN python -m compileall -q -j0 /usr/local/lib/python3.*

USER 1000:1000
EXPOSE 8080
ENTRYPOINT ["sh", "deploy/entrypoint.sh"]
