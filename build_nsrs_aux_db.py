#!/usr/bin/env python3
###############################################################################
#
#  Project:  NSRS-2022-PROJ
#  Purpose:  Build auxiliary db for new SRS from NOAA/NGS
#  Author:   Javier Jimenez Shaw
#
###############################################################################
#  Copyright (c) 2025, Javier Jimenez Shaw
#
#  Permission is hereby granted, free of charge, to any person obtaining a
#  copy of this software and associated documentation files (the "Software"),
#  to deal in the Software without restriction, including without limitation
#  the rights to use, copy, modify, merge, publish, distribute, sublicense,
#  and/or sell copies of the Software, and to permit persons to whom the
#  Software is furnished to do so, subject to the following conditions:
#
#  The above copyright notice and this permission notice shall be included
#  in all copies or substantial portions of the Software.
#
#  THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
#  OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
#  FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL
#  THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
#  LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
#  FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
#  DEALINGS IN THE SOFTWARE.
###############################################################################

import json
import os
import re
import sqlite3

AUTHORITY = "NSRS"
TRF = "TRF2022"
refs = ["NA", "PA", "CA", "MA"]
names = ["North American", "Pacific", "Caribbean", "Mariana"]
PUBLICATION_DATE = "2026-04-26"

script_dir_name = os.path.dirname(os.path.realpath(__file__))


def usage(name, table, extent_code=1262, scope_code=1024):
    #  1262 is World. Without any better option, just use it
    extent_auth = "EPSG" if extent_code == 1262 else AUTHORITY
    area = f"""
INSERT INTO usage VALUES(
    '{AUTHORITY}','{name}_USAGE','{table}','{AUTHORITY}','{name}','{extent_auth}','{extent_code}','EPSG','{scope_code}');
"""
    return area


def make_extent(code, name, desc, west, south, east, north):
    def normalize(str):
        n = float(str)
        if n < -180:
            n += 360
        if n > 180:
            n -= 360
        return n

    e = f"""
INSERT INTO extent VALUES(
    '{AUTHORITY}','{code}','{name}','{desc}', {south}, {north}, {normalize(west)}, {normalize(east)}, 0);
"""
    return e


def create_geodetic_datums():
    str = ""
    for ref, name in zip(refs, names):
        id = f"{ref}{TRF}_datum"
        datum = f"""
INSERT INTO geodetic_datum VALUES(
    '{AUTHORITY}','{id}',          -- code
    '{name} Terrestrial Reference Frame 2022',        -- name
    '{name} Terrestrial Reference Frame 2022 datum',  -- description
    'EPSG','7019',  -- ellispoid GRS 80
    'EPSG','8901',  -- prime meridian
    '{PUBLICATION_DATE}',   -- publication date
    2020.0,  -- frame reference epoch
    NULL,    -- ensemble accuracy
    NULL,    -- anchor
    NULL,    -- anchor epoch
    0);"""
        str += datum + usage(id, "geodetic_datum")
    return str


def create_geodetic_crss():
    str = ""
    types = ["geocentric", "geographic 3D", "geographic 2D"]
    suffixes = ["gc", "3D", "2D"]
    type_codes = [6500, 6423, 6422]
    for type, type_code, suffix in zip(types, type_codes, suffixes):
        for ref in refs:
            id = f"{ref}{TRF}_{suffix}"
            crs = f"""
INSERT INTO geodetic_crs VALUES(
    '{AUTHORITY}','{id}',  -- code
    '{ref}{TRF}',          -- name
    '{ref}{TRF}',          -- description
    '{type}','EPSG','{type_code}', -- {type}
    '{AUTHORITY}','{ref}{TRF}_datum', -- datum
    NULL, -- text definition
    0);"""
            str += crs + usage(id, "geodetic_crs")
    return str


def create_compound_crss():
    str = ""
    for ref in refs:
        prefix = f"{ref}{TRF}"
        id = f"{prefix}_NAPGD"
        crs = f"""
INSERT INTO compound_crs VALUES(
    '{AUTHORITY}','{id}',  -- code
    '{prefix} + NAPGD2022 compound',          -- name
    '{prefix} + NAPGD2022 compound',          -- description
    '{AUTHORITY}','{prefix}_2D',  -- horizontal
    '{AUTHORITY}','NAPGD2022',      -- vertical
    0);"""
        str += crs + usage(id, "compound_crs")
    return str

def create_vertical_datum():
    id = "NAPGD2022_datum"
    datum = f"""
INSERT INTO vertical_datum VALUES(
    '{AUTHORITY}','{id}',          -- code
    'North American-Pacific Geodetic Datum 2022',  -- name
    NULL,    -- description
    '{PUBLICATION_DATE}',   -- publication date
    2020.0,  -- frame reference epoch
    NULL,    -- ensemble accuracy
    NULL,    -- anchor
    NULL,    -- anchor epoch
    0);"""
    return datum + usage(id, "vertical_datum")


def create_vertical_crss():
    # vertical in m
    id = "NAPGD2022"
    crs = f"""
INSERT INTO vertical_crs VALUES(
    '{AUTHORITY}','{id}',            -- code
    'NAPGD2022 height',              -- name
    NULL,                            -- description
    'EPSG', '6499',                  -- vertical m
    '{AUTHORITY}','NAPGD2022_datum', -- datum
    0);"""
    str = crs + usage(id, "vertical_crs")

    # vertical in ft
    id = "NAPGD2022_ft"
    crs = f"""
INSERT INTO vertical_crs VALUES(
    '{AUTHORITY}','{id}',            -- code
    'NAPGD2022 height (ft)',         -- name
    NULL,                            -- description
    'EPSG', '1030',                  -- vertical ft
    '{AUTHORITY}','NAPGD2022_datum', -- datum
    0);"""
    str += crs + usage(id, "vertical_crs")

    return str


def create_vertical_transformations():
    id = "ITRF2020_to_NAPGD2022"
    in_file = "GEOID2022.beta_v0a.ggxf"
    out_file = "us_noaa_geoid2022_beta_v0a.tif"
    # that trigger checks the existence of some things...
    # that are in proj.db but not here.
    # so far we just delete the trigger.
    delete_trigger = """
DROP TRIGGER grid_transformation_insert_trigger;"""

    str = f"""
INSERT INTO grid_transformation VALUES(
    '{AUTHORITY}','{id}','ITRF2020 to NAPGD2022 height',NULL,
    'EPSG','9665','Geographic3D to GravityRelatedHeight (gtx)',
    'EPSG','9989', -- source CRS (ITRF2020)
    '{AUTHORITY}','NAPGD2022', -- target CRS (NAPGD2022 height)
    NULL,  -- accuracy
    'EPSG','8666','Geoid (height correction) model file','{in_file}',
    NULL,NULL,NULL,NULL,
    NULL,NULL,NULL,NULL,NULL,NULL,
    NULL,NULL,NULL,NULL,NULL,NULL,
    NULL,NULL,NULL,0);"""


    for ref in refs:
        prefix = f"{ref}{TRF}"
        compound = f"{prefix}_NAPGD"
        id_c = f"ITRF2020_to_{compound}"
        str += f"""
INSERT INTO grid_transformation VALUES(
        '{AUTHORITY}','{id_c}','ITRF2020 to {compound} height',NULL,
        'EPSG','1088','Geog3D to Geog2D+GravityRelatedHeight (gtx)',
        'EPSG','9989', -- source CRS (ITRF2020)
        '{AUTHORITY}','{compound}', -- target CRS
        NULL,  -- accuracy
        'EPSG','8666','Geoid (height correction) model file','{in_file}',
        NULL,NULL,NULL,NULL,
        NULL,NULL,NULL,NULL,NULL,NULL,
        NULL,NULL,NULL,NULL,NULL,NULL,
        NULL,NULL,NULL,0);"""
        str += usage(id_c, 'grid_transformation')

    #### uncommenting this code creates a transformation that is used instead of going through ITRF2020
    #### however we would like to achieve that with a concatenated operation.
    # str += f"""
    # INSERT INTO grid_transformation VALUES(
    #     '{AUTHORITY}','NATRF2022_to_NAPGD2022','NATRF2022 to NAPGD2022 height',NULL,
    #     'EPSG','9665','Geographic3D to GravityRelatedHeight (gtx)',
    #     '{AUTHORITY}','NATRF2022_3D', -- source CRS
    #     '{AUTHORITY}','NAPGD2022', -- target CRS (NAPGD2022 height)
    #     NULL,  -- accuracy
    #     'EPSG','8666','Geoid (height correction) model file','{in_file}',
    #     NULL,NULL,NULL,NULL,
    #     NULL,NULL,NULL,NULL,NULL,NULL,
    #     NULL,NULL,NULL,NULL,NULL,NULL,
    #     NULL,NULL,NULL,0);"""
    # str += usage('NATRF2022_to_NAPGD2022', "grid_transformation")

    alternative = f"""
INSERT INTO grid_alternatives VALUES(
    '{in_file}','{out_file}',NULL,'GTiff','geoid_like',0,NULL,'https://jjimenezshaw.github.io/NSRS-2022-PROJ/{out_file}',1,1,NULL);
"""

    return delete_trigger + str + usage(id, "grid_transformation") + alternative


def create_itrf2020_transformations():
    epp2022 = os.path.join(script_dir_name, "epp2022-beta-values.csv")
    if not os.path.exists(epp2022):
        raise Exception(
            (
                "Download file "
                "https://beta.ngs.noaa.gov/NATRF2022/epp2022-beta-values.csv"
            )
        )
    epps = {
        "NA": None,
        "PA": None,
        "CA": None,
        "MA": None,
    }
    with open(epp2022) as f:
        for line in f:
            fields = line.split(",")
            key = fields[0][0:2]  # use the first two letters: NA, CA, ...
            if key in epps:
                epps[key] = [float(x) for x in fields[1:4]]

    str = ""
    for key, value in epps.items():
        str += create_itrf2020_transformation(key + TRF, *value)
    return str


def create_itrf2020_transformation(ref, x, y, z):
    transf = f"""
INSERT INTO helmert_transformation
    ("auth_name", "code", "name",
    "description",
    "method_auth_name", "method_code", "method_name",
    "source_crs_auth_name", "source_crs_code",
    "target_crs_auth_name", "target_crs_code",
    "accuracy",
    "tx", "ty", "tz", "translation_uom_auth_name", "translation_uom_code",
    "rx", "ry", "rz", "rotation_uom_auth_name", "rotation_uom_code",
    "scale_difference", "scale_difference_uom_auth_name", "scale_difference_uom_code",
    "rate_tx", "rate_ty", "rate_tz",
    "rate_translation_uom_auth_name", "rate_translation_uom_code",
    "rate_rx", "rate_ry", "rate_rz",
    "rate_rotation_uom_auth_name", "rate_rotation_uom_code",
    "rate_scale_difference",
    "rate_scale_difference_uom_auth_name", "rate_scale_difference_uom_code",
    "epoch", "epoch_uom_auth_name", "epoch_uom_code",
    "px", "py", "pz", "pivot_uom_auth_name", "pivot_uom_code", "operation_version",
    "deprecated")
    VALUES
    ('{AUTHORITY}', 'ITRF2020_to_{ref}', 'ITRF2020 to {ref}',
    'from https://beta.ngs.noaa.gov/NATRF2022/',
    'EPSG', '1058', 'Time-dependent Coordinate Frame rotation (geog3D)',
    'EPSG', '9989',
    '{AUTHORITY}', '{ref}_3D',
    '0.00', -- accuracy
    '0', '0', '0', 'EPSG', '1025',
    '0', '0', '0', 'EPSG', '1031',
    '0', 'EPSG', '1028',
    '0', '0', '0', 'EPSG', '1027',
    '{x}', '{y}', '{z}', 'EPSG', '1032', -- milliarc-seconds per year
    '0', 'EPSG', '1030',
    '2020.0', 'EPSG', '1029',
    '', '', '', '', '', '',
    '0');"""
    return transf + usage(f"ITRF2020_to_{ref}", "helmert_transformation")


def create_nadcon_transformations():
    str = ''
    data = [
        {
            "id": "NAD83_2011_to_NATRF2022_EPSG",
            "name": "NAD83(2011) to NATRF2022 -EPSG-",
            "in_file": "nad83_2011.natrf2022_2020.conus",
            "out_file": 'us_noaa_nadcon5_nad83_2011_natrf2022_2020_conus.tif',
            "src_auth": "EPSG", "src_code": "6318",
            "tgt_auth": "EPSG", "tgt_code": "10968",
            "omit_alternative": True,
        },
        {
            "id": "NAD83_2011_to_NATRF2022",
            "name": "NAD83(2011) to NATRF2022",
            "in_file": "nad83_2011.natrf2022_2020.conus",
            "out_file": 'us_noaa_nadcon5_nad83_2011_natrf2022_2020_conus.tif',
            "src_auth": "EPSG", "src_code": "6318",
            "tgt_auth": "NSRS", "tgt_code": "NATRF2022_2D",
        },
        {
            "id": "NAD83_2011_to_NATRF2022_alaska_EPSG",
            "name": "NAD83(2011) to NATRF2022 Alaska -EPSG-",
            "in_file": "nad83_2011.natrf2022_2020.alaska",
            "out_file": 'us_noaa_nadcon5_nad83_2011_natrf2022_2020_alaska.tif',
            "src_auth": "EPSG", "src_code": "6318",
            "tgt_auth": "EPSG", "tgt_code": "10968",
            "omit_alternative": True,
        },
        {
            "id": "NAD83_2011_to_NATRF2022_alaska",
            "name": "NAD83(2011) to NATRF2022 Alaska",
            "in_file": "nad83_2011.natrf2022_2020.alaska",
            "out_file": 'us_noaa_nadcon5_nad83_2011_natrf2022_2020_alaska.tif',
            "src_auth": "EPSG", "src_code": "6318",
            "tgt_auth": "NSRS", "tgt_code": "NATRF2022_2D",
        },
        {
            "id": "NAD83_2011_to_PATRF2022_hawaii",
            "name": "NAD83(PA11) to PATRF2022 Hawaii",
            "in_file": "nad83_pa11.patrf2022_2020.hawaii",
            "out_file": 'us_noaa_nadcon5_nad83_pa11_patrf2022_2020_hawaii.tif',
            "src_auth": "EPSG", "src_code": "6322",
            "tgt_auth": "NSRS", "tgt_code": "PATRF2022_2D",
        },
    ]
    build_number = '20260731'
    for d in data:
        file1 = d["in_file"] + '.lats.trn.' + build_number + '.b'
        file2 = d["in_file"] + '.lons.trn.' + build_number + '.b'
        transformation = f"""
INSERT INTO "grid_transformation" 
    VALUES('{AUTHORITY}','{d["id"]}','{d["name"]}',
    'Uses NADCON5 method which expects longitudes positive east in range 0-360°; EPSG source and target CRSs have longitudes positive east in range -180° to +180°.',
    'EPSG','1075','NADCON5 (3D)',
    '{d["src_auth"]}','{d["src_code"]}',
    '{d["tgt_auth"]}','{d["tgt_code"]}',
    0.05, -- accuracy.
    'EPSG','8657','Latitude difference file','{file1}',
    'EPSG','8658','Longitude difference file','{file2}',
    NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,
    'NGS-Usa Conus Nadcon5',0);
"""

        alternative = f"""
INSERT INTO grid_alternatives VALUES(
    '{file1}','{d["out_file"]}',NULL,'GTiff','gridshift',0,NULL,
    'https://jjimenezshaw.github.io/NSRS-2022-PROJ/{d["out_file"]}',1,1,NULL);
"""

        alt_str = alternative if d.get("omit_alternative", False) else ''
        str += transformation + usage(d["id"], "grid_transformation") + alt_str
    return str


def create_concatenated_operations():
    # try to fix the transformation NAD83(2011) -> NATRF2022 + NAPGD2022
    # making a concatenated operation.
    # NATRF2022 > ITRF2020 > NAPGD concatenated
    str = f"""
INSERT INTO "concatenated_operation" VALUES(
    '{AUTHORITY}','NATRF2022_to_NAPGD2022_ct','NATRF2022 to NAPGD2022 concatenated',
    'NATRF2022e2020 > ITRF2020 > NAPGD concatenated',
    '{AUTHORITY}','NATRF2022_3D',
    '{AUTHORITY}','NATRF2022_NAPGD',
    0.0,
    NULL,0);
    INSERT INTO "concatenated_operation_step" VALUES('{AUTHORITY}','NATRF2022_to_NAPGD2022_ct',1,'{AUTHORITY}','ITRF2020_to_NATRF2022','reverse');
    INSERT INTO "concatenated_operation_step" VALUES('{AUTHORITY}','NATRF2022_to_NAPGD2022_ct',2,'{AUTHORITY}','ITRF2020_to_NATRF2022_NAPGD','forward');
"""
    return str + usage('NATRF2022_to_NAPGD2022_ct', 'concatenated_operation')


def dms2deg(dms):
    pattern = r"([0-9]+)\u00b0([0-9]+)'([.0-9]*).*([NSEW])"
    m = re.match(pattern, dms)
    if not m or len(m.groups()) < 4:
        raise Exception("Cannot parse dms " + dms)
    d = float(m[1])
    min = float(m[2])
    s = float(m[3]) if len(m[3]) > 0 else 0
    deg = d + min / 60 + s / 3600
    if m[4] == "S" or m[4] == "W":
        deg = -deg
    return deg


def make_conversion(e, code, name, type, feet=False):
    suffix = "_ft" if feet else ""
    unit = "(ift)" if feet else "(m)"
    unit_code = 9002 if feet else 9001
    str = ""

    padding = "NULL," * 10  # for TM.
    padding12 = "NULL," * 12  # for LC1

    # lat = e["Origin latitude (deg)"]
    # lon = e["Origin longitude west (deg)"]
    lat = dms2deg(e["Origin latitude"])
    lon = dms2deg(e["Origin longitude west"])
    k = e["Projection origin scale"]
    easting = e[f"False easting {unit}"].replace(",", "")
    northing = e[f"False northing {unit}"].replace(",", "")
    azimuth = e["Skew azimuth (deg)"]

    if type == "LC1":

        str = f"""
INSERT INTO conversion VALUES (
    '{AUTHORITY}', '{code}{suffix}', '{name} {unit}', '{e['Zone code']}',
    'EPSG', '9801', 'Lambert Conic Conformal (1SP)',
    'EPSG', '8801', 'Latitude of natural origin', {lat}, 'EPSG', '9102',
    'EPSG', '8802', 'Longitude of natural origin', {lon}, 'EPSG', '9102',
    'EPSG', '8805', 'Scale factor at natural origin', {k}, 'EPSG', '9201',
    'EPSG', '8806', 'False easting', {easting}, 'EPSG', '{unit_code}',
    'EPSG', '8807', 'False northing', {northing}, 'EPSG', '{unit_code}',
    {padding12}
    0);"""

    elif type == "TM":

        str = f"""
INSERT INTO conversion_table VALUES (
    '{AUTHORITY}', '{code}{suffix}', '{name} {unit}', '{e['Zone code']}',
    'EPSG', '9807',
    'EPSG', '8801', {lat}, 'EPSG', '9102',
    'EPSG', '8802', {lon}, 'EPSG', '9102',
    'EPSG', '8805', {k}, 'EPSG', '9201',
    'EPSG', '8806', {easting}, 'EPSG', '{unit_code}',
    'EPSG', '8807', {northing}, 'EPSG', '{unit_code}',
    {padding}
    0);"""

    elif type == "OMC":

        str = f"""
INSERT INTO conversion_table VALUES (
    '{AUTHORITY}', '{code}{suffix}', '{name} {unit}', '{e['Zone code']}',
    'EPSG', '9815',
    'EPSG', '8811', {lat}, 'EPSG', '9102',
    'EPSG', '8812', {lon}, 'EPSG', '9102',
    'EPSG', '8813', {azimuth}, 'EPSG', '9102',
    'EPSG', '8814', {azimuth}, 'EPSG', '9102',
    'EPSG', '8815', {k}, 'EPSG', '9201',
    'EPSG', '8816', {easting}, 'EPSG', '{unit_code}',
    'EPSG', '8817', {northing}, 'EPSG', '{unit_code}',
    0);"""

    else:
        raise Exception("Unknown projection type " + type)

    return str


def make_projected(e, code, name, feet=False, extent_code=None, scope_code=None):
    suffix = "_ft" if feet else ""
    unit = " (ft)" if feet else ""
    cs = 1029 if feet else 4500
    ref = e["Reference frame"]
    id = f"{code}{suffix}"
    str = f"""
INSERT INTO projected_crs VALUES (
    '{AUTHORITY}', '{id}', '{ref} / {name}{unit}', '{e['Zone code']}',
    'EPSG', '{cs}',
    '{AUTHORITY}', '{ref}_2D',
    '{AUTHORITY}', '{code}{suffix}', NULL,
    0);"""
    return str + usage(id, "projected_crs", extent_code, scope_code)


def create_spcss():
    # https://beta.ngs.noaa.gov/SPCS/json_data/zoneDefinitions.json
    # To check: https://beta.ngs.noaa.gov/SPCS/json_data/coordinates.json
    definitions = os.path.join(script_dir_name, "zoneDefinitions.json")
    if not os.path.exists(definitions):
        raise Exception(
            (
                "Download file "
                "https://beta.ngs.noaa.gov/SPCS/json_data/zoneDefinitions.json"
            )
        )
    with open(definitions) as defs:
        d = json.load(defs)

    bounds = os.path.join(script_dir_name, "zoneBounds.json")
    if not os.path.exists(bounds):
        raise Exception(
            (
                "Download file "
                "https://beta.ngs.noaa.gov/SPCS/json_data/zoneBounds.json"
            )
        )
    with open(bounds) as bnd:
        b = json.load(bnd)
        bounds_dict = {x["Zone abrv"]: x for x in b}

    str = ""
    for e in d:
        code = e["Zone abrv"]
        name = e["Zone name"]
        type = e["Proj type"]
        zone_type = e["Zone type"]
        b = bounds_dict.get(code)
        if b:
            str += make_extent(
                code,
                name,
                f"{name} ({zone_type})",
                b["Min lon west (deg)"],
                b["Min lat (deg)"],
                b["Max lon west (deg)"],
                b["Max lat (deg)"],
            )
        else:
            raise Exception(f"cannot find bounds for {code}")
        conv_m = make_conversion(e, code, name, type, feet=False)
        crs_m = make_projected(
            e, code, name, feet=False, extent_code=code, scope_code=1294
        )
        str += conv_m + crs_m
        conv_ft = make_conversion(e, code, name, type, feet=True)
        crs_ft = make_projected(
            e, code, name, feet=True, extent_code=code, scope_code=1294
        )
        str += conv_ft + crs_ft
    return str


# to run consistency checks in the db.
str = f"INSERT INTO builtin_authorities VALUES ('{AUTHORITY}');"
str += create_geodetic_datums()
str += create_geodetic_crss()
str += create_vertical_datum()
str += create_vertical_crss()
str += create_compound_crss()
str += create_vertical_transformations()
str += create_nadcon_transformations()
str += create_spcss()
str += create_itrf2020_transformations()
str += create_concatenated_operations()

empty_filename = os.path.join(script_dir_name, "empty_aux_db.sql")
if not os.path.exists(empty_filename):
    raise Exception("Generate empty_aux_db.sql with `projinfo --dump-db-structure`")

with open(empty_filename) as empty_db:
    empty_db_sql = empty_db.read()

db_sql = empty_db_sql + str

sql_filename = os.path.join(script_dir_name, "nsrs_proj.sql")
with open(sql_filename, "w") as sql:
    sql.write(db_sql)

nsrs_db = os.path.join(script_dir_name, "nsrs_proj.db")
if os.path.exists(nsrs_db):
    os.unlink(nsrs_db)
proj_db_conn = sqlite3.connect(nsrs_db)
proj_db_cursor = proj_db_conn.cursor()
proj_db_cursor.executescript(db_sql)
