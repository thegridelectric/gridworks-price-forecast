"""The actor's announcement rules: a built document is broadcast once the
rabbit channel is up and the startup delay has passed, and the document
kept from before a restart is broadcast the same way at start."""

from pathlib import Path

import pytest

from gwpf.config import GwpfSettings
from gwpf.forecast import ForecastStore, PublicationWatcher
from gwpf.price_actor import PriceActor
from gwpf.sema.types import PriceForecast

from test_forecast import NOW_S, CapturedIsone

DEV_IDENTITY = (
    Path(__file__).resolve().parents[1] / "dev-universe" / "d1.price-g.node.gt-006.json"
)
DELAY_S = 30


def settings(tmp_path: Path) -> GwpfSettings:
    return GwpfSettings(
        isone_user="u",
        isone_api_pass="p",
        g_node_path=DEV_IDENTITY,
        data_dir=tmp_path,
        announce_startup_delay_s=DELAY_S,
    )


def actor(tmp_path: Path, published: list[PriceForecast]) -> PriceActor:
    made = PriceActor(settings(tmp_path), source=CapturedIsone())
    made.publish = published.append  # type: ignore[method-assign]
    made.announce_from_s = NOW_S + DELAY_S
    return made


def test_a_built_document_waits_for_the_channel_and_the_delay(
    tmp_path: Path,
) -> None:
    published: list[PriceForecast] = []
    price = actor(tmp_path, published)
    # Built at once; the channel is not up, so nothing is sent.
    price.tick(NOW_S, channel_up=False)
    assert price.watcher.kept is not None
    assert published == []
    # The channel is up but the delay has not passed.
    price.tick(NOW_S + 5, channel_up=True)
    assert published == []
    # Sent once the delay has passed, and only once.
    price.tick(NOW_S + DELAY_S, channel_up=True)
    price.tick(NOW_S + DELAY_S + 5, channel_up=True)
    assert published == [price.watcher.kept.forecast]


def test_the_kept_document_is_announced_once_at_start(tmp_path: Path) -> None:
    # A document kept by an earlier run.
    watcher = PublicationWatcher(
        settings(tmp_path), CapturedIsone(), ForecastStore(tmp_path)
    )
    kept = watcher.step(NOW_S)
    assert kept is not None
    published: list[PriceForecast] = []
    price = actor(tmp_path, published)
    assert price.watcher.kept == kept
    price.tick(NOW_S + DELAY_S, channel_up=True)
    price.tick(NOW_S + DELAY_S + 5, channel_up=True)
    assert published == [kept.forecast]


def test_nothing_kept_means_nothing_to_announce(tmp_path: Path) -> None:
    published: list[PriceForecast] = []
    price = PriceActor(settings(tmp_path), source=CapturedIsone())
    price.publish = published.append  # type: ignore[method-assign]
    assert price.unannounced is None


if __name__ == "__main__":
    pytest.main([__file__])
