FROM quay.io/keycloak/keycloak:26.7.5@sha256:37dbaf6f0722c9ec246335f36e1ef8b2e6cb960f7c27e0d8c615121a3d475a85 AS distribution

FROM mirror.gcr.io/library/eclipse-temurin:21-jre-alpine@sha256:51ab5e3302e7141ce665ca3ea85e8b5cd648eafbc3c0c90dd79d6537684e4555
# The dev IdP is headless. Remove optional OS tooling/font packages and patch
# the remaining packages; preserve the official Keycloak distribution intact.
RUN apk del gnupg ttf-dejavu fontconfig font-dejavu \
    && apk add --no-cache bash \
    && apk upgrade --no-cache \
    && addgroup -S -g 1000 keycloak \
    && adduser -S -D -H -u 1000 -G keycloak keycloak
COPY --from=distribution --chown=1000:1000 /opt/keycloak /opt/keycloak
# Use the current stable Microsoft driver (MIT), checksum verified. Keep the
# distribution's classpath entry name; the artifact manifest identifies 13.6.0.
# This is a dependency upgrade, not a CVE suppression or a modified JAR.
ADD --checksum=sha256:4c566e4022c4dcf1489aeb639fe49a0f6ffae3d796fdc2f56b5b8882d4c3bf5a --chown=1000:1000 https://repo.maven.apache.org/maven2/com/microsoft/sqlserver/mssql-jdbc/13.6.0.jre11/mssql-jdbc-13.6.0.jre11.jar /opt/keycloak/lib/lib/main/com.microsoft.sqlserver.mssql-jdbc-13.2.1.jre11.jar
USER 1000:1000
WORKDIR /opt/keycloak
ENV KC_HEALTH_ENABLED=true
ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
