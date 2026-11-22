"""The visitor address used for rate limits, behind Cloudflare -> Traefik -> this server.

Trust rules (config `proof.proxy_ranges`, `proof.cloudflare_ranges`):
- `X-Forwarded-For` is never read: Traefik does not trust it from outside, so its last entry is a Cloudflare edge
  address shared by many visitors.
- `X-Real-Ip` is trusted only when the TCP peer is one of our own proxies (Traefik overwrites it with the address that
  connected to Traefik, so a visitor cannot forge it through that path).
- `CF-Connecting-IP` is trusted only when that hop is a Cloudflare address. Anyone who reaches the origin without
  Cloudflare could write the header freely.
IPv6 visitors are bucketed by /64, because one subscriber usually holds a whole /64.
"""

from __future__ import annotations

import ipaddress

from aktuari import config as cfgmod


def _address(text: str | None):
    try:
        return ipaddress.ip_address((text or "").strip())
    except ValueError:
        return None


class ClientAddress:
    def __init__(self, cfg: dict):
        self._cloudflare = [ipaddress.ip_network(n) for n in cfgmod.get(cfg, "proof.cloudflare_ranges")]
        self._proxies = [ipaddress.ip_network(n) for n in cfgmod.get(cfg, "proof.proxy_ranges")]

    def visitor(self, peer: str | None, real_ip: str | None, cf_connecting_ip: str | None):
        """The visitor's address under the rules above, or None when the peer address is not valid."""
        peer_addr = _address(peer)
        if peer_addr is None:
            return None
        hop = _address(real_ip)
        if hop is None or not any(peer_addr in net for net in self._proxies):
            return peer_addr
        if any(hop in net for net in self._cloudflare):
            visitor = _address(cf_connecting_ip)
            if visitor is not None:
                return visitor
        return hop

    def bucket(self, peer: str | None, real_ip: str | None, cf_connecting_ip: str | None) -> str:
        """Rate-limit key: the visitor address, or its /64 for IPv6."""
        addr = self.visitor(peer, real_ip, cf_connecting_ip)
        if addr is None:
            return "unknown"
        if addr.version == 6:
            if addr.ipv4_mapped:
                return str(addr.ipv4_mapped)
            return str(ipaddress.ip_network(f"{addr}/64", strict=False))
        return str(addr)
