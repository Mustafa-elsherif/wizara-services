FROM python:3.13-slim
COPY pyproject.toml README.md LICENSE /src/
COPY src /src/src
# The pinned file is downloaded once, at build time, and refused unless its hash matches.
RUN pip install --no-cache-dir /src && rm -rf /src \
    && useradd --system --uid 10001 wizara && mkdir /data \
    && wizara --data /data fetch && chown -R 10001 /data
USER 10001
ENTRYPOINT ["wizara", "--data", "/data"]
CMD ["agencies"]
