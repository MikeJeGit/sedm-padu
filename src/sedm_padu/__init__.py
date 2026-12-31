"""Skloňování českých jmen a příjmení, oslovení a určení pohlaví (pouze stdlib Python)."""

from sedm_padu.data.slovnik import SlovnikJmen, nacti_slovnik
from sedm_padu.export import exportuj_databazi
from sedm_padu.motor import (
    VysledekOsloveni,
    VysledekPohlavi,
    VysledekSklonovani,
    osloveni,
    sklonuj,
    sklonuj_pad,
    urci_pohlavi,
)
from sedm_padu.pravidla import VysledekSlova, sklonuj_slovo

__version__ = "0.1.0"

__all__ = [
    "SlovnikJmen",
    "VysledekOsloveni",
    "VysledekPohlavi",
    "VysledekSklonovani",
    "VysledekSlova",
    "__version__",
    "exportuj_databazi",
    "nacti_slovnik",
    "osloveni",
    "sklonuj",
    "sklonuj_pad",
    "sklonuj_slovo",
    "urci_pohlavi",
]
