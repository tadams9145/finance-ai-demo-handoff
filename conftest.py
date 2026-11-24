"""Isolated synthetic row-signing key; never sourced from workstation credentials."""

import secrets

import pytest


@pytest.fixture(autouse=True)
def synthetic_store_mac_key(monkeypatch):
    monkeypatch.setenv("EVA_STORE_MAC_KEY", secrets.token_hex(32))
    monkeypatch.delenv("EVA_STORE_MAC_KEY_FILE", raising=False)
