"""Shared HTTPS trust store for the scanner and the Abstract adapter."""
import os
import ssl
from functools import lru_cache


@lru_cache(maxsize=1)
def tls():
    context = ssl.create_default_context()
    if not os.getenv('SSL_CERT_FILE'):
        try:
            import certifi
        except ImportError:
            pass
        else:
            context.load_verify_locations(cafile=certifi.where())
    return context
