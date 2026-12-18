# Local Mustang server for the invoice conformance tests and the optional post-render check.
#
# It validates a Factur-X/ZUGFeRD file: the embedded XML against the profile *and* the PDF/A-3
# container (Mustang embeds veraPDF), so one call covers both. The file is uploaded with the
# request and only exists in this container while it is checked. It is deliberately a plain
# JRE without a GUI (Adoptium publishes no "-headless" tag; the jre images are already headless)
# plus a tiny stdlib HTTP wrapper — no extra service framework.
FROM eclipse-temurin:21-jre-jammy

ARG MUSTANG_CLI_VERSION=2.26.0

# The CLI is fetched with curl rather than ADD: Maven Central's edge nodes answer 429 or 404 when they
# are busy, and ADD gives up on the first error while curl backs off and retries. The second hostname
# is the origin behind the CDN, so a temporary edge failure costs one retry round instead of the
# build. HTTPS is enforced for the request and for redirects. The jar stays owned by root and
# read-only, so the account that runs it cannot replace it.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl python3 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system mustang \
    && useradd --system --gid mustang --home-dir /opt/mustang mustang \
    && mkdir -p /opt/mustang \
    && for base in https://repo1.maven.org/maven2 https://repo.maven.apache.org/maven2; do \
        for attempt in 1 2 3; do \
            curl --fail --silent --show-error --location \
                --proto '=https' --proto-redir '=https' --tlsv1.2 \
                --connect-timeout 15 --retry 5 --retry-all-errors --retry-delay 5 \
                --output /opt/mustang/Mustang-CLI.jar \
                "${base}/org/mustangproject/Mustang-CLI/${MUSTANG_CLI_VERSION}/Mustang-CLI-${MUSTANG_CLI_VERSION}.jar" \
                && break 2 || sleep 5; \
        done; \
    done \
    && chmod 0444 /opt/mustang/Mustang-CLI.jar

COPY --chmod=0444 api_server.py /opt/mustang/api_server.py

USER mustang

ENV MUSTANG_PORT=8090

EXPOSE 8090

ENTRYPOINT ["python3", "/opt/mustang/api_server.py"]
