# Provably Fair Dice: verify a roll yourself

How a provably fair dice roll is built from a server seed, a client seed and a nonce, with a short Python verifier that reproduces 6,700 of 6,700 recorded bets from the crypto casino Duel.

Live page: https://makedatskrilla.github.io/provably-fair-dice/

## The formula

```
commitment = SHA-256( bytes.fromhex(server_seed) )
digest     = HMAC-SHA256( key = bytes.fromhex(server_seed), message = client_seed + ":" + nonce )
v          = first 4 bytes of digest, big endian uint32
roll       = v mod 10001, redraw from the next 4 bytes if v >= 4,294,959,453
display    = roll / 100
```

Roll over wins when the roll is strictly greater than the target. The multiplier is (1 minus edge) times 10,001 divided by the number of winning rolls. The edge served on every recorded bet was 0.1%.

## Results

| Check | Passed | Bets |
| --- | ---: | ---: |
| Hash shown before the bet matches the revealed server seed | 6,700 | 6,700 |
| Roll recomputed exactly | 6,700 | 6,700 |
| Win or loss matches | 6,700 | 6,700 |
| Multiplier matches to 18 decimals | 6,700 | 6,700 |
| Payout matches to 18 decimals | 6,700 | 6,700 |

With one input changed (client seed, nonce, server seed, or plain SHA-256 instead of HMAC) 0 of 6,700 rolls match. Chance level is about 0.67.

Recorded rolls over ten bands: chi square 9.56, df 9, p = 0.388. A fixed demo seed rolled 1,000,000 times: chi square 115.83 over 100 bands, df 99, p = 0.119, mean roll 50.0012.

## Files

| File | What it holds |
| --- | --- |
| `data/bets.csv` | All 6,700 bets with seeds, nonce, target, recorded and computed roll and a 1 or 0 per check. |
| `data/seeds.csv` | The 134 server seeds, their hashes, client seed, bet count and nonce range. |
| `data/verification-summary.csv` | Totals for every check and the chi square results. |
| `data/tamper-test.csv` | Matches with one input changed. |
| `data/captured-roll-bands.csv` | Recorded rolls in ten bands. |
| `data/demo-roll-bands.csv` | 1,000,000 demo seed rolls in 100 bands. Not casino data. |
| `data/roll-over-targets.csv` | Win chance, multiplier and return for common targets. |
| `code/pfdice.py` | The verifier. Run it directly to check test vector V1. |
| `code/build_data.py` | Rebuilds every CSV from the pinned capture file. |

## Rebuild

```
python code/pfdice.py
python code/build_data.py
```

Python 3 standard library only. The build downloads the capture from the ProvablyFair.org repo at commit 5856c4b, or takes a local copy as its first argument. About three seconds.

## Sources

- duel.com, Provably Fair page, Overview tab: server seed, client seed, nonce and the hex encoded SHA-256 commitment.
- ProvablyFair.org, duel-dice audit repo, MIT license: https://github.com/ProvablyFair-org/duel-dice . The 6,700 bet capture from 11 April 2026 and the clean room algorithm specification in docs/ALGORITHM.md.

## What this does not cover

Roll over bets only, from one account and one session. Roll under is the mirror rule (roll below the target) but was not in the capture. Provably fair says nothing about the size of the house edge, which is visible in the multiplier.

## Related

- Kaggle dataset: https://www.kaggle.com/datasets/makedatskrilla/provably-fair-dice-6700-verified-rolls
- Kaggle notebook: https://www.kaggle.com/code/makedatskrilla/verify-a-provably-fair-dice-roll-in-python
- House Edge Index, sourced house edge and RTP figures: https://makedatskrilla.github.io/house-edge-index/
- Video Poker Paytables: https://makedatskrilla.github.io/video-poker-paytables/
- Blackjack Strategy Cost: https://makedatskrilla.github.io/blackjack-strategy-cost/

## License

Data, code and text: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See `LICENSE`. The bet capture comes from ProvablyFair.org under the MIT license, notice included in `LICENSE`.

Not affiliated with any casino and not advice to play.
