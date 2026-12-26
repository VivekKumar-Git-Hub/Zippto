package com.zippto.nightowl;

import com.zippto.nightowl.dto.AskDataResponse;
import com.zippto.nightowl.dto.DashboardFilter;
import com.zippto.nightowl.repository.DashboardRepository;
import com.zippto.nightowl.service.AskDataService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class DashboardVerificationTest {

    @Autowired
    private DashboardRepository repo;

    @Autowired
    private AskDataService askDataService;

    @Test
    void verifiesAll16WeeksDeliveredCount() {
        Map<String, Object> ov = repo.getOverview(new DashboardFilter(null, null, null, null, "all", false));
        @SuppressWarnings("unchecked")
        Map<String, Object> kpis = (Map<String, Object>) ov.get("kpis");
        assertEquals(316981, ((Number) kpis.get("total_orders")).intValue());
    }

    @Test
    void verifiesDistinctNightVsOverallRepeatRateAndSlaBreach() {
        Map<String, Object> ov = repo.getOverview(new DashboardFilter(null, null, null, null, "all", true));
        @SuppressWarnings("unchecked")
        Map<String, Object> kpis = (Map<String, Object>) ov.get("kpis");
        assertEquals(173726, ((Number) kpis.get("total_orders")).intValue());
        assertEquals(84.40, ((Number) kpis.get("overall_repeat_rate_pct")).doubleValue(), 0.05);
        assertEquals(85.72, ((Number) kpis.get("night_repeat_rate_pct")).doubleValue(), 0.05);
        assertEquals(100.0, ((Number) kpis.get("on_time_pct")).doubleValue() + ((Number) kpis.get("sla_breach_pct")).doubleValue(), 0.05);
    }

    @Test
    void verifiesDynamicCfoVerdictComputedFromDatabase() {
        Map<String, Object> v = repo.buildDynamicCfoVerdict();
        assertEquals("Modify & Restrict", v.get("decision"));
        assertEquals(-21.52, ((Number) v.get("nightCmPerOrder")).doubleValue(), 0.05);
        assertEquals("Bengaluru", v.get("mostProfitableCity"));
        assertEquals("Hyderabad", v.get("leastProfitableCity"));
        @SuppressWarnings("unchecked")
        List<String> keep = (List<String>) v.get("keepCitiesAtFullFee");
        assertTrue(keep.contains("Bengaluru"));
        assertTrue(keep.contains("Mumbai"));
    }

    @Test
    void verifiesPostLaunchNightUnitEconomicsAndCityActions() {
        Map<String, Object> ov = repo.getOverview(new DashboardFilter(null, null, null, null, "night", true));
        @SuppressWarnings("unchecked")
        Map<String, Object> kpis = (Map<String, Object>) ov.get("kpis");
        assertEquals(29343, ((Number) kpis.get("total_orders")).intValue());
        assertEquals(-21.52, ((Number) kpis.get("cm_per_order")).doubleValue(), 0.05);
        assertEquals(475.08, ((Number) kpis.get("aov")).doubleValue(), 0.05);
        assertEquals(80.31, ((Number) kpis.get("on_time_pct")).doubleValue(), 0.05);

        List<Map<String, Object>> cities = repo.getCityPerformance(new DashboardFilter(null, null, null, null, "all", true));
        assertEquals(4, cities.size());
        assertEquals("Keep (End Free Del)", cities.get(0).get("recommended_action")); // Bengaluru
        assertEquals("Pause / Consolidate", cities.get(3).get("recommended_action")); // Hyderabad
        assertTrue(((Number) cities.get(0).get("night_repeat_rate_pct")).doubleValue() > 0);
        assertTrue(((Number) cities.get(0).get("night_share_pct")).doubleValue() > 0);
    }

    @Test
    void verifiesAskDataDynamicResponsesAndGuardrails() {
        AskDataResponse blocked = askDataService.ask("DROP TABLE clean_orders_delivered;");
        assertEquals("blocked_unsafe", blocked.intent());

        AskDataResponse hyd = askDataService.ask("Why is Hyderabad losing money?");
        assertEquals("hyderabad_deep_dive", hyd.intent());
        assertFalse(hyd.supportingMetrics().isEmpty());
        assertTrue(hyd.answer().contains("Hyderabad"));

        AskDataResponse exp = askDataService.ask("Has the experiment effect declined?");
        assertEquals("experiment_weekly_impact", exp.intent());
        assertFalse(exp.supportingMetrics().isEmpty());

        AskDataResponse unsupported = askDataService.ask("What is Zippto's stock price next quarter?");
        assertEquals("unsupported", unsupported.intent());
    }
}
