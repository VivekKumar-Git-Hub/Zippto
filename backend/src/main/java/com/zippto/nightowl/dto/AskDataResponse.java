package com.zippto.nightowl.dto;

import java.util.List;
import java.util.Map;

public record AskDataResponse(
        String question,
        String intent,
        String answer,
        String mode,
        String sqlUsed,
        List<Map<String, Object>> supportingMetrics,
        List<Map<String, Object>> supportingData,
        List<String> caveats
) {}

