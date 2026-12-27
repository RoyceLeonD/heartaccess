"""Hidalgo pilot. A regional shape is never evidence of a residence by itself."""

from project22 import Path, sys, np, pd, sh, require, load, json, spec
from brazoria15 import same_footprint as consistent
from spatial16 import boundaries
from macomb03 import XY
from orleans08 import exclusive
from screen10 import run

BOX = (-98.48, 26.16, -97.90, 26.85)
FIPS = "48215"


def good_id(a):
    return (
        a.prop_id.gt(0)
        & a.prop_id.mod(1).eq(0)
        & ~a.prop_id.duplicated(False)
        & a.geo_id.str.fullmatch(r"[A-Za-z0-9-]{20}", na=False)
        & ~a.geo_id.duplicated(False)
    )


def homes(a):
    return (
        good_id(a)
        & a.state_cd.eq("A1")
        & a.prop_type_cd.eq("R")
        & a.yr_blt.between(1700, 2022)
        & a.imp_sqft.gt(0)
    )


def stats(a, g):
    return dict(
        rows=len(a),
        repeat_prop=int(a.prop_id.duplicated(False).sum()),
        repeat_geo=int(a.geo_id.duplicated(False).sum()),
        valid_keys=int(good_id(a).sum()),
        missing_shape=int(sh.is_missing(g).sum()),
        a1=int(a.state_cd.eq("A1").sum()),
        class_missing=int(a.state_cd.isna().sum()),
    )


def coord(x, geom):
    x["x"] = sh.get_x(geom)
    x["y"] = sh.get_y(geom)
    x[XY] = np.rint(x[["x", "y"]] * 1e6)
    return x


def screen(root, work, bounds, name):
    path = root / name
    path.mkdir(exist_ok=True)
    a, g = load(root, "regional")
    z = dict(
        quarantine=True,
        regional=stats(a, g),
        municipal={},
        different_ids=int(a.prop_id.ne(a.f_prop_id).sum()),
        creation_dates=pd.to_datetime(a.created_date, unit="ms", utc=True)
        .dt.strftime("%Y-%m-%d")
        .value_counts()
        .to_dict(),
        edited_dates=pd.to_datetime(a.last_edited_date, unit="ms", utc=True)
        .dt.strftime("%Y-%m-%d")
        .value_counts()
        .to_dict(),
    )
    require(a.globalid.is_unique and a.globalid.notna().all(), "Regional IDs")
    d = a[
        good_id(a)
        & a.prop_id.eq(a.f_prop_id)
        & a.yr_blt.between(1700, 2022)
        & ~sh.is_missing(g)
    ].copy()
    z["regional_screen"] = len(d)
    d = coord(d, sh.centroid(g[d.index]))
    for k in (
        ["edinburg"] if name == "coe" else ["palm26", "palm25", "palm24", "palm23"]
    ):
        b, h = load(root, k)
        s = z["municipal"][k] = stats(b, h)
        s["not_in_regional"] = int((~b.prop_id.isin(a.prop_id)).sum())
        ok = homes(b) & ~sh.is_missing(h)
        if k == "edinburg":
            ok &= b.improvementValue.gt(0)
        early = b[ok].reset_index().set_index("prop_id")
        s["evidence"] = len(early)
        d = d[d.prop_id.isin(early.index)].copy()
        s["matched_id"] = len(d)
        other = early.loc[d.prop_id].set_axis(d.index)
        if "area" not in d:
            d["area"] = other.imp_sqft
        same = (
            d.yr_blt.eq(other.yr_blt)
            & d.geo_id.eq(other.geo_id)
            & d.area.eq(other.imp_sqft)
        )
        d = d[same].copy()
        s["attributes"] = len(d)
        d[k] = other["index"]
        v = d[k].to_numpy()
        d = d[consistent(g[d.index], h[v]) & exclusive(h, d, v)].copy()
        s["geometry"] = len(d)
        print(k, s, flush=True)
    if name == "coe":
        p, pts = load(root, "postal")
        z["postal_total"] = len(p)
        z["postal_invalid"] = int(sh.is_missing(pts).sum())
        p = coord(p, pts)
        pid = pd.to_numeric(p.PID, errors="coerce")
        ok = (
            ~p.duplicated(XY, False)
            & p.ACTIVE.eq("Y")
            & p.PROP_TYPE.eq("R")
            & p.STATE.eq("TX")
            & p.ZIPCODE.between(78500, 78599)
            & pid.gt(0)
            & ~pid.duplicated(False)
            & ~sh.is_missing(pts)
        )
        z["unique_active"] = int(ok.sum())
        i, j = sh.STRtree(g).query(pts, predicate="intersects")
        one = (
            (np.bincount(i)[i] == 1)
            & (np.bincount(j)[j] == 1)
            & ok.to_numpy()[i]
            & (pid.to_numpy()[i] == a.prop_id.to_numpy()[j])
        )
        link = pd.Series(i[one], index=j[one])
        d = d[d.index.isin(link.index)].copy()
        z["address_id"] = len(d)
        ref = p.loc[link.loc[d.index]].set_axis(d.index)
        d = d[
            exclusive(g, ref, d.index) & exclusive(h, ref, d.edinburg.to_numpy())
        ].copy()
        d["secondary"] = ref.OBJECTID
        d["PROPERTYZIP"] = ref.ZIPCODE.astype(int).astype(str)
        z["postal_inside"] = len(d)
    else:
        d["secondary"] = d.palm26
    d["key"] = d.prop_id.astype(int).astype(str)
    d["USEDESC"] = "A1"
    require(
        len(d) > 0 and d.key.is_unique and d.secondary.is_unique, "No unique matches"
    )
    boundaries(path, work, bounds, d, g, z, "TX", FIPS, BOX, 0)


if __name__ == "__main__":
    root, work, bounds, dest = map(Path, sys.argv[1:5])
    name, stage = sys.argv[5:]
    require(name in ["coe", "palm"], "Town")
    if stage == "screen":
        screen(root, work, bounds, name)
    elif stage == "route":
        run(root / name, work, dest, "TX", "texas", name, FIPS)
    else:
        raise ValueError(stage)
