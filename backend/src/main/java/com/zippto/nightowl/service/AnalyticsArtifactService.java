package com.zippto.nightowl.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

@Service
public class AnalyticsArtifactService {

    private final Path analyticsDir;
    private final ObjectMapper mapper = new ObjectMapper();
    private final Map<String, JsonNode> cache = new ConcurrentHashMap<>();

    public AnalyticsArtifactService(@Value("${zippto.analytics.dir:../data/analytics}") String dir) {
        this.analyticsDir = Path.of(dir).toAbsolutePath().normalize();
    }

    public JsonNode loadJson(String filename) {
        return cache.computeIfAbsent(filename, fn -> {
            Path p = analyticsDir.resolve(fn).normalize();
            if (!p.startsWith(analyticsDir)) {
                throw new IllegalArgumentException("Invalid artifact path");
            }
            try {
                String raw = Files.readString(p);
                return mapper.readTree(raw);
            } catch (IOException e) {
                throw new IllegalStateException("Failed to read analytics artifact: " + fn, e);
            }
        });
    }
}
