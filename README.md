# redirect-hop-check

Check one saved HTTP redirect chain for Location, method, and header carry-over.

[![Checks](https://github.com/bde-labs/redirect-hop-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/redirect-hop-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-green) ![MIT](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run `uvx --from git+https://github.com/bde-labs/redirect-hop-check redirect-hop-check` with a saved JSON file, or install with `pipx install git+https://github.com/bde-labs/redirect-hop-check`. From a checkout, use `python3 -B -m redirect_hop_check`:

```sh
python3 -B -m redirect_hop_check samples/fail-chain-short.json
```

```text
hop 1 chain-short -
```

## What it checks

It validates saved hops, resolves Location values, checks method transitions, origins and headers, and stops on loops and hop limits. `location-comma` rejects a comma anywhere in the one Location value, including a query such as `/z?a=1,2`. Use `--json` first for JSON output and `--limit` to set the hop limit. The default limit of 20 is the Fetch limit, not an RFC limit.

Origin is lowercase scheme, lowercase host, and effective port. Under section 15.4.9, 307 and 308 keep the method. The content-header names are `content-encoding`, `content-language`, `content-location`, `content-type`, `content-length`, `digest`, and `last-modified`.

The urljoin column was measured on Python 3.12.3 and Python 3.9.25 on 2026-12-07. The first six rows use base `http://a.example/x/y?q=1#frag`.

| Location | This tool | urljoin |
| --- | --- | --- |
| `/z` | `http://a.example/z#frag` | `http://a.example/z` |
| `z` | `http://a.example/x/z#frag` | `http://a.example/x/z` |
| `../z` | `http://a.example/z#frag` | `http://a.example/z` |
| `//b.example/z` | `http://b.example/z#frag` | `http://b.example/z` |
| `?r=2` | `http://a.example/x/y?r=2#frag` | `http://a.example/x/y?r=2` |
| `./b:c` | `http://a.example/x/b:c#frag` | `http://a.example/x/b:c` |
| `http:z` | `location-scheme` | `http://a.example/x/z` |
| `?` (base `http://a.example/x`) | `http://a.example/x?` | `http://a.example/x` |
| `z` (base `http://a.example/a/b/..`) | `http://a.example/a/z` | `http://a.example/a/b/z` |

## Scope and non-goals

This tool reads a local file. It does not send requests or print header values.

## Contributing

Run `bash check` from the project directory before submitting changes.

Report bugs or request checks at https://github.com/bde-labs/redirect-hop-check/issues. Ask questions and share fixtures at https://github.com/bde-labs/redirect-hop-check/discussions.
