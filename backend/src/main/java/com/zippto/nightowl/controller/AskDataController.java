package com.zippto.nightowl.controller;

import com.zippto.nightowl.dto.AskDataRequest;
import com.zippto.nightowl.dto.AskDataResponse;
import com.zippto.nightowl.service.AskDataService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
public class AskDataController {

    private final AskDataService askDataService;

    public AskDataController(AskDataService askDataService) {
        this.askDataService = askDataService;
    }

    @PostMapping("/ask-data")
    public AskDataResponse askData(@Valid @RequestBody AskDataRequest request) {
        return askDataService.ask(request.question());
    }
}
