"""Constante pentru Gaze naturale România."""

from __future__ import annotations

DOMAIN = "gaze_naturale_ro"

# Opțiuni (config_entry.options)
CONF_VAT = "vat"
CONF_PRICES = "prices"
CONF_PRICE = "price"
CONF_FROM = "from"
CONF_WINDOW_START = "window_start"
CONF_WINDOW_END = "window_end"
CONF_NAME = "name"

DEFAULT_VAT = 21.0
DEFAULT_PCS = 10.830
DEFAULT_WINDOW_START = 25
DEFAULT_WINDOW_END = 29

STORAGE_VERSION = 1
