# gridworks-price-forecast

The price-forecast service is the fleet's one source of forward
electricity prices. For each coming hour it forecasts the price a
MarketMaker will publish for one market: the whole price a bidder in
that market faces, the wholesale price at the market's pricing node
plus the delivery price the houses' tariff charges for that hour. The
houses' transactive nodes read it to plan their heating a day or two
ahead, so a missing forecast is a plan not made.

The forecast follows the day-ahead market. Once a day, early in the
afternoon, ISO New England posts the next day's hourly prices; the
service watches for that posting, every five minutes from 12:30 Eastern
until tomorrow's prices appear and hourly otherwise, and when it comes
builds one forecast document for the next three days, with a new
identity. The hours ISO New England has posted are used as they are,
and the hours beyond them repeat the latest posted price at the same
hour of the day. The document is broadcast once for the journal and
anyone listening, and kept until the next posting, so a restart
broadcasts the kept document again. What a caller pulls is a view of
the kept document, the coming two days under the same identity, so
every pulled value is in a broadcast forecast with that identity.
Beside the document the service keeps a note of what it was built
from: which posting, and how many of its hours are ISO New England's
own.

## What it speaks

Two Sema words, from the versioned vocabulary of JSON-Schema contracts
for GridWorks boundaries, canonical at
[`thegridelectric/sema`](https://github.com/thegridelectric/sema) and
listed in the seed `src/gwpf/sema_seed_request.yaml`:
`gw.price.forecast`, one price per hourly slot for one market under one
forecast identity, which the service emits; and `residential.tou.tariff`,
the delivery tariff it prices from.

The forecast leaves the service three ways:

- Broadcast on RabbitMQ by the actor on the radio channel named for the
  market (`e.<product>.<MarketMaker alias>`): each new document once,
  and the document kept from before a restart once at start. The first
  broadcast waits `GWPF_ANNOUNCE_STARTUP_DELAY_S` seconds after start,
  so a journal starting alongside the actor has bound its queue.
- Kept on disk as the document, beside its basis note.
- Served over HTTP, read-only, the response byte-identical to the word's
  wire form, at `/<hyphenated service alias>/latest-forecast` (the
  house pattern), at the path the LTN calls (set by `GWPF_LTN_ROUTE`),
  with `/ping` beside them and interactive docs at `/docs`.

## Where the price comes from

The wholesale part is ISO New England's day-ahead locational marginal
price at the market's pricing node (Keene Rd, location 43790), read
from ISO-NE's web services: first what has been posted, then the posted
days hour by hour. The delivery part is Versant Rate A-1 "Home Eco Rate
with Bonus Meter", read hour by hour from the `residential.tou.tariff`
word: the registry's Versant instance, vendored with the snapshot as
`src/gwpf/sema/samples/residential.tou.tariff.000.json`, which states
the sheet's revision, the seasons, the period windows, the delivery
price of each period in each season and the holidays. `src/gwpf/tariff.py`
is the reader, and the service keeps no copy of the sheet.

## Running

Two processes share the data dir, each a systemd unit on the service's
box under the identity of the registered GNode it is. `gwpf rabbit` is
the actor: it watches ISO-NE, keeps the forecast document and broadcasts
it. `gwpf api` serves views of the kept document and never calls
ISO-NE.

```
cp template.env .env     # fill in the ISO-NE account
uv sync --all-groups
uv run gwpf rabbit       # watch ISO-NE, keep and broadcast forecasts
uv run gwpf api          # serve on 127.0.0.1:8532
uv run gwpf show         # print the forecast view served now
./ci.sh                  # what CI runs: lint, format, tests
```

The defaults are a dev run in the `d1` universe on a local broker, with
the GNode record in `dev-universe/d1.price-g.node.gt-006.json`, a copy of
the registry's dev-universe export at the commit in
`dev-universe/REGISTRY_COMMIT`. A refresh is a copy at the new commit
plus the new hash.

`scripts/regen_sema_snapshot.sh` regenerates the vendored Sema snapshot
under `src/gwpf/sema` from a sibling `../sema` checkout; never edit the
snapshot by hand. The seed has no `staging` block, so the snapshot is
published-only; `check_staging.py` in the snapshot fails `./ci.sh` on any
staging word and on a seed that changed since the build.
`service/` has the systemd units and the shell aliases a box login uses.

## The image

Every push that changes the code, the identity file or the Dockerfile
builds one image for linux/amd64 and linux/arm64, each platform on its
own runner, and pushes it to `ghcr.io/thegridelectric/gwpf`, tagged
`<YYYYMMDD>__<short sha>` (the commit's UTC date and its first seven
hex); a push to `main` also moves `latest`. A branch's image is what an
experiment pins before the branch merges. Pin the dated tag; the full
commit sha is inside the image as the label
`org.opencontainers.image.revision`.

The image runs `gwpf`, and its command picks the process: `api` by
default, or `rabbit`. The dev-universe identity is inside it at
`/price/g.node.gt.json`, which `GWPF_G_NODE_PATH` already names, so a
`d1` run sets nothing for identity. Every other setting is a `GWPF_`
environment variable; there is no `.env` in the image. The kept
forecast lives under `/data`, so one named volume keeps it across a
restart:

```
docker run --env-file price.env -v price-data:/data ghcr.io/thegridelectric/gwpf:<tag> rabbit
docker run --env-file price.env -v price-data:/data -p 8532:8532 ghcr.io/thegridelectric/gwpf:<tag> api
```

A local build is `docker build -t gwpf:<YYYYMMDD>__<short sha>__dirty .`:
no registry prefix, so it cannot be pushed by mistake, and the `__dirty`
suffix says the tree it came from is not a commit.
