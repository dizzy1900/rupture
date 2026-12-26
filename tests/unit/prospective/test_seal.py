"""Real RFC 3161 tokens from a throwaway local authority. No request leaves the machine."""

from __future__ import annotations

import shutil
import subprocess
import time
from datetime import timedelta
from pathlib import Path

import pytest
import typer

from rupture.domain import utc_now
from rupture.prospective import __main__ as cli
from rupture.prospective import verifier as v
from rupture.prospective.ledger import Ledger
from rupture.prospective.seal import expires, stamp, stamp_missing

from .conftest import T0

pytestmark = pytest.mark.skipif(
    shutil.which("openssl") is None, reason="openssl is not installed; tokens cannot be checked"
)
CONF = """
[req]
distinguished_name = dn
prompt = no
[dn]
CN = {name}
[ca]
basicConstraints = critical,CA:TRUE
keyUsage = critical,keyCertSign
[tsa]
basicConstraints = CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = critical,timeStamping
[reply]
serial = {dir}/serial
signer_digest = sha256
default_policy = 1.2.3.4.1
digests = sha256
accuracy = secs:1
[issue]
database = {dir}/index.txt
new_certs_dir = {dir}
rand_serial = yes
default_md = sha256
policy = any
[any]
commonName = supplied
"""


class Authority:
    def __init__(self, home: Path, name: str, signer_seconds: int = 172_800) -> None:
        self.home = home
        home.mkdir()
        (home / "c.cnf").write_text(CONF.format(name=name, dir=home))
        (home / "serial").write_text("01\n")
        rsa = ("-newkey", "rsa:2048", "-nodes", "-config", "c.cnf")
        self.ssl("req", "-x509", *rsa, "-keyout", "ca.key", "-out", "ca.pem", "-days", "2",
                 "-extensions", "ca")  # fmt: skip
        self.ssl(
            "req", *rsa, "-keyout", "tsa.key", "-out", "tsa.csr", "-subj", f"/CN={name} signer"
        )
        (home / "index.txt").touch()
        end = (utc_now() + timedelta(seconds=signer_seconds)).strftime("%Y%m%d%H%M%SZ")
        self.ssl("ca", "-batch", "-notext", "-config", "c.cnf", "-name", "issue", "-in", "tsa.csr",
                 "-cert", "ca.pem", "-keyfile", "ca.key", "-extensions", "tsa", "-enddate", end,
                 "-out", "tsa.crt")  # fmt: skip

    def ssl(self, *args: str) -> None:
        subprocess.run(["openssl", *args], cwd=self.home, check=True, capture_output=True)

    def reply(self, _url: str, query: bytes) -> bytes:
        (self.home / "q").write_bytes(query)
        self.ssl("ts", "-reply", "-queryfile", "q", "-signer", "tsa.crt", "-inkey", "tsa.key",
                 "-config", "c.cnf", "-section", "reply", "-out", "r")  # fmt: skip
        return (self.home / "r").read_bytes()


@pytest.fixture
def sealed(finished, tmp_path):
    tsa = Authority(tmp_path / "tsa", "throwaway test authority")
    (finished / "witness").mkdir()
    shutil.copy(tsa.home / "ca.pem", finished / "witness/tsa-ca.pem")
    entry = Ledger(finished).entries()[1]
    return tsa, finished, entry, stamp(finished, entry, "http://tsa.test", tsa.reply)


def test_token_gives_the_time_it_was_made(sealed):
    assert abs(sealed[3] - utc_now()) < timedelta(minutes=5)


def test_token_is_bound_to_the_entry(sealed):
    _, root, entry, _ = sealed
    token, ca = root / f"witness/{entry.seq:06d}.tsr", root / "witness/tsa-ca.pem"
    got, why = v.token_time("0" * 64, token, ca, None)
    assert got is None
    assert "does not verify" in why


def test_token_from_another_authority_is_refused(sealed, tmp_path):
    _, root, entry, _ = sealed
    other = Authority(tmp_path / "other", "somebody else")
    token = root / f"witness/{entry.seq:06d}.tsr"
    assert v.token_time(entry.digest, token, other.home / "ca.pem", None)[0] is None


def test_libressl_is_named_when_it_refuses_a_good_token(sealed):
    """macOS ships LibreSSL, and a bare "does not verify" would look like fraud."""
    old = Path("/usr/bin/openssl")
    text = subprocess.run([old, "version"], capture_output=True, text=True, check=False).stdout
    if not text.startswith("LibreSSL"):
        pytest.skip("the system openssl is not LibreSSL")
    _, root, entry, _ = sealed
    token, ca = root / f"witness/{entry.seq:06d}.tsr", root / "witness/tsa-ca.pem"
    assert v.token_time(entry.digest, token, ca, None)[1] == "ok"
    assert "this is LibreSSL" in v.token_time(entry.digest, token, ca, None, str(old))[1]


def der(tag: int, *parts: bytes) -> bytes:
    body = b"".join(parts)
    size = len(body).to_bytes((len(body).bit_length() + 7) // 8, "big")
    head = size if len(body) < 128 else bytes([128 + len(size)]) + size
    return bytes([tag]) + head + body


def skip_one(data: bytes) -> tuple[int, int]:
    """Where the contents of the first DER element begin and where the element ends."""
    n = data[1] & 127
    start = 2 + (n if data[1] & 128 else 0)
    return start, start + (int.from_bytes(data[2:start], "big") if data[1] & 128 else n)


@pytest.mark.parametrize("year", [2019, 2040])
def test_time_is_read_from_the_signed_part_only(sealed, year):
    """The reply's status text is not signed. A false time in it must change nothing."""
    _, root, entry, honest = sealed
    token, ca = root / f"witness/{entry.seq:06d}.tsr", root / "witness/tsa-ca.pem"
    reply = token.read_bytes()
    body = reply[skip_one(reply)[0] :]
    signed = body[skip_one(body)[1] :]
    lie = f"Time stamp: Jul  1 04:48:45 {year} GMT".encode()
    status = der(0x30, der(0x02, b"\0"), der(0x30, der(0x0C, lie)))
    token.write_bytes(der(0x30, status, signed))
    shown = subprocess.run(
        ["openssl", "ts", "-reply", "-in", str(token), "-text"], capture_output=True, check=True
    ).stdout
    assert shown.index(lie) < shown.rindex(b"Time stamp:"), "the forgery must be a real one"
    assert v.token_time(entry.digest, token, ca, None) == (honest, "ok")


def test_bad_reply_is_not_stored(sealed):
    _, root, _, _ = sealed
    entry = Ledger(root).entries()[2]
    with pytest.raises(RuntimeError, match="does not verify"):
        stamp(root, entry, "http://tsa.test", lambda *_: b"nonsense")
    assert not (root / f"witness/{entry.seq:06d}.tsr").exists()


def test_swapped_authority_certificate_is_refused(sealed):
    """The registration pins the certificate, so replacing it with a private one shows."""
    _, root, entry, _ = sealed
    why = v.Verifier(root)._witness(entry, {"tsa_ca_sha256": "0" * 64})[1]
    assert "not the registered one" in why


def test_forecast_replayed_after_the_event_is_late(sealed):
    """The dry run's windows are in 2019, and a token shows that it was made afterwards.

    That holds for an authority with an honest clock. The operator chooses the authority, so an
    ``on_time`` slot also needs the checker's own certificate (``test_tampering.py``).
    """
    _, root, entry, _ = sealed
    reg = {**Ledger(root).registration(), "mode": "prospective"}
    reg["tsa_ca_sha256"] = v.sha256((root / "witness/tsa-ca.pem").read_bytes())
    slot = v.calendar(reg)[0]
    assert slot.start == T0
    assert v.Verifier(root)._status(slot, [entry], reg, None)[0] == v.LATE


def test_a_failed_timestamp_is_retried_by_the_next_attempt(live, monkeypatch):
    """The slot is filled once, but an attempt that lost only its token can still get one."""
    asked = []
    monkeypatch.setattr(cli, "utc_now", lambda: T0 - timedelta(hours=2))
    monkeypatch.setattr(cli.seal, "stamp", lambda _root, e, url, *_: asked.append((e.seq, url)))
    (live.root / "witness").mkdir()
    (live.root / "witness/000001.tsr").touch()
    cli.issue(live.root)
    assert asked == [(live.issue.seq, "http://tsa.test")]


def test_every_kind_of_entry_is_timestamped_newest_first(live, monkeypatch):
    asked = []
    monkeypatch.setattr(cli.seal, "stamp", lambda _root, e, *_: asked.append(e.kind))
    live.ledger.record_gaps(T0 + timedelta(days=40))
    live.ledger.close("done", T0 + timedelta(days=41))
    stamp_missing(live.root, live.ledger.entries(), "http://tsa.test")
    assert asked == ["closure", "gap", "issue", "registration"]


def test_token_outlives_the_certificate_that_signed_it(tmp_path):
    """freeTSA's signer of 2016 expired in March 2026; old tokens must stay checkable."""
    tsa = Authority(tmp_path / "tsa", "short-lived signer", signer_seconds=6)
    digest, token = "ab" * 32, tmp_path / "t.tsr"
    q = subprocess.run(
        ["openssl", "ts", "-query", "-digest", digest, "-sha256", "-cert"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    token.write_bytes(tsa.reply("", q))
    ends = expires(tsa.home / "ca.pem", tsa.home / "tsa.crt")
    assert ends == expires(tsa.home / "tsa.crt") < expires(tsa.home / "ca.pem")
    time.sleep(max(0.0, (ends - utc_now()).total_seconds()) + 1.5)
    ca = str(tsa.home / "ca.pem")
    plain = subprocess.run(
        ["openssl", "ts", "-verify", "-digest", digest, "-in", str(token), "-CAfile", ca],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert "expired" in plain.stdout + plain.stderr
    got, why = v.token_time(digest, token, tsa.home / "ca.pem", None)
    assert why == "ok"
    assert got is not None
    assert got < ends


def test_live_commands_leave_a_dry_run_alone(finished):
    with pytest.raises(typer.Exit):
        cli.issue(finished)
