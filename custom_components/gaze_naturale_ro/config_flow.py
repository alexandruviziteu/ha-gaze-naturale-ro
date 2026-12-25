"""Config flow și options flow (fără credențiale, fără rețea)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    DateSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
from homeassistant.util import dt as dt_util

from .const import (
    CONF_FROM,
    CONF_NAME,
    CONF_PRICE,
    CONF_PRICES,
    CONF_VAT,
    CONF_WINDOW_END,
    CONF_WINDOW_START,
    DEFAULT_VAT,
    DEFAULT_WINDOW_END,
    DEFAULT_WINDOW_START,
    DOMAIN,
)
from .options import vat_percent, window

PRICE_SELECTOR = NumberSelector(
    NumberSelectorConfig(min=0.0001, max=100, step="any", mode=NumberSelectorMode.BOX)
)
VAT_SELECTOR = NumberSelector(
    NumberSelectorConfig(
        min=0, max=100, step=0.1, mode=NumberSelectorMode.BOX, unit_of_measurement="%"
    )
)
DAY_SELECTOR = NumberSelector(
    NumberSelectorConfig(min=1, max=31, step=1, mode=NumberSelectorMode.BOX)
)


class GazConfigFlow(ConfigFlow, domain=DOMAIN):
    """Un contor per intrare; sunt permise mai multe intrări."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> GazOptionsFlow:
        return GazOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            name = str(user_input[CONF_NAME]).strip() or "Gaze naturale"
            today = dt_util.now().date().isoformat()
            return self.async_create_entry(
                title=name,
                data={},
                options={
                    CONF_VAT: float(user_input[CONF_VAT]),
                    CONF_PRICES: [
                        {CONF_FROM: today, CONF_PRICE: float(user_input[CONF_PRICE])}
                    ],
                    CONF_WINDOW_START: DEFAULT_WINDOW_START,
                    CONF_WINDOW_END: DEFAULT_WINDOW_END,
                },
            )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default="Gaze naturale"): TextSelector(),
                    vol.Required(CONF_PRICE): PRICE_SELECTOR,
                    vol.Required(CONF_VAT, default=DEFAULT_VAT): VAT_SELECTOR,
                }
            ),
        )


class GazOptionsFlow(OptionsFlowWithReload):
    """Opțiuni: TVA și fereastră, adăugare și ștergere de prețuri pe perioade."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="init", menu_options=["general", "add_price", "remove_price"]
        )

    def _rows(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.config_entry.options.get(CONF_PRICES, [])]

    def _save(self, **changes: Any) -> ConfigFlowResult:
        return self.async_create_entry(data={**self.config_entry.options, **changes})

    async def async_step_general(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self._save(
                **{
                    CONF_VAT: float(user_input[CONF_VAT]),
                    CONF_WINDOW_START: int(user_input[CONF_WINDOW_START]),
                    CONF_WINDOW_END: int(user_input[CONF_WINDOW_END]),
                }
            )
        start, end = window(self.config_entry.options)
        return self.async_show_form(
            step_id="general",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_VAT, default=vat_percent(self.config_entry.options)
                    ): VAT_SELECTOR,
                    vol.Required(CONF_WINDOW_START, default=start): DAY_SELECTOR,
                    vol.Required(CONF_WINDOW_END, default=end): DAY_SELECTOR,
                }
            ),
        )

    async def async_step_add_price(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Adaugă un rând; o dată deja existentă își schimbă prețul."""
        if user_input is not None:
            start = str(user_input[CONF_FROM])
            rows = [r for r in self._rows() if r.get(CONF_FROM) != start]
            rows.append({CONF_FROM: start, CONF_PRICE: float(user_input[CONF_PRICE])})
            rows.sort(key=lambda r: str(r[CONF_FROM]))
            return self._save(**{CONF_PRICES: rows})
        return self.async_show_form(
            step_id="add_price",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_FROM, default=dt_util.now().date().isoformat()
                    ): DateSelector(),
                    vol.Required(CONF_PRICE): PRICE_SELECTOR,
                }
            ),
        )

    async def async_step_remove_price(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        rows = self._rows()
        errors: dict[str, str] = {}
        if user_input is not None:
            chosen = set(user_input[CONF_PRICES])
            kept = [r for r in rows if str(r[CONF_FROM]) not in chosen]
            if kept:
                return self._save(**{CONF_PRICES: kept})
            errors["base"] = "last_price"
        options = [
            SelectOptionDict(
                value=str(r[CONF_FROM]),
                label=f"{r[CONF_FROM]} — {r[CONF_PRICE]} lei/kWh",
            )
            for r in rows
        ]
        return self.async_show_form(
            step_id="remove_price",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PRICES): SelectSelector(
                        SelectSelectorConfig(
                            options=options,
                            multiple=True,
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
            errors=errors,
        )
