# Multi-stage Dockerfile for Zippto Night Owl Analytics Backend (Java 21 / Spring Boot 3.4)
# Build context MUST be the repository root (so data/analytics and reports PDF are included).

FROM maven:3.9.9-eclipse-temurin-21 AS builder
WORKDIR /build
COPY backend/pom.xml backend/pom.xml
RUN mvn -f backend/pom.xml dependency:go-offline -B
COPY backend/src backend/src
RUN mvn -f backend/pom.xml package -DskipTests -B

FROM eclipse-temurin:21-jre-alpine
WORKDIR /app

COPY --from=builder /build/backend/target/zippto-night-owl-backend-1.0.0.jar /app/app.jar
COPY data/analytics /app/data/analytics
COPY reports/Zippto_Night_Owl_CFO_Memo.pdf /app/reports/Zippto_Night_Owl_CFO_Memo.pdf

ENV PORT=8080 \
    ZIPPTO_ANALYTICS_DIR=/app/data/analytics \
    ZIPPTO_REPORTS_DIR=/app/reports \
    SPRING_PROFILES_ACTIVE=postgres

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD wget -qO- http://127.0.0.1:${PORT}/api/health || exit 1

ENTRYPOINT ["java", "-XX:+UseContainerSupport", "-XX:MaxRAMPercentage=75.0", "-jar", "/app/app.jar"]
