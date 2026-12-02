"""Provably fair dice verifier.

Standard library only. Reproduces the outcome of a dice roll from
(server seed, client seed, nonce) the way the Duel dice game does it,
as written up in the ProvablyFair.org clean room specification
(github.com/ProvablyFair-org/duel-dice, docs/ALGORITHM.md).

    commitment = sha256(bytes.fromhex(server_seed)).hexdigest()
    digest     = hmac_sha256(key=bytes.fromhex(server_seed), msg=f"{client_seed}:{nonce}")
    roll       = first 4 bytes as big endian uint32, rejected if >= LIMIT, mod 10001
"""
import hashlib
import hmac
from fractions import Fraction

N = 10001                      # rolls 0 to 10000, shown as 0.00 to 100.00
LIMIT = (2 ** 32 // N) * N     # 4294959453, a whole number of ranges, so no modulo bias


def commitment(server_seed: str) -> str:
    """Hex SHA-256 of the 32 raw bytes the server seed encodes."""
    return hashlib.sha256(bytes.fromhex(server_seed)).hexdigest()


def digest(server_seed: str, client_seed: str, nonce: int) -> bytes:
    msg = f"{client_seed}:{nonce}".encode("utf-8")
    return hmac.new(bytes.fromhex(server_seed), msg, hashlib.sha256).digest()


def roll_from_digest(d: bytes):
    """Integer roll 0 to 10000, or None if all eight chunks are rejected."""
    for i in range(0, 32, 4):
        v = int.from_bytes(d[i:i + 4], "big")
        if v < LIMIT:
            return v % N
    return None


def roll(server_seed: str, client_seed: str, nonce: int):
    return roll_from_digest(digest(server_seed, client_seed, nonce))


def win_count(bet_type: str, target: int) -> int:
    """Number of winning rolls out of 10001."""
    return N - 1 - target if bet_type == "over" else target


def is_win(bet_type: str, target: int, r: int) -> bool:
    return r > target if bet_type == "over" else r < target


def multiplier(bet_type: str, target: int, edge: Fraction = Fraction(1, 1000)) -> Fraction:
    """Exact payout multiplier: (1 - edge) / win chance."""
    return (1 - edge) * N / win_count(bet_type, target)


def verify_bet(server_seed, server_seed_hashed, client_seed, nonce, bet_type, target, recorded_roll):
    """Returns (commitment_ok, computed_roll, roll_ok)."""
    c_ok = commitment(server_seed) == server_seed_hashed
    r = roll(server_seed, client_seed, nonce)
    return c_ok, r, r == recorded_roll


if __name__ == "__main__":
    # Vector V1 from the specification, bet 50120986
    s = "528555039caf67c0219c9537cf6626c63cb0bfa384b72571410e522773270eb5"
    assert commitment(s) == "91afc2eb50c2c801865a533f7b2a3177fc46bda00fcb500bd290ff73f09e1832"
    assert digest(s, "bRNvtSn0hp2uVFRe", 0).hex().startswith("91cb700c")
    assert roll(s, "bRNvtSn0hp2uVFRe", 0) == 4234
    print("ok: commitment, HMAC and roll match test vector V1 (roll 42.34)")
