"""Compare building-based estimates to separately located assessor parcels in each block.

Both sets use the same routing graph. This is a geographic consistency check
and does not measure error against observed travel.
"""

import argparse
import csv
import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import shapely as sh
from blocks import ROOT, SNAPSHOT, SOURCES, digest, polygons, require
from validate import select


def independent_origins(state, controls, ids, geom, research):
    con = duckdb.connect(config={"threads": 3, "memory_limit": "700MB"})
    shp = sh.STRtree(geom)
    places = controls[["lon_e6", "lat_e6"]].drop_duplicates()
    con.register("osm", places)
    label = "state=" + state
    ground = str(research / "parcels" / label / "source=*/*.parquet")
    access = str(research / "access/parcels" / label / "source=*/*.parquet")
    # Never use the parcel subset selected by the same OSM buildings.
    found = []
    reader = con.sql(
        """SELECT p.source_id,p.feature_id,p.longitude::DOUBLE AS x,p.latitude::DOUBLE AS y,p.county_fips
          FROM read_parquet(?) p ANTI JOIN osm o ON
          round(p.longitude*1e6)=o.lon_e6 AND round(p.latitude*1e6)=o.lat_e6
          WHERE p.evidence IN ('class','homestead','housing','text','use') AND p.longitude IS NOT NULL
          AND p.latitude IS NOT NULL AND p.parcel_id IS NOT NULL AND trim(p.parcel_id)<>''""",
        params=[ground],
    ).to_arrow_reader(150000)
    for batch in reader:
        rows = batch.to_pandas()
        ix, block = shp.query(sh.points(rows.x, rows.y), predicate="within")
        if len(ix):
            part = rows.iloc[ix].copy()
            part["block_id"] = ids[block]
            found.append(part[part.county_fips == part.block_id.str[:5]])
    if not found:
        con.close()
        return pd.DataFrame()
    valid = pd.concat(found, ignore_index=True).drop_duplicates(["source_id", "feature_id"], keep=False)
    con.register("keep", valid)
    result = con.execute(
        """SELECT k.block_id,t.road_gap_m,t.clinic_miles,t.clinic_id,t.accredited_id,
        t.clinic_minutes::DOUBLE AS clinic,t.accredited_minutes::DOUBLE AS accredited,
        t.accredited_miles::DOUBLE AS accredited_mi,t.extra_minutes::DOUBLE AS extra,
        t.route_status AS status
        FROM read_parquet(?) t INNER JOIN keep k USING (source_id,feature_id)""",
        [access],
    ).df()
    con.close()
    require(len(result) == len(valid), "Parcel-to-drive join failed")
    return result


def compare(frame, proxy):
    test = frame[frame.status == "both"].copy()
    pred = proxy.loc[test.block_id]
    comp = pd.DataFrame(index=pred.index)
    comp["clinic_minutes"] = np.abs(pred.clinic_seconds / 60 - test.clinic.to_numpy())
    comp["accredited_minutes"] = np.abs(pred.accredited_seconds / 60 - test.accredited.to_numpy())
    comp["extra_minutes"] = np.abs(pred.extra_seconds / 60 - test.extra.to_numpy())
    comp["accredited_miles"] = np.abs(pred.accredited_meters / 1609.344 - test.accredited_mi.to_numpy())
    comp["both_sites_agree"] = (pred.clinic_id == test.clinic_id.to_numpy()) & (
        pred.accredited_id == test.accredited_id.to_numpy()
    )
    comp["hour_flip"] = (pred.accredited_seconds > 3600) != (test.accredited.to_numpy() > 60)
    return comp.groupby(level=0).mean()


def summary(frame):
    result = {}
    for col in frame.columns:
        if col in ["both_sites_agree", "hour_flip"]:
            result[col + "_pct"] = round(100 * float(frame[col].mean()), 4)
        else:
            result[col + "_mae"] = round(float(frame[col].mean()), 4)
            result[col + "_p90_block_mae"] = round(float(frame[col].quantile(0.9)), 4)
    return result


def sensitivity(estimates, control):
    """Paired differences. Resample entire counties to keep nearby blocks together."""
    require(estimates.index.equals(control.index), "Mismatched geography")
    delta = estimates.accredited_minutes - control.accredited_minutes
    require(delta.notna().all() and len(delta) > 0, "No comparison")
    counties = delta.groupby(delta.index.str[:5]).agg(["size", "sum"]).sort_index()
    totals, sizes = counties["sum"].to_numpy(), counties["size"].to_numpy()
    require(len(sizes) > 1, "Need more than one county")
    rng = np.random.default_rng(20261223)
    samples = []
    for _ in range(40):
        chosen = rng.integers(len(sizes), size=(125, len(sizes)))
        samples.extend(totals[chosen].sum(axis=1) / sizes[chosen].sum(axis=1))
    states = delta.groupby(delta.index.str[:2]).agg(["size", "sum"])
    leave_one_out = (delta.sum() - states["sum"]) / (len(delta) - states["size"])
    return dict(
        counties=len(sizes),
        blocks_lower=int((delta < 0).sum()),
        blocks_higher=int((delta > 0).sum()),
        blocks_tied=int((delta == 0).sum()),
        states_lower=int((states["sum"] < 0).sum()),
        states_higher=int((states["sum"] > 0).sum()),
        mae_delta_minutes=round(float(delta.mean()), 4),
        bootstrap_county_95_minutes=np.round(np.quantile(samples, [0.025, 0.975]), 4).tolist(),
        leave_one_state_out_minutes=[round(float(v), 4) for v in [leave_one_out.min(), leave_one_out.max()]],
    )


def run(cache, dest):
    sources = {v["state"]: v for v in csv.DictReader(SOURCES.open(encoding="utf-8-sig"))}
    rows = []
    primary = []
    reference = []
    research = ROOT / "build/research" / SNAPSHOT
    for state in pd.read_csv(dest / "housing.csv").state:
        archive = cache / (state + ".zip")
        chk = json.loads((cache / (state + ".check.json")).read_text())
        locs = cache / (state + ".residential.parquet")
        require(chk["sha256"] == digest(locs) and sources[state]["sha256"] == digest(archive), "Wrong sample")
        frame = pd.read_parquet(locs)
        model, first = select(frame)
        record = dict(
            state=state,
            candidate_blocks=len(model),
            covered_blocks=0,
            assessor_records=0,
            assessor_paired=0,
            checked_blocks=0,
            checked_units=0,
        )
        rows.append(record)
        if model.empty:
            continue
        ids, geom = polygons(archive, model)
        matched = independent_origins(state, frame, ids, geom, research)
        if matched.empty:
            continue
        record.update(
            covered_blocks=matched.block_id.nunique(),
            assessor_records=len(matched),
            assessor_paired=int(matched.status.eq("both").sum()),
        )
        if not record["assessor_paired"]:
            continue
        m = compare(matched, model)
        control = compare(matched, first)
        record["central_accredited_mae"] = round(float(m.accredited_minutes.mean()), 4)
        record["first_accredited_mae"] = round(float(control.accredited_minutes.mean()), 4)
        require(m.index.equals(control.index), "Different geography")
        primary.append(m)
        reference.append(control)
        record.update(checked_blocks=len(m), checked_units=int(model.loc[m.index, "housing_units"].sum()))
        print(state, record["assessor_paired"], len(m), flush=True)
    records = pd.DataFrame(rows)
    records.to_csv(dest / "assessor.csv", index=False)
    estimates = pd.concat(primary)
    require(estimates.index.is_unique, "Repeated GEOID")
    controls = pd.concat(reference)
    outcomes = estimates.add_prefix("central_").join(controls.add_prefix("first_"), validate="one_to_one")
    outcomes.to_parquet(cache / "assessor-errors.parquet", compression="zstd")
    count_columns = [
        "candidate_blocks",
        "covered_blocks",
        "assessor_records",
        "assessor_paired",
        "checked_blocks",
        "checked_units",
    ]
    result = dict(
        snapshot=SNAPSHOT,
        counts=records[count_columns].sum().to_dict(),
        states_with_pairs=int((records.checked_blocks > 0).sum()),
        accredited_sensitivity=sensitivity(estimates, controls),
        central=summary(estimates),
        first_way=summary(controls),
    )
    (dest / "assessor.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--dest", type=Path, required=True)
    args = parser.parse_args()
    run(args.cache, args.dest)

