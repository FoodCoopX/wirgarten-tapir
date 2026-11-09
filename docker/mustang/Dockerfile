# Local Mustang server for the invoice conformance tests and the optional post-render check.
#
# It validates a Factur-X/ZUGFeRD file: the embedded XML against the profile *and* the PDF/A-3
# container (Mustang embeds veraPDF), so one call covers both. The file is uploaded with the
# request and only exists in this container while it is checked. It is deliberately a plain
# JRE without a GUI (Adoptium publishes no "-headless" tag; the jre images are already headless)
# plus a tiny stdlib HTTP wrapper — no extra service framework.
FROM eclipse-temurin:21-jre-jammy

ARG MUSTANG_CLI_VERSION=2.26.0

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl python3 \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /opt/mustang \
    && curl -fsSL -o /opt/mustang/Mustang-CLI.jar \
        "https://repo1.maven.org/maven2/org/mustangproject/Mustang-CLI/${MUSTANG_CLI_VERSION}/Mustang-CLI-${MUSTANG_CLI_VERSION}.jar"

COPY api_server.py /opt/mustang/api_server.py

ENV MUSTANG_PORT=8090

EXPOSE 8090

ENTRYPOINT ["python3", "/opt/mustang/api_server.py"]
