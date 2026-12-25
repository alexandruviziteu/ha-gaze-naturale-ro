"""Starea introdusă de utilizator, păstrată local, și calculul din ea.

Nu există polling și nu există rețea: ``DataUpdateCoordinator`` e folosit doar ca
„sursă unică de adevăr” cu notificarea entităților. Valorile se salvează în
``helpers.storage.Store`` (nu în starea entităților), ca butonul „Închide
perioada” să modifice atomic mai multe valori fără bucle între entități.
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass, replace
from datetime import date
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from . import calc
from .const import DEFAULT_PCS, DOMAIN, STORAGE_VERSION
from .options import parse_prices, vat_percent

_LOGGER = logging.getLogger(__name__)

_FIELDS = frozenset({"old_index", "new_index", "old_date", "new_date", "pcs"})


@dataclass(frozen=True)
class GazState:
    """Valorile introduse de utilizator."""

    old_index: float | None = None
    new_index: float | None = None
    old_date: date | None = None
    new_date: date | None = None
    pcs: float = DEFAULT_PCS

    def as_json(self) -> dict[str, Any]:
        data = asdict(self)
        data["old_date"] = self.old_date.isoformat() if self.old_date else None
        data["new_date"] = self.new_date.isoformat() if self.new_date else None
        return data

    @classmethod
    def from_json(cls, raw: Any) -> GazState:
        """Citește starea salvată; câmpurile invalide devin valorile implicite."""
        if not isinstance(raw, dict):
            return cls()

        def _num(key: str) -> float | None:
            value = raw.get(key)
            return float(value) if isinstance(value, (int, float)) else None

        def _date(key: str) -> date | None:
            try:
                return date.fromisoformat(str(raw[key]))
            except (KeyError, ValueError):
                return None

        pcs = _num("pcs")
        return cls(
            old_index=_num("old_index"),
            new_index=_num("new_index"),
            old_date=_date("old_date"),
            new_date=_date("new_date"),
            pcs=pcs if pcs and pcs > 0 else DEFAULT_PCS,
        )


class GazCoordinator(DataUpdateCoordinator[GazState]):
    """Sursa unică de adevăr pentru un contor."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=None
        )
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self.data = GazState()

    async def async_load(self) -> None:
        self.data = GazState.from_json(await self._store.async_load())

    async def _async_update_data(self) -> GazState:
        return self.data

    def update_values(self, **changes: Any) -> None:
        """Schimbă una sau mai multe valori, apoi notifică entitățile și salvează.

        Cheile admise: old_index, new_index, old_date, new_date, pcs.
        """
        unknown = set(changes) - _FIELDS
        if unknown:
            raise ValueError(f"Câmpuri necunoscute: {sorted(unknown)}")
        state = replace(self.data, **changes)
        self.async_set_updated_data(state)
        self._store.async_delay_save(state.as_json, 1)

    async def async_flush(self) -> None:
        """Scrie imediat valorile, ca o reîncărcare să nu piardă salvarea întârziată."""
        await self._store.async_save(self.data.as_json())

    @property
    def estimate(self) -> calc.Estimate:
        opts = self.config_entry.options
        s = self.data
        return calc.estimate(
            s.old_index,
            s.new_index,
            s.old_date,
            s.new_date,
            s.pcs,
            parse_prices(opts),
            vat_percent(opts),
        )
