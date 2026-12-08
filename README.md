# gridworks-price-forecast

The price-forecast service is the fleet's one source of forward
electricity prices. For each coming hour it forecasts the price a
MarketMaker will publish for one market: the whole price a bidder in
that market faces. The LeafTransactiveNode actors read it to run their
forward-looking optimizers, so a missing forecast is a plan not made.

Today an hour's forecast price is ISO-NE's day-ahead locational marginal
price for Keene Rd (location 43790) plus the Versant Rate A-1 "Home Eco
Rate with Bonus Meter" total-delivery price (`src/gwpf/tariff.py` has
the table and the windows). The hours ISO-NE has posted are used as they
are, and hours beyond the last posted one repeat the latest posted LMP
at the same hour of day.

The service builds one forecast per ISO-NE posting. It asks ISO-NE what
has been posted, every five minutes from 12:30 Eastern until tomorrow's
prices appear and hourly otherwise, and builds a 72-hour forecast with a
new id when the posting changes. That forecast is broadcast once the
service is on the broker, and kept on disk, with a note beside it of
the ISO-NE posting it was built from and how many of its hours are
ISO-NE's own; a restart broadcasts the kept forecast again. What a caller pulls over HTTP is the kept forecast's next
48 hours under the same id, so every pulled value is in the broadcast
forecast with that id.

## What it speaks

The one boundary is a Sema word, from the versioned vocabulary of
JSON-Schema contracts for GridWorks boundaries, canonical at
[`thegridelectric/sema`](https://github.com/thegridelectric/sema):
`gw.price.forecast`, listed in `src/gwpf/sema_seed_request.yaml`.

Broadcast on RabbitMQ by the actor on the radio channel named for the
market (`e.<product>.<MarketMaker alias>`): each new forecast once, and
the forecast kept from before a restart once at start. The first
broadcast waits `GWPF_ANNOUNCE_STARTUP_DELAY_S` seconds after start, so
a journal starting alongside the actor has bound its queue.

Served over HTTP, read-only, the response byte-identical to the word's
wire form:

- `/<hyphenated service alias>/latest-forecast`, the house pattern.
- The legacy path the LTN calls, set by `GWPF_LTN_ROUTE`.
- `/ping`.

Interactive docs at `/docs` once running.

## Running

Two processes share the data dir. `gwpf rabbit` is the actor: it watches
ISO-NE, writes the kept forecast and broadcasts it. `gwpf api` serves
views of the kept forecast and never calls ISO-NE.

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
