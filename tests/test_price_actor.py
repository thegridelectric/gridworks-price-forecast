"""The actor's announcement rules: a built document is broadcast once the
rabbit channel is up and the startup delay has passed, and the kept
document again whenever the channel comes up."""

from pathlib import Path

import pytest

from gwpf.config import GwpfSettings
from gwpf.price_actor import PriceActor
from gwpf.sema.types import PriceForecast

from test_forecast import NOW_S, CapturedIsone

DEV_IDENTITY = (
    Path(__file__).resolve().parents[1] / "dev-universe" / "d1.price-g.node.gt-006.json"
)
DELAY_S = 30


def actor(tmp_path: Path, published: list[PriceForecast]) -> PriceActor:
    settings = GwpfSettings(
        isone_user="u",
        isone_api_pass="p",
        g_node_path=DEV_IDENTITY,
        data_dir=tmp_path,
        announce_startup_delay_s=DELAY_S,
    )
    made = PriceActor(settings, source=CapturedIsone())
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


def test_the_kept_document_is_announced_when_the_channel_comes_up(
    tmp_path: Path,
) -> None:
    published: list[PriceForecast] = []
    price = actor(tmp_path, published)
    price.tick(NOW_S, channel_up=True)
    price.tick(NOW_S + DELAY_S, channel_up=True)
    assert len(published) == 1
    # A reconnect: gwbase calls the startup hook again, and the kept
    # document goes out on the new channel.
    price.local_rabbit_startup()
    price.tick(NOW_S + DELAY_S + 60, channel_up=True)
    assert published == [price.watcher.kept.forecast] * 2


def test_no_document_means_nothing_to_announce(tmp_path: Path) -> None:
    published: list[PriceForecast] = []
    price = actor(tmp_path, published)
    price.local_rabbit_startup()
    assert price.unannounced is None


if __name__ == "__main__":
    pytest.main([__file__])
