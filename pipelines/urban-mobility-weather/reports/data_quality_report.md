# Data Quality Report — urban-mobility-weather

*12/13 checks passed — 0 critical failure(s).*

| Status | Severity | Dataset | Check | Observed |
|---|---|---|---|---|
| ✅ | critical | silver_trips | `not_null(ride_id,started_at,start_station_id)` | 0 nulls |
| ✅ | critical | silver_trips | `unique(ride_id)` | 0 duplicate keys |
| ⚠️ | warn | silver_trips | `accepted_values(member_type)` | 3 rows outside ['member', 'casual'] |
| ✅ | critical | silver_trips | `row_count_between(80,100000)` | 114 rows |
| ✅ | critical | silver_trips | `no_duplicate_rows` | 0 surplus rows |
| ✅ | critical | silver_trips | `schema` | matches |
| ✅ | critical | silver_weather | `not_null(observed_at,temperature_c)` | 0 nulls |
| ✅ | critical | silver_weather | `row_count_between(60,100)` | 72 rows |
| ✅ | critical | silver_weather | `no_duplicate_rows` | 0 surplus rows |
| ✅ | critical | gold_daily | `not_null(date,trips,avg_temp_c)` | 0 nulls |
| ✅ | critical | gold_daily | `unique(date)` | 0 duplicate keys |
| ✅ | critical | gold_daily | `row_count_between(1,400)` | 3 rows |
| ✅ | critical | gold_daily | `referential_integrity(date->silver_trips.trip_date)` | 0 orphans |
