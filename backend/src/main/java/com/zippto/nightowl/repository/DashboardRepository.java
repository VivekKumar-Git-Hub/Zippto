package com.zippto.nightowl.repository;

import com.zippto.nightowl.dto.DashboardFilter;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Repository
public class DashboardRepository {

    private final JdbcTemplate jdbc;

    public DashboardRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private record WhereClause(String sql, Object[] args) {}

    private WhereClause buildWhere(DashboardFilter rawFilter, String alias, boolean applySegment) {
        DashboardFilter f = rawFilter.normalized();
        String p = (alias == null || alias.isEmpty()) ? "" : alias + ".";
        List<String> clauses = new ArrayList<>();
        List<Object> args = new ArrayList<>();

        if (Boolean.TRUE.equals(f.sinceLaunch())) {
            clauses.add(p + "since_launch = 1");
        }
        if (f.city() != null) {
            clauses.add(p + "city_clean = ?");
            args.add(f.city());
        }
        if (f.hourBand() != null) {
            clauses.add(p + "hour_band = ?");
            args.add(f.hourBand());
        }
        if (f.week() != null) {
            clauses.add(p + "week_num = ?");
            args.add(f.week());
        }
        if (f.experimentGroup() != null) {
            clauses.add(p + "experiment_group = ?");
            args.add(f.experimentGroup());
        }
        if (applySegment) {
            if ("night".equals(f.segment())) {
                clauses.add(p + "is_night = 1");
            } else if ("day".equals(f.segment())) {
                clauses.add(p + "is_night = 0");
            }
        }
        String sql = clauses.isEmpty() ? "1=1" : String.join(" AND ", clauses);
        return new WhereClause(sql, args.toArray());
    }

    public Map<String, Object> getOverview(DashboardFilter f) {
        WhereClause wc = buildWhere(f, "", true);
        String kpiSql = """
            SELECT
                COUNT(*) AS total_orders,
                COALESCE(SUM(is_night), 0) AS night_orders,
                COALESCE(SUM(CASE WHEN is_night = 0 THEN 1 ELSE 0 END), 0) AS day_orders,
                ROUND(CASE WHEN COUNT(*) > 0 THEN 100.0 * SUM(is_night) / COUNT(*) ELSE 0 END, 2) AS night_share_pct,
                ROUND(COALESCE(SUM(gmv), 0), 2) AS total_gmv,
                ROUND(COALESCE(SUM(refund_amount), 0), 2) AS total_refunds,
                ROUND(COALESCE(SUM(gmv - refund_amount), 0), 2) AS net_gmv,
                ROUND(COALESCE(AVG(gmv), 0), 2) AS aov,
                ROUND(COALESCE(SUM(contribution_margin), 0), 2) AS contribution_margin_total,
                ROUND(COALESCE(AVG(contribution_margin), 0), 2) AS cm_per_order,
                ROUND(COALESCE(AVG(cm_before_store_cost), 0), 2) AS cm_before_store_per_order,
                ROUND(COALESCE(AVG(discount), 0), 2) AS avg_discount,
                ROUND(COALESCE(AVG(delivery_fee), 0), 2) AS avg_delivery_fee,
                ROUND(COALESCE(AVG(rider_cost_per_order), 0), 2) AS avg_rider_cost,
                ROUND(COALESCE(AVG(night_store_cost_alloc), 0), 2) AS avg_store_cost,
                ROUND(CASE WHEN COUNT(*) > 0 THEN 100.0 * AVG(is_on_time) ELSE 0 END, 2) AS on_time_pct,
                ROUND(CASE WHEN COUNT(*) > 0 THEN 100.0 * (1.0 - AVG(is_on_time)) ELSE 0 END, 2) AS sla_breach_pct,
                ROUND(COALESCE(AVG(delivered_minutes), 0), 2) AS avg_delivered_min,
                ROUND(COALESCE(AVG(promised_minutes), 0), 2) AS avg_promised_min,
                ROUND(CASE WHEN SUM(gmv) > 0 THEN 100.0 * SUM(refund_amount) / SUM(gmv) ELSE 0 END, 2) AS refund_rate_pct,
                ROUND(CASE WHEN COUNT(*) > 0 THEN 100.0 * AVG(is_refunded) ELSE 0 END, 2) AS refund_order_pct,
                COUNT(DISTINCT customer_id) AS unique_customers
            FROM clean_orders_delivered
            WHERE %s
            """.formatted(wc.sql());

        Map<String, Object> kpis = new LinkedHashMap<>(jdbc.queryForMap(kpiSql, wc.args()));

        // Overall repeat rate within filtered population
        String overallRepeatSql = """
            SELECT
                COUNT(*) AS buyers,
                COALESCE(SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END), 0) AS repeat_buyers,
                ROUND(CASE WHEN COUNT(*) > 0 THEN 100.0 * SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*) ELSE 0 END, 2) AS repeat_rate_pct
            FROM (
                SELECT customer_id, COUNT(*) AS cnt
                FROM clean_orders_delivered
                WHERE %s
                GROUP BY customer_id
            ) t
            """.formatted(wc.sql());
        Map<String, Object> overallRep = jdbc.queryForMap(overallRepeatSql, wc.args());
        kpis.put("overall_repeat_rate_pct", overallRep.get("repeat_rate_pct"));
        kpis.put("overall_repeat_buyers", overallRep.get("repeat_buyers"));
        kpis.put("overall_unique_buyers", overallRep.get("buyers"));
        kpis.put("repeat_rate_pct", overallRep.get("repeat_rate_pct"));
        kpis.put("repeat_buyers", overallRep.get("repeat_buyers"));
        kpis.put("unique_buyers", overallRep.get("buyers"));

        // Separate NIGHT repeat rate (Q8 definition)
        WhereClause wcNoSeg = buildWhere(f, "", false);
        String nightRepeatSql = """
            SELECT
                COUNT(*) AS night_buyers,
                COALESCE(SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END), 0) AS night_repeat_buyers,
                ROUND(CASE WHEN COUNT(*) > 0 THEN 100.0 * SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*) ELSE 0 END, 2) AS night_repeat_rate_pct
            FROM (
                SELECT customer_id, COUNT(*) AS cnt
                FROM clean_orders_delivered
                WHERE is_night = 1 AND %s
                GROUP BY customer_id
            ) t
            """.formatted(wcNoSeg.sql());
        Map<String, Object> nightRep = jdbc.queryForMap(nightRepeatSql, wcNoSeg.args());
        kpis.put("night_repeat_rate_pct", nightRep.get("night_repeat_rate_pct"));
        kpis.put("night_repeat_buyers", nightRep.get("night_repeat_buyers"));
        kpis.put("night_unique_buyers", nightRep.get("night_buyers"));

        String splitSql = """
            SELECT
                CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
                is_night,
                COUNT(*) AS orders,
                ROUND(SUM(gmv), 2) AS gmv,
                ROUND(SUM(gmv - refund_amount), 2) AS net_gmv,
                ROUND(AVG(gmv), 2) AS aov,
                ROUND(AVG(discount), 2) AS avg_discount,
                ROUND(AVG(delivery_fee), 2) AS avg_delivery_fee,
                ROUND(AVG(gross_margin_rev), 2) AS avg_gm_rev,
                ROUND(AVG(net_revenue), 2) AS avg_net_revenue,
                ROUND(AVG(rider_cost_per_order), 2) AS avg_rider_cost,
                ROUND(AVG(packaging_cost), 2) AS avg_packaging_cost,
                ROUND(AVG(night_store_cost_alloc), 2) AS avg_store_cost,
                ROUND(AVG(cm_before_store_cost), 2) AS avg_cm_before_store,
                ROUND(AVG(contribution_margin), 2) AS cm_per_order,
                ROUND(SUM(contribution_margin), 2) AS cm_total,
                ROUND(AVG(cm_refund_gm_adj), 2) AS cm_v2_per_order,
                ROUND(AVG(cm_refund_full_adj), 2) AS cm_v3_per_order,
                ROUND(100.0 * AVG(is_on_time), 2) AS on_time_pct,
                ROUND(100.0 * (1.0 - AVG(is_on_time)), 2) AS sla_breach_pct,
                ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
                ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
                ROUND(CASE WHEN SUM(gmv) > 0 THEN 100.0 * SUM(refund_amount) / SUM(gmv) ELSE 0 END, 2) AS refund_rate_pct
            FROM clean_orders_delivered
            WHERE %s
            GROUP BY is_night
            ORDER BY is_night DESC
            """.formatted(wcNoSeg.sql());
        List<Map<String, Object>> split = jdbc.queryForList(splitSql, wcNoSeg.args());

        Map<String, Object> resp = new LinkedHashMap<>();
        resp.put("filters", f.normalized());
        resp.put("kpis", kpis);
        resp.put("nightVsDay", split);
        resp.put("cfoVerdict", buildDynamicCfoVerdict());
        resp.put("availableFilters", getAvailableFilters());
        return resp;
    }

    public Map<String, Object> buildDynamicCfoVerdict() {
        Map<String, Object> nightTotals = jdbc.queryForMap("""
            SELECT
                COUNT(*) AS night_orders,
                ROUND(AVG(contribution_margin), 2) AS night_cm_per_order,
                ROUND(SUM(contribution_margin), 2) AS night_cm_total,
                ROUND(AVG(cm_before_store_cost), 2) AS night_cm_before_store,
                ROUND(AVG(gmv), 2) AS night_aov,
                ROUND(100.0 * AVG(is_on_time), 2) AS night_on_time_pct,
                ROUND(AVG(promised_minutes), 2) AS night_promised_min,
                ROUND(AVG(delivered_minutes), 2) AS night_delivered_min
            FROM clean_orders_delivered
            WHERE since_launch = 1 AND is_night = 1
        """);

        Map<String, Object> snTotals = jdbc.queryForMap("""
            SELECT COUNT(*) AS total_store_nights,
                   COALESCE(SUM(is_zero_order), 0) AS zero_order_store_nights,
                   COALESCE(SUM(CASE WHEN contribution_margin > 0 THEN 1 ELSE 0 END), 0) AS profitable_store_nights,
                   ROUND(COALESCE(SUM(fixed_store_cost), 0), 2) AS total_fixed_store_cost
            FROM clean_store_nights
        """);

        List<Map<String, Object>> cityCtrl = jdbc.queryForList("""
            SELECT city_clean AS city,
                   COUNT(*) AS orders,
                   ROUND(AVG(contribution_margin), 2) AS cm_per_order,
                   ROUND(SUM(contribution_margin), 2) AS cm_total
            FROM clean_orders_delivered
            WHERE since_launch = 1 AND is_night = 1 AND experiment_group = 'control'
            GROUP BY city_clean
            ORDER BY cm_per_order DESC
        """);

        List<Map<String, Object>> cityBlended = jdbc.queryForList("""
            SELECT city_clean AS city,
                   ROUND(AVG(contribution_margin), 2) AS cm_per_order,
                   ROUND(SUM(contribution_margin), 2) AS cm_total
            FROM clean_orders_delivered
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY city_clean
            ORDER BY cm_per_order DESC
        """);

        List<Map<String, Object>> wkExp = jdbc.queryForList("""
            WITH assigned AS (
                SELECT experiment_group, COUNT(*) AS u FROM dim_experiment_assignment GROUP BY experiment_group
            )
            SELECT o.week_num,
                   SUM(CASE WHEN o.experiment_group = 'free_delivery' THEN 1 ELSE 0 END) * 1.0 /
                       (SELECT u FROM assigned WHERE experiment_group = 'free_delivery') AS fd_rate,
                   SUM(CASE WHEN o.experiment_group = 'control' THEN 1 ELSE 0 END) * 1.0 /
                       (SELECT u FROM assigned WHERE experiment_group = 'control') AS ctrl_rate
            FROM clean_orders_delivered o
            WHERE o.since_launch = 1 AND o.is_night = 1
            GROUP BY o.week_num
            ORDER BY o.week_num
        """);

        double wFirstLift = 0.0, wLastLift = 0.0;
        int wFirst = 9, wLast = 16;
        if (!wkExp.isEmpty()) {
            Map<String, Object> fRow = wkExp.get(0);
            Map<String, Object> lRow = wkExp.get(wkExp.size() - 1);
            wFirst = ((Number) fRow.get("week_num")).intValue();
            wLast = ((Number) lRow.get("week_num")).intValue();
            double fd0 = ((Number) fRow.get("fd_rate")).doubleValue();
            double ct0 = ((Number) fRow.get("ctrl_rate")).doubleValue();
            double fd1 = ((Number) lRow.get("fd_rate")).doubleValue();
            double ct1 = ((Number) lRow.get("ctrl_rate")).doubleValue();
            wFirstLift = ct0 > 0 ? Math.round(((fd0 - ct0) / ct0) * 10000.0) / 100.0 : 0.0;
            wLastLift = ct1 > 0 ? Math.round(((fd1 - ct1) / ct1) * 10000.0) / 100.0 : 0.0;
        }

        double nightCm = ((Number) nightTotals.get("night_cm_per_order")).doubleValue();
        double nightCmTotal = ((Number) nightTotals.get("night_cm_total")).doubleValue();
        double nightVarCm = ((Number) nightTotals.get("night_cm_before_store")).doubleValue();

        List<String> keepCities = new ArrayList<>();
        List<String> pauseCities = new ArrayList<>();
        for (Map<String, Object> r : cityCtrl) {
            double cm = ((Number) r.get("cm_per_order")).doubleValue();
            String c = String.valueOf(r.get("city"));
            if (cm >= 0) keepCities.add(c); else pauseCities.add(c);
        }

        String decision = nightCm >= 0 ? "Continue & Scale" : (!keepCities.isEmpty() ? "Modify & Restrict" : "Discontinue");
        String mostProfitableCity = cityBlended.isEmpty() ? "N/A" : String.valueOf(cityBlended.get(0).get("city"));
        double mostProfitableBlendedCm = cityBlended.isEmpty() ? 0.0 : ((Number) cityBlended.get(0).get("cm_per_order")).doubleValue();
        String leastProfitableCity = cityBlended.isEmpty() ? "N/A" : String.valueOf(cityBlended.get(cityBlended.size() - 1).get("city"));
        double leastProfitableBlendedCm = cityBlended.isEmpty() ? 0.0 : ((Number) cityBlended.get(cityBlended.size() - 1).get("cm_per_order")).doubleValue();

        Map<String, Object> v = new LinkedHashMap<>();
        v.put("decision", decision);
        v.put("nightCmPerOrder", nightCm);
        v.put("nightCmTotal", nightCmTotal);
        v.put("nightCmBeforeStore", nightVarCm);
        v.put("mostProfitableCity", mostProfitableCity);
        v.put("mostProfitableCityBlendedCm", mostProfitableBlendedCm);
        v.put("leastProfitableCity", leastProfitableCity);
        v.put("leastProfitableCityBlendedCm", leastProfitableBlendedCm);
        v.put("keepCitiesAtFullFee", keepCities);
        v.put("pauseOrConsolidateCities", pauseCities);
        v.put("cityControlEconomics", cityCtrl);
        v.put("experimentFirstWeek", wFirst);
        v.put("experimentFirstWeekLiftPct", wFirstLift);
        v.put("experimentLastWeek", wLast);
        v.put("experimentLastWeekLiftPct", wLastLift);
        v.put("storeNightsSummary", snTotals);
        v.put("headline", String.format(
                "Night orders average ₹%.2f/order (₹%,.0f total); free-delivery lift moved from %+.1f%% (W%d) to %+.2f%% (W%d).",
                nightCm, nightCmTotal, wFirstLift, wFirst, wLastLift, wLast));
        v.put("recommendedAction", String.format(
                "End the ₹25 free-delivery waiver; keep night operations in %s (profitable at full ₹25 fee); pause or consolidate (4→2 stores) in %s.",
                String.join(" & ", keepCities), String.join(" & ", pauseCities)));
        return v;
    }

    public Map<String, Object> getAvailableFilters() {
        return Map.of(
                "cities", List.of("Bengaluru", "Mumbai", "Gurugram", "Hyderabad"),
                "hourBands", List.of("00-04 Night", "06-12 Morning", "12-18 Afternoon", "18-22 Evening", "22-24 Late Evening"),
                "weeks", jdbc.queryForList("SELECT DISTINCT week_num FROM clean_orders_delivered ORDER BY week_num", Integer.class),
                "experimentGroups", List.of("free_delivery", "control")
        );
    }

    public List<Map<String, Object>> getWeeklyOrdersAndGmv(DashboardFilter f) {
        WhereClause wc = buildWhere(f, "", false);
        String sql = """
            SELECT
                week_num,
                MIN(order_date_ist) AS week_start,
                SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS night_orders,
                SUM(CASE WHEN is_night = 0 THEN 1 ELSE 0 END) AS day_orders,
                COUNT(*) AS total_orders,
                ROUND(SUM(gmv), 2) AS total_gmv,
                ROUND(SUM(gmv - refund_amount), 2) AS net_gmv,
                ROUND(SUM(refund_amount), 2) AS refunds,
                ROUND(CASE WHEN SUM(gmv) > 0 THEN 100.0 * SUM(refund_amount) / SUM(gmv) ELSE 0 END, 2) AS refund_rate_pct,
                ROUND(AVG(gmv), 2) AS aov,
                ROUND(AVG(CASE WHEN is_night = 1 THEN gmv END), 2) AS night_aov,
                ROUND(AVG(CASE WHEN is_night = 0 THEN gmv END), 2) AS day_aov,
                ROUND(SUM(CASE WHEN is_night = 1 THEN gmv ELSE 0 END), 2) AS night_gmv,
                ROUND(SUM(CASE WHEN is_night = 0 THEN gmv ELSE 0 END), 2) AS day_gmv,
                ROUND(SUM(contribution_margin), 2) AS total_cm,
                ROUND(SUM(CASE WHEN is_night = 1 THEN contribution_margin ELSE 0 END), 2) AS night_cm,
                ROUND(SUM(CASE WHEN is_night = 0 THEN contribution_margin ELSE 0 END), 2) AS day_cm,
                ROUND(CASE WHEN SUM(is_night) > 0 THEN 100.0 * SUM(is_night) / COUNT(*) ELSE 0 END, 2) AS night_share_pct
            FROM clean_orders_delivered
            WHERE %s
            GROUP BY week_num
            ORDER BY week_num
            """.formatted(wc.sql());
        return jdbc.queryForList(sql, wc.args());
    }

    public List<Map<String, Object>> getCityPerformance(DashboardFilter f) {
        WhereClause wc = buildWhere(f, "", false);
        String sql = """
            WITH base AS (
                SELECT * FROM clean_orders_delivered WHERE %s
            ),
            city_agg AS (
                SELECT
                    city_clean AS city,
                    COUNT(*) AS total_orders,
                    SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS night_orders,
                    SUM(CASE WHEN is_night = 0 THEN 1 ELSE 0 END) AS day_orders,
                    ROUND(CASE WHEN COUNT(*) > 0 THEN 100.0 * SUM(is_night) / COUNT(*) ELSE 0 END, 2) AS night_share_pct,
                    ROUND(SUM(gmv), 2) AS gross_gmv,
                    ROUND(SUM(refund_amount), 2) AS refunds,
                    ROUND(SUM(gmv - refund_amount), 2) AS net_gmv,
                    ROUND(AVG(CASE WHEN is_night = 1 THEN gmv END), 2) AS night_aov,
                    ROUND(AVG(CASE WHEN is_night = 0 THEN gmv END), 2) AS day_aov,
                    ROUND(AVG(CASE WHEN is_night = 1 THEN contribution_margin END), 2) AS night_cm_per_order,
                    ROUND(AVG(CASE WHEN is_night = 1 AND experiment_group = 'control' THEN contribution_margin END), 2) AS night_ctrl_cm_per_order,
                    ROUND(SUM(CASE WHEN is_night = 1 THEN contribution_margin ELSE 0 END), 2) AS night_cm_total,
                    ROUND(AVG(CASE WHEN is_night = 0 THEN contribution_margin END), 2) AS day_cm_per_order,
                    ROUND(SUM(CASE WHEN is_night = 0 THEN contribution_margin ELSE 0 END), 2) AS day_cm_total,
                    ROUND(AVG(CASE WHEN is_night = 1 THEN night_store_cost_alloc END), 2) AS night_store_cost_per_order,
                    ROUND(AVG(CASE WHEN is_night = 1 THEN cm_before_store_cost END), 2) AS night_cm_before_store,
                    ROUND(100.0 * AVG(CASE WHEN is_night = 1 THEN is_on_time END), 2) AS night_on_time_pct,
                    ROUND(100.0 * AVG(CASE WHEN is_night = 0 THEN is_on_time END), 2) AS day_on_time_pct,
                    ROUND(CASE WHEN SUM(CASE WHEN is_night = 1 THEN gmv ELSE 0 END) > 0
                        THEN 100.0 * SUM(CASE WHEN is_night = 1 THEN refund_amount ELSE 0 END) / SUM(CASE WHEN is_night = 1 THEN gmv ELSE 0 END)
                        ELSE 0 END, 2) AS night_refund_rate_pct,
                    ROUND(CASE WHEN SUM(CASE WHEN is_night = 0 THEN gmv ELSE 0 END) > 0
                        THEN 100.0 * SUM(CASE WHEN is_night = 0 THEN refund_amount ELSE 0 END) / SUM(CASE WHEN is_night = 0 THEN gmv ELSE 0 END)
                        ELSE 0 END, 2) AS day_refund_rate_pct
                FROM base
                GROUP BY city_clean
            ),
            city_rep_overall AS (
                SELECT city_clean AS city,
                       ROUND(100.0 * AVG(CASE WHEN cnt >= 2 THEN 1.0 ELSE 0.0 END), 2) AS overall_repeat_rate_pct
                FROM (SELECT city_clean, customer_id, COUNT(*) AS cnt FROM base GROUP BY city_clean, customer_id) t
                GROUP BY city_clean
            ),
            city_rep_night AS (
                SELECT city_clean AS city,
                       ROUND(100.0 * AVG(CASE WHEN cnt >= 2 THEN 1.0 ELSE 0.0 END), 2) AS night_repeat_rate_pct
                FROM (SELECT city_clean, customer_id, COUNT(*) AS cnt FROM base WHERE is_night = 1 GROUP BY city_clean, customer_id) t
                GROUP BY city_clean
            )
            SELECT a.*,
                   COALESCE(ro.overall_repeat_rate_pct, 0) AS overall_repeat_rate_pct,
                   COALESCE(rn.night_repeat_rate_pct, 0) AS night_repeat_rate_pct,
                   CASE
                       WHEN COALESCE(a.night_ctrl_cm_per_order, a.night_cm_per_order, -1) >= 0 THEN 'Keep (End Free Del)'
                       ELSE 'Pause / Consolidate'
                   END AS recommended_action
            FROM city_agg a
            LEFT JOIN city_rep_overall ro ON a.city = ro.city
            LEFT JOIN city_rep_night rn ON a.city = rn.city
            ORDER BY a.net_gmv DESC
            """.formatted(wc.sql());
        return jdbc.queryForList(sql, wc.args());
    }

    public List<Map<String, Object>> getStorePerformance(DashboardFilter f) {
        DashboardFilter norm = f.normalized();
        List<String> clauses = new ArrayList<>();
        List<Object> args = new ArrayList<>();
        if (norm.city() != null) {
            clauses.add("city = ?");
            args.add(norm.city());
        }
        if (norm.week() != null) {
            clauses.add("week_num = ?");
            args.add(norm.week());
        }
        String where = clauses.isEmpty() ? "1=1" : String.join(" AND ", clauses);
        String sql = """
            SELECT
                store_id,
                city,
                COUNT(*) AS store_nights,
                SUM(is_zero_order) AS zero_order_nights,
                SUM(night_orders) AS total_night_orders,
                ROUND(AVG(night_orders), 2) AS avg_orders_per_night,
                ROUND(SUM(fixed_store_cost), 2) AS total_store_cost,
                ROUND(SUM(contribution_margin), 2) AS total_cm,
                ROUND(CASE WHEN SUM(night_orders) > 0 THEN SUM(contribution_margin) / SUM(night_orders) ELSE 0 END, 2) AS cm_per_order,
                SUM(CASE WHEN contribution_margin > 0 THEN 1 ELSE 0 END) AS profitable_nights
            FROM clean_store_nights
            WHERE %s
            GROUP BY store_id, city
            ORDER BY cm_per_order ASC
            """.formatted(where);
        return jdbc.queryForList(sql, args.toArray());
    }

    public List<Map<String, Object>> getHourlyPerformance(DashboardFilter f) {
        WhereClause wc = buildWhere(f, "", false);
        String sql = """
            SELECT
                hour_ist AS hour,
                hour_band,
                is_night,
                COUNT(*) AS orders,
                ROUND(SUM(gmv), 2) AS gmv,
                ROUND(AVG(gmv), 2) AS aov,
                ROUND(AVG(rider_cost_per_order), 2) AS rider_cost_per_order,
                ROUND(AVG(night_store_cost_alloc), 2) AS store_cost_per_order,
                ROUND(AVG(packaging_cost), 2) AS packaging_cost_per_order,
                ROUND(AVG(net_revenue), 2) AS net_revenue_per_order,
                ROUND(AVG(cm_before_store_cost), 2) AS cm_before_store_per_order,
                ROUND(AVG(contribution_margin), 2) AS cm_per_order,
                ROUND(SUM(contribution_margin), 2) AS cm_total,
                ROUND(100.0 * AVG(is_on_time), 2) AS on_time_pct,
                ROUND(100.0 * (1.0 - AVG(is_on_time)), 2) AS sla_breach_pct,
                ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
                ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
                ROUND(CASE WHEN SUM(gmv) > 0 THEN 100.0 * SUM(refund_amount) / SUM(gmv) ELSE 0 END, 2) AS refund_rate_pct
            FROM clean_orders_delivered
            WHERE %s
            GROUP BY hour_ist, hour_band, is_night
            ORDER BY hour_ist
            """.formatted(wc.sql());
        return jdbc.queryForList(sql, wc.args());
    }

    public Map<String, Object> getCustomerRetention(DashboardFilter f) {
        WhereClause wcNight = buildWhere(f, "", false);
        String nightSql = """
            SELECT
                CASE
                    WHEN cnt = 1 THEN '1 order'
                    WHEN cnt = 2 THEN '2 orders'
                    WHEN cnt = 3 THEN '3 orders'
                    WHEN cnt BETWEEN 4 AND 5 THEN '4-5 orders'
                    ELSE '6+ orders'
                END AS bucket,
                COUNT(*) AS customers,
                SUM(cnt) AS total_orders
            FROM (
                SELECT customer_id, COUNT(*) AS cnt
                FROM clean_orders_delivered
                WHERE is_night = 1 AND %s
                GROUP BY customer_id
            ) t
            GROUP BY bucket
            """.formatted(wcNight.sql());

        String repeatSummarySql = """
            SELECT
                COUNT(*) AS unique_night_buyers,
                COALESCE(SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END), 0) AS repeat_night_buyers,
                ROUND(CASE WHEN COUNT(*) > 0 THEN 100.0 * SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*) ELSE 0 END, 2) AS night_repeat_rate_pct,
                ROUND(COALESCE(AVG(cnt), 0), 2) AS avg_night_orders_per_buyer
            FROM (
                SELECT customer_id, COUNT(*) AS cnt
                FROM clean_orders_delivered
                WHERE is_night = 1 AND %s
                GROUP BY customer_id
            ) t
            """.formatted(wcNight.sql());

        String dayRepeatSql = """
            SELECT
                COUNT(*) AS unique_day_buyers,
                COALESCE(SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END), 0) AS repeat_day_buyers,
                ROUND(CASE WHEN COUNT(*) > 0 THEN 100.0 * SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*) ELSE 0 END, 2) AS day_repeat_rate_pct,
                ROUND(COALESCE(AVG(cnt), 0), 2) AS avg_day_orders_per_buyer
            FROM (
                SELECT customer_id, COUNT(*) AS cnt
                FROM clean_orders_delivered
                WHERE is_night = 0 AND %s
                GROUP BY customer_id
            ) t
            """.formatted(wcNight.sql());

        String overallRepeatSql = """
            SELECT
                COUNT(*) AS unique_buyers,
                COALESCE(SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END), 0) AS repeat_buyers,
                ROUND(CASE WHEN COUNT(*) > 0 THEN 100.0 * SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*) ELSE 0 END, 2) AS overall_repeat_rate_pct,
                ROUND(COALESCE(AVG(cnt), 0), 2) AS avg_orders_per_buyer
            FROM (
                SELECT customer_id, COUNT(*) AS cnt
                FROM clean_orders_delivered
                WHERE %s
                GROUP BY customer_id
            ) t
            """.formatted(wcNight.sql());

        Map<String, Object> out = new LinkedHashMap<>();
        out.put("nightRepeatSummary", jdbc.queryForMap(repeatSummarySql, wcNight.args()));
        out.put("dayRepeatSummary", jdbc.queryForMap(dayRepeatSql, wcNight.args()));
        out.put("overallRepeatSummary", jdbc.queryForMap(overallRepeatSql, wcNight.args()));
        out.put("nightOrderFrequencyBuckets", jdbc.queryForList(nightSql, wcNight.args()));
        return out;
    }

    public List<Map<String, Object>> queryReadOnly(String sql, Object... args) {
        return jdbc.queryForList(sql, args);
    }

    public Map<String, Object> querySingleReadOnly(String sql, Object... args) {
        return jdbc.queryForMap(sql, args);
    }
}
