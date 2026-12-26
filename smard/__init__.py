"""Read-only ingestion and validation of SMARD actual consumption exports."""

from .ingestion import IngestionResult, ingest_smard

__all__ = ["IngestionResult", "ingest_smard"]
