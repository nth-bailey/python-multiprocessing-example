from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class SiUnit(Enum):
    S = "s"
    DS = "ds"
    CS = "cs"
    MS = "ms"
    US = "us"
    NS = "ns"
    HZ = "Hz"
    MHZ = "MHz"
    KM = "km"
    DAM = "dam"
    M = "m"
    M_S_1 = "m/s"
    M_S_S = "m/s/s"
    M_S_5 = "m/s*5"
    DM = "dm"
    DM_S = "dm/s"
    CM = "cm"
    CM_2 = "cm^2"
    CM_S = "cm/s"
    MM = "mm"
    MM_S = "mm/s"
    MM_H = "mm/h"
    K = "K"
    DEG_C = "degC"
    CDEG_C = "cdegC"
    RAD = "rad"
    RAD_S = "rad/s"
    MRAD_S = "mrad/s"
    DEG = "deg"
    DEG_2 = "deg/2"
    DDEG_S = "ddeg/s"
    DEG_S = "deg/s"
    CDEG = "cdeg"
    CDEG_S = "cdeg/s"
    DEG_E5 = "degE5"
    DEG_E7 = "degE7"
    RPM = "rpm"
    V = "V"
    C_V = "cV"
    M_V = "mV"
    A = "A"
    C_A = "cA"
    M_A = "mA"
    M_AH = "mAh"
    AH = "Ah"
    M_T = "mT"
    GAUSS = "gauss"
    MGAUSS = "mgauss"
    H_J = "hJ"
    W = "W"
    M_G = "mG"
    G = "g"
    KG = "kg"
    PA = "Pa"
    H_PA = "hPa"
    K_PA = "kPa"
    MBAR = "mbar"
    PERCENT_SIGN = "%"
    D = "d%"
    C = "c%"
    D_B = "dB"
    D_BM = "dBm"
    KI_B = "KiB"
    KI_B_S = "KiB/s"
    MI_B = "MiB"
    MI_B_S = "MiB/s"
    BYTES = "bytes"
    BYTES_S = "bytes/s"
    BITS_S = "bits/s"
    PIX = "pix"
    DPIX = "dpix"
    G_MIN = "g/min"
    CM_3_MIN = "cm^3/min"
    L_H = "L/h"
    CM_3 = "cm^3"
    L = "l"
    L_1 = "L"


@dataclass(kw_only=True)
class Description:
    class Meta:
        name = "description"

    value: str = field(default="")


@dataclass(kw_only=True)
class Dialect:
    class Meta:
        name = "dialect"

    value: int = field()


@dataclass(kw_only=True)
class Extensions:
    class Meta:
        name = "extensions"

    any_element: None | object = field(
        default=None,
        metadata={
            "type": "Wildcard",
            "namespace": "##any",
        },
    )


class Factor(Enum):
    VALUE_1_E_2 = "1E-2"
    VALUE_360_255 = "360/255"


@dataclass(kw_only=True)
class Include:
    class Meta:
        name = "include"

    value: str = field(default="")


@dataclass(kw_only=True)
class Version:
    class Meta:
        name = "version"

    value: int = field()


@dataclass(kw_only=True)
class Deprecated:
    class Meta:
        name = "deprecated"

    since: str = field(
        metadata={
            "type": "Attribute",
            "pattern": r"(20)\d{2}-(0[1-9]|1[012])",
        }
    )
    remove_on_date: None | str = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    replaced_by: str = field(
        metadata={
            "type": "Attribute",
        }
    )
    content: list[object] = field(
        default_factory=list,
        metadata={
            "type": "Wildcard",
            "namespace": "##any",
            "mixed": True,
            "choices": (
                {
                    "name": "description",
                    "type": Description,
                },
            ),
        },
    )


@dataclass(kw_only=True)
class FieldType:
    class Meta:
        name = "field"

    type_value: str = field(
        metadata={
            "name": "type",
            "type": "Attribute",
            "pattern": r"float(\[([0-9])+\])?|double(\[([0-9])+\])?|char(\[([0-9])+\])?|int8_t(\[([0-9])+\])?|uint8_t(\[([0-9])+\])?|uint8_t_mavlink_version|int16_t(\[([0-9])+\])?|uint16_t(\[([0-9])+\])?|int32_t(\[([0-9])+\])?|uint32_t(\[([0-9])+\])?|int64_t(\[([0-9])+\])?|uint64_t(\[([0-9])+\])?|array\[[0-9]+\]",
        }
    )
    name: str = field(
        metadata={
            "type": "Attribute",
            "pattern": r"[\w_]+",
        }
    )
    print_format: None | str = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    enum: None | str = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    display: None | str = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    units: None | SiUnit = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    increment: None | float = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    min_value: None | float = field(
        default=None,
        metadata={
            "name": "minValue",
            "type": "Attribute",
        },
    )
    max_value: None | float = field(
        default=None,
        metadata={
            "name": "maxValue",
            "type": "Attribute",
        },
    )
    multiplier: None | Factor = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    default: None | str = field(
        default=None,
        metadata={
            "type": "Attribute",
            "pattern": r"\d{1,20}|0[xX][0-9a-fA-F]{1,16}|0[bB][0-1]{1,64}|2\*\*\d{1,2}|NaN",
        },
    )
    instance: None | bool = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    invalid: None | str = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    content: list[object] = field(
        default_factory=list,
        metadata={
            "type": "Wildcard",
            "namespace": "##any",
            "mixed": True,
            "choices": (
                {
                    "name": "description",
                    "type": Description,
                },
            ),
        },
    )


@dataclass(kw_only=True)
class Param:
    class Meta:
        name = "param"

    index: int = field(
        metadata={
            "type": "Attribute",
        }
    )
    label: None | str = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    units: None | SiUnit = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    multiplier: None | Factor = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    instance: None | bool = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    enum: None | str = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    decimal_places: None | int = field(
        default=None,
        metadata={
            "name": "decimalPlaces",
            "type": "Attribute",
        },
    )
    increment: None | float = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
    min_value: None | float = field(
        default=None,
        metadata={
            "name": "minValue",
            "type": "Attribute",
        },
    )
    max_value: None | float = field(
        default=None,
        metadata={
            "name": "maxValue",
            "type": "Attribute",
        },
    )
    reserved: bool = field(
        default=False,
        metadata={
            "type": "Attribute",
        },
    )
    default: None | str = field(
        default=None,
        metadata={
            "type": "Attribute",
            "pattern": r"\d{1,20}|0[xX][0-9a-fA-F]{1,16}|0[bB][0-1]{1,64}|2\*\*\d{1,2}|NaN",
        },
    )
    content: list[object] = field(
        default_factory=list,
        metadata={
            "type": "Wildcard",
            "namespace": "##any",
            "mixed": True,
        },
    )


@dataclass(kw_only=True)
class Superseded:
    class Meta:
        name = "superseded"

    since: str = field(
        metadata={
            "type": "Attribute",
            "pattern": r"(20)\d{2}-(0[1-9]|1[012])",
        }
    )
    replaced_by: str = field(
        metadata={
            "type": "Attribute",
        }
    )
    content: list[object] = field(
        default_factory=list,
        metadata={
            "type": "Wildcard",
            "namespace": "##any",
            "mixed": True,
            "choices": (
                {
                    "name": "description",
                    "type": Description,
                },
            ),
        },
    )


@dataclass(kw_only=True)
class Wip:
    class Meta:
        name = "wip"

    since: None | str = field(
        default=None,
        metadata={
            "type": "Attribute",
            "pattern": r"(20)\d{2}-(0[1-9]|1[012])",
        },
    )
    content: list[object] = field(
        default_factory=list,
        metadata={
            "type": "Wildcard",
            "namespace": "##any",
            "mixed": True,
            "choices": (
                {
                    "name": "description",
                    "type": Description,
                },
            ),
        },
    )


@dataclass(kw_only=True)
class Entry:
    class Meta:
        name = "entry"

    wip: None | Wip = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    superseded: None | Superseded = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    deprecated: None | Deprecated = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    description: None | Description = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    param: list[Param] = field(
        default_factory=list,
        metadata={
            "type": "Element",
        },
    )
    value: None | str = field(
        default=None,
        metadata={
            "type": "Attribute",
            "pattern": r"\d{1,20}|0[xX][0-9a-fA-F]{1,16}|0[bB][0-1]{1,64}|2\*\*\d{1,2}",
        },
    )
    name: str = field(
        metadata={
            "type": "Attribute",
            "pattern": r"[\w_]+",
        }
    )
    has_location: bool = field(
        default=True,
        metadata={
            "name": "hasLocation",
            "type": "Attribute",
        },
    )
    is_destination: bool = field(
        default=True,
        metadata={
            "name": "isDestination",
            "type": "Attribute",
        },
    )
    mission_only: bool = field(
        default=True,
        metadata={
            "name": "missionOnly",
            "type": "Attribute",
        },
    )


@dataclass(kw_only=True)
class Message:
    class Meta:
        name = "message"

    wip: None | Wip = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    superseded: None | Superseded = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    deprecated: None | Deprecated = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    description: Description = field(
        metadata={
            "type": "Element",
        }
    )
    field_value: list[FieldType] = field(
        default_factory=list,
        metadata={
            "name": "field",
            "type": "Element",
            "min_occurs": 1,
        },
    )
    extensions: None | Extensions = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    id: int = field(
        metadata={
            "type": "Attribute",
            "max_inclusive": 16777215,
        }
    )
    name: str = field(
        metadata={
            "type": "Attribute",
            "pattern": r"[\w_]+",
        }
    )


@dataclass(kw_only=True)
class EnumType:
    class Meta:
        name = "enum"

    wip: None | Wip = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    superseded: None | Superseded = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    deprecated: None | Deprecated = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    description: None | Description = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    entry: list[Entry] = field(
        default_factory=list,
        metadata={
            "type": "Element",
            "min_occurs": 1,
        },
    )
    name: str = field(
        metadata={
            "type": "Attribute",
            "pattern": r"[\w_]+",
        }
    )
    bitmask: bool = field(
        default=False,
        metadata={
            "type": "Attribute",
        },
    )


@dataclass(kw_only=True)
class Messages:
    class Meta:
        name = "messages"

    message: list[Message] = field(
        default_factory=list,
        metadata={
            "type": "Element",
        },
    )


@dataclass(kw_only=True)
class Enums:
    class Meta:
        name = "enums"

    enum: list[EnumType] = field(
        default_factory=list,
        metadata={
            "type": "Element",
        },
    )


@dataclass(kw_only=True)
class Mavlink:
    class Meta:
        name = "mavlink"

    include: list[Include] = field(
        default_factory=list,
        metadata={
            "type": "Element",
        },
    )
    version: None | Version = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    dialect: None | Dialect = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    enums: None | Enums = field(
        default=None,
        metadata={
            "type": "Element",
        },
    )
    messages: Messages = field(
        metadata={
            "type": "Element",
        }
    )
    file: None | str = field(
        default=None,
        metadata={
            "type": "Attribute",
        },
    )
