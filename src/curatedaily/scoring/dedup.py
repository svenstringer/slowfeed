"""Deduplication — handled at ingestion time via dedup_hash.

This module exists for completeness. Deduplication is performed
during feed ingestion in ingester.py by computing a sha256 hash
of lowercase(title) + domain(url) and skipping duplicates.
"""
