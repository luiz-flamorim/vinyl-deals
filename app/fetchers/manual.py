"""For shops that ban automated access: never contacted, prices are typed in."""
from .base import Fetcher as Base


class Fetcher(Base):
    automatic = False

    def search(self, query):
        return []

    def refresh(self, listings):
        return iter(())
