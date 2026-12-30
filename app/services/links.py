import ipaddress
import re
import socket
from urllib.parse import urlsplit

MAX_LINKS = 3


def find_links(text: str) -> list[str]:
    links = [link.rstrip(".,;:!?)]}'\"") for link in re.findall(r"https?://\S+", text)]
    return list(dict.fromkeys(links))[:MAX_LINKS]


def remove_links(text: str) -> str:
    return re.sub(r"https?://\S+", "", text).strip()


def is_public_link(link: str) -> bool:
    """False for local and private addresses, and for anything unusual."""
    try:
        parts = urlsplit(link)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return False
        if parts.username or parts.password or parts.port not in (None, 80, 443):
            return False
        # A normal-looking name can point to a private address, so look it up
        found = socket.getaddrinfo(parts.hostname, None, type=socket.SOCK_STREAM)
        addresses = [ipaddress.ip_address(item[4][0]) for item in found]
    except (ValueError, OSError):
        return False
    return bool(addresses) and all(
        ip.is_global and not ip.is_multicast for ip in addresses
    )