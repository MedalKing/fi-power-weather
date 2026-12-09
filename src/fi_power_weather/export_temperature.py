"""Export hourly Finnish temperatures from the FMI weather lakehouse.

Reads the silver table of github.com/MedalKing/fmi-weather-lakehouse (one row
per station-hour with quality flags) through the Databricks SQL Statement API
and keeps only readings without quality flags. Needs DATABRICKS_HOST and
DATABRICKS_TOKEN. The result is committed as data/derived/fmi_hourly_temperature.csv.gz
(FMI open data, CC BY 4.0), so this step is only needed to refresh it.

temp_south_c is the mean over stations south of 64 N, where most of Finland's
population and electricity use are; temp_all_c is the mean over all stations.
"""
import csv
import gzip
import json
import os
import time
import urllib.request

SQL = """
select ts_utc,
       avg(case when latitude < 64 then air_temp_avg_c end) as temp_south_c,
       avg(air_temp_avg_c) as temp_all_c,
       count(case when latitude < 64 then 1 end) as n_south,
       count(*) as n_all,
       avg(wind_speed_avg_ms) as wind_ms
from {table}
where coalesce(size(qc_flags), 0) = 0 and air_temp_avg_c is not null
group by ts_utc order by ts_utc
"""


def _call(host, token, path, body=None):
    req = urllib.request.Request(host + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
                                 method="POST" if body else "GET")
    return json.load(urllib.request.urlopen(req, timeout=120))


def main(warehouse_id, table="workspace.fmi_weather.silver", out="data/derived/fmi_hourly_temperature.csv.gz"):
    host, token = os.environ["DATABRICKS_HOST"], os.environ["DATABRICKS_TOKEN"]
    r = _call(host, token, "/api/2.0/sql/statements", {"warehouse_id": warehouse_id, "statement": SQL.format(table=table),
                                                      "wait_timeout": "50s", "disposition": "INLINE", "format": "JSON_ARRAY"})
    while r["status"]["state"] in ("PENDING", "RUNNING"):
        time.sleep(3)
        r = _call(host, token, "/api/2.0/sql/statements/" + r["statement_id"])
    if r["status"]["state"] != "SUCCEEDED":
        raise SystemExit(r["status"])
    cols = [c["name"] for c in r["manifest"]["schema"]["columns"]]
    rows = r["result"].get("data_array", [])
    for i in range(1, r["manifest"].get("total_chunk_count", 1)):
        rows += _call(host, token, f"/api/2.0/sql/statements/{r['statement_id']}/result/chunks/{i}").get("data_array", [])
    with gzip.open(out, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)


if __name__ == "__main__":
    import sys
    main(sys.argv[1])
