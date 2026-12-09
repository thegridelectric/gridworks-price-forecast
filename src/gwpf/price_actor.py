"""PriceActor: watches ISO-NE and broadcasts the forecast document.

The actor's loop steps the publication watcher. A document the watcher
builds is announced: broadcast once on the radio channel named for the
forecast's market, as soon as the actor's rabbit channel is up and the
startup delay has passed. The document kept from before a restart is
announced the same way at start, so a journal that started with the
actor has it. The watcher has already written the document to the data
dir, where the read API finds it.

`send` is fire-and-forget and rabbit discards a broadcast no queue is
bound for, so a broadcast made before the actor's own channel is open,
or before the journal has bound its queue in a stack that starts all
at once, is lost without a trace. The announcement rules above are
what keeps the journal's copy of the document whole.
"""

import json
import threading
import time

from gwbase.gridworks_actor import GridworksActor
from gwbase.sema.enums import GwGNodeClass
from gwbase.sema.types.gridworks_header import GridworksHeader
from gwbase.transport_encoding import RoutingEnvelope

from gwpf.config import GwpfSettings
from gwpf.forecast import DayAheadSource, ForecastStore, PublicationWatcher
from gwpf.isone import IsoneClient
from gwpf.sema.types import PriceForecast

TICK_S = 5


def market_name(forecast: PriceForecast) -> str:
    """The forecast's market: the MarketSlotName of any of its slots
    without the slot start."""
    return f"e.{forecast.product_name.value}.{forecast.market_maker_alias}"


class PriceActor(GridworksActor):
    """Broadcasts a `gw.price.forecast` for each ISO-NE posting, and the
    kept one once at start."""

    def __init__(
        self, settings: GwpfSettings, *, source: DayAheadSource | None = None
    ) -> None:
        super().__init__(
            settings=settings,
            g_node_class=GwGNodeClass.PriceForecastService,
            my_super_alias=settings.my_super_alias,
            my_time_coordinator_alias=settings.my_time_coordinator_alias,
        )
        self.settings: GwpfSettings = settings
        self.watcher = PublicationWatcher(
            settings,
            source
            or IsoneClient(
                settings.isone_user,
                settings.isone_api_pass.get_secret_value(),
                settings.isone_location_id,
            ),
            ForecastStore(settings.data_dir),
        )
        # The document waiting to be broadcast, cleared when sent.
        self.unannounced: PriceForecast | None = (
            None if self.watcher.kept is None else self.watcher.kept.forecast
        )
        self.announce_from_s: float = 0
        self.main_thread = threading.Thread(target=self.main, daemon=True)

    def local_start(self) -> None:
        self.announce_from_s = time.time() + self.settings.announce_startup_delay_s
        self._main_loop_running = True
        self.main_thread.start()

    def local_stop(self) -> None:
        self._main_loop_running = False
        self.main_thread.join()

    def process_message(
        self,
        *,
        envelope: RoutingEnvelope,
        body: bytes,
        header: GridworksHeader | None,
    ) -> None:
        self.logger.debug(
            "Ignored unexpected %s from %s", envelope.type_name, envelope.from_alias
        )

    def main(self) -> None:
        while self._main_loop_running:
            try:
                self.tick(time.time(), channel_up=self.consuming)
            except Exception:  # noqa: BLE001 -- the loop must survive anything
                self.logger.exception("watcher step failed")
            time.sleep(TICK_S)

    def tick(self, now_s: float, *, channel_up: bool) -> None:
        """One pass: step the watcher, announce a document it built, and
        broadcast what is unannounced once the channel is up and the
        startup delay has passed."""
        kept = self.watcher.step(now_s)
        if kept is not None:
            self.unannounced = kept.forecast
        if channel_up and now_s >= self.announce_from_s:
            forecast, self.unannounced = self.unannounced, None
            if forecast is not None:
                self.publish(forecast)

    def publish(self, forecast: PriceForecast) -> None:
        envelope = self.broadcast_envelope(
            type_name=forecast.type_name, radio_channel=market_name(forecast)
        )
        self.send(
            envelope=envelope, body=json.dumps(forecast.to_dict()).encode("utf-8")
        )
        self.logger.info(
            "published %s forecast %s", envelope.routing_key, forecast.forecast_uid
        )
