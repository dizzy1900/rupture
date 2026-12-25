"""Real RFC 3161 tokens from a throwaway local authority. No request leaves the machine."""

from __future__ import annotations

import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest
import typer

from rupture.domain import utc_now
from rupture.prospective import __main__ as cli
from rupture.prospective import verifier as v
from rupture.prospective.ledger import Ledger
from rupture.prospective.seal import stamp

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
"""


class Authority:
    def __init__(self, home: Path, name: str) -> None:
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
        self.ssl("x509", "-req", "-in", "tsa.csr", "-CA", "ca.pem", "-CAkey", "ca.key",
                 "-set_serial", "2", "-days", "2", "-extfile", "c.cnf", "-extensions", "tsa",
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
    """The dry run's windows are in 2019, and a real token shows that it was made afterwards."""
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
    monkeypatch.setattr(cli.seal, "stamp", lambda _root, e, url: asked.append((e.seq, url)))
    cli.issue(live.root)
    assert asked == [(live.issue.seq, "http://tsa.test")]


def test_live_commands_leave_a_dry_run_alone(finished):
    with pytest.raises(typer.Exit):
        cli.issue(finished)
