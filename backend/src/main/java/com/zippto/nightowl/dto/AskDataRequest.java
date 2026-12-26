package com.zippto.nightowl.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record AskDataRequest(
        @NotBlank(message = "Question cannot be empty")
        @Size(max = 500, message = "Question must be 500 characters or fewer")
        String question
) {}
