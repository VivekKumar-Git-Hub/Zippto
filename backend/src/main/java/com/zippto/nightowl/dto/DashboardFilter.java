package com.zippto.nightowl.dto;

import java.util.Set;

public record DashboardFilter(
        String city,
        String hourBand,
        Integer week,
        String experimentGroup,
        String segment,
        Boolean sinceLaunch
) {
    private static final Set<String> VALID_CITIES = Set.of("Bengaluru", "Mumbai", "Gurugram", "Hyderabad");
    private static final Set<String> VALID_EXP = Set.of("free_delivery", "control");
    private static final Set<String> VALID_SEGMENTS = Set.of("all", "night", "day");
    private static final Set<String> VALID_BANDS = Set.of(
            "00-04 Night", "04-06 Early Morning", "06-12 Morning",
            "12-18 Afternoon", "18-22 Evening", "22-24 Late Evening"
    );

    public DashboardFilter normalized() {
        String c = (city != null && VALID_CITIES.contains(city.trim())) ? city.trim() : null;
        String hb = (hourBand != null && VALID_BANDS.contains(hourBand.trim())) ? hourBand.trim() : null;
        Integer w = (week != null && week >= 1 && week <= 16) ? week : null;
        String eg = (experimentGroup != null && VALID_EXP.contains(experimentGroup.trim())) ? experimentGroup.trim() : null;
        String seg = (segment != null && VALID_SEGMENTS.contains(segment.trim().toLowerCase()))
                ? segment.trim().toLowerCase() : "all";
        boolean sl = sinceLaunch == null || sinceLaunch;
        return new DashboardFilter(c, hb, w, eg, seg, sl);
    }
}
