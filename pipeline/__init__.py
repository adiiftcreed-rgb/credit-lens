"""CreditLens live data pipeline.

Fetches consolidated financial statements (Screener.in) and delayed NSE quotes
(Yahoo Finance via yfinance), validates them with accounting identities, caches
them on disk, refreshes them on a schedule with retry/back-off, and serves them
to the CreditLens dashboard through a small Flask API.
"""
__version__ = "1.0.0"
