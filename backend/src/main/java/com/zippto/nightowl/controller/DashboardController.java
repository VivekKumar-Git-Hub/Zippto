package com.zippto.nightowl.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.zippto.nightowl.dto.DashboardFilter;
import com.zippto.nightowl.repository.DashboardRepository;
import com.zippto.nightowl.service.AnalyticsArtifactService;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class DashboardController {

    private final DashboardRepository repo;
    private final AnalyticsArtifactService artifacts;
    private final Path reportsDir;

    public DashboardController(DashboardRepository repo, AnalyticsArtifactService artifacts,
                               @Value("${zippto.reports.dir:../reports}") String reportsDir) {
        this.repo = repo;
        this.artifacts = artifacts;
        this.reportsDir = Path.of(reportsDir).toAbsolutePath().normalize();
    }

    private DashboardFilter filterOf(String city, String hourBand, Integer week,
                                     String experimentGroup, String segment, Boolean sinceLaunch) {
        return new DashboardFilter(city, hourBand, week, experimentGroup, segment, sinceLaunch);
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        return Map.of("status", "UP", "service", "zippto-night-owl-backend");
    }

    @GetMapping("/dashboard/overview")
    public Map<String, Object> overview(
            @RequestParam(required = false) String city,
            @RequestParam(required = false) String hourBand,
            @RequestParam(required = false) Integer week,
            @RequestParam(required = false) String experimentGroup,
            @RequestParam(required = false, defaultValue = "all") String segment,
            @RequestParam(required = false, defaultValue = "true") Boolean sinceLaunch) {
        return repo.getOverview(filterOf(city, hourBand, week, experimentGroup, segment, sinceLaunch));
    }

    @GetMapping("/dashboard/orders")
    public Map<String, Object> orders(
            @RequestParam(required = false) String city,
            @RequestParam(required = false) String hourBand,
            @RequestParam(required = false) Integer week,
            @RequestParam(required = false) String experimentGroup,
            @RequestParam(required = false, defaultValue = "all") String segment,
            @RequestParam(required = false, defaultValue = "false") Boolean sinceLaunch) {
        List<Map<String, Object>> weekly = repo.getWeeklyOrdersAndGmv(
                filterOf(city, hourBand, week, experimentGroup, segment, sinceLaunch));
        return Map.of("weekly", weekly);
    }

    @GetMapping("/dashboard/gmv")
    public Map<String, Object> gmv(
            @RequestParam(required = false) String city,
            @RequestParam(required = false) String hourBand,
            @RequestParam(required = false) Integer week,
            @RequestParam(required = false) String experimentGroup,
            @RequestParam(required = false, defaultValue = "false") Boolean sinceLaunch) {
        return Map.of("weekly", repo.getWeeklyOrdersAndGmv(
                filterOf(city, hourBand, week, experimentGroup, "all", sinceLaunch)));
    }

    @GetMapping("/dashboard/margins")
    public Map<String, Object> margins() {
        JsonNode ue = artifacts.loadJson("unit_economics.json");
        Map<String, Object> resp = new LinkedHashMap<>();
        resp.put("unitEconomics", ue);
        resp.put("stores", repo.getStorePerformance(new DashboardFilter(null, null, null, null, "night", true)));
        return resp;
    }

    @GetMapping("/dashboard/city-performance")
    public Map<String, Object> cityPerformance(
            @RequestParam(required = false) String city,
            @RequestParam(required = false) String hourBand,
            @RequestParam(required = false) Integer week,
            @RequestParam(required = false) String experimentGroup,
            @RequestParam(required = false, defaultValue = "true") Boolean sinceLaunch) {
        DashboardFilter f = filterOf(city, hourBand, week, experimentGroup, "all", sinceLaunch);
        return Map.of(
                "cities", repo.getCityPerformance(f),
                "stores", repo.getStorePerformance(f),
                "cityExpNight", artifacts.loadJson("unit_economics.json").path("city_exp_night"),
                "byCityNightSummary", artifacts.loadJson("unit_economics.json").path("by_city_night")
        );
    }

    @GetMapping("/dashboard/hourly-performance")
    public Map<String, Object> hourlyPerformance(
            @RequestParam(required = false) String city,
            @RequestParam(required = false) String hourBand,
            @RequestParam(required = false) Integer week,
            @RequestParam(required = false) String experimentGroup,
            @RequestParam(required = false, defaultValue = "true") Boolean sinceLaunch) {
        return Map.of(
                "hourly", repo.getHourlyPerformance(filterOf(city, hourBand, week, experimentGroup, "all", sinceLaunch)),
                "hourBands", artifacts.loadJson("unit_economics.json").path("by_hour_band")
        );
    }

    @GetMapping("/dashboard/customer-retention")
    public Map<String, Object> customerRetention(
            @RequestParam(required = false) String city,
            @RequestParam(required = false) String hourBand,
            @RequestParam(required = false) Integer week,
            @RequestParam(required = false) String experimentGroup,
            @RequestParam(required = false, defaultValue = "true") Boolean sinceLaunch) {
        Map<String, Object> res = new LinkedHashMap<>(repo.getCustomerRetention(
                filterOf(city, hourBand, week, experimentGroup, "all", sinceLaunch)));
        res.put("daytimeHalo", artifacts.loadJson("bonus_daytime_behaviour.json"));
        return res;
    }

    @GetMapping("/dashboard/refunds")
    public Map<String, Object> refunds(
            @RequestParam(required = false) String city,
            @RequestParam(required = false) String hourBand,
            @RequestParam(required = false) Integer week,
            @RequestParam(required = false) String experimentGroup,
            @RequestParam(required = false, defaultValue = "true") Boolean sinceLaunch) {
        DashboardFilter f = filterOf(city, hourBand, week, experimentGroup, "all", sinceLaunch);
        return Map.of(
                "byCity", repo.getCityPerformance(f),
                "byHour", repo.getHourlyPerformance(f)
        );
    }

    @GetMapping("/dashboard/questions")
    public JsonNode questions() {
        return artifacts.loadJson("business_questions_12.json");
    }

    @GetMapping("/dashboard/data-quality")
    public JsonNode dataQuality() {
        return artifacts.loadJson("data_quality_report.json");
    }

    @GetMapping("/experiment/summary")
    public JsonNode experimentSummary() {
        return artifacts.loadJson("experiment_analysis.json");
    }

    @GetMapping("/experiment/weekly-impact")
    public JsonNode experimentWeeklyImpact() {
        return artifacts.loadJson("experiment_analysis.json").path("weekly_impact");
    }

    @GetMapping("/forecast/night-demand")
    public JsonNode nightDemandForecast() {
        return artifacts.loadJson("night_demand_forecast.json");
    }

    @GetMapping("/bonus/daytime-behaviour")
    public JsonNode daytimeBehaviour() {
        return artifacts.loadJson("bonus_daytime_behaviour.json");
    }

    @GetMapping("/reports/cfo-memo.pdf")
    public ResponseEntity<Resource> downloadCfoMemoPdf() {
        Path pdf = reportsDir.resolve("Zippto_Night_Owl_CFO_Memo.pdf").normalize();
        if (!pdf.startsWith(reportsDir) || !Files.exists(pdf)) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_PDF)
                .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"Zippto_Night_Owl_CFO_Memo.pdf\"")
                .body(new FileSystemResource(pdf));
    }
}
