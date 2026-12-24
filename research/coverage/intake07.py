"""Unmodified full inventory and page gates from pass 06. Do not request owner fields."""

import sys
from pathlib import Path

import intake06

ROOT = "https://pub.sagis.org/arcgis/rest/services/OpenData/Parcels/MapServer"
FIELDS = "OBJECTID,PIN,PropAddress_Zip,FMV_Building,Property_Use,YearBuilt,Land_Use_1"
SOURCE = {
    "structures": (
        "https://pub.sagis.org/arcgis/rest/services/OpenData/Community/MapServer/8",
        "7f9db9888d1f41e6ad06f26f82bd3fac",
        138287,
        None,
        "OBJECTID,outline_id,PIN,status",
    ),
    "cha24": (ROOT + "/26", "64bc56413ff74aeeb18e398c79bfa7e5", 122834, None, FIELDS),
    "chatham": (ROOT + "/27", "64bc56413ff74aeeb18e398c79bfa7e5", 125326, None, FIELDS),
}


def run(name, p):
    intake06.SPEC[name] = SOURCE[name]
    intake06.acquire(name, p)


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
