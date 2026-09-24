"""
CSV and JSON storage handler with real-time flushing and deduplication.
"""

import os
import csv
import json
import logging
from typing import Dict, Any, Set, List, Optional

logger = logging.getLogger(__name__)

FIELDNAMES = [
    "job_id",
    "title",
    "company",
    "company_url",
    "location",
    "workplace_type",
    "date_posted",
    "employment_type",
    "seniority_level",
    "job_function",
    "industries",
    "applicants_count",
    "easy_apply",
    "job_url",
    "description",
]


class JobStorage:
    """
    Manages incremental real-time saving of scraped job listings to CSV.
    """

    def __init__(self, filepath: str = "jobs.csv"):
        self.filepath = filepath
        self.seen_ids: Set[str] = set()
        self.file = None
        self.writer = None
        self.count = 0
        self._initialize_file()

    def _initialize_file(self):
        file_exists = os.path.exists(self.filepath)

        if file_exists:
            # Read existing job_ids for deduplication and resume capability
            try:
                with open(self.filepath, "r", encoding="utf-8-sig") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        jid = row.get("job_id", "").strip()
                        if jid:
                            self.seen_ids.add(jid)
                logger.info(f"Resuming: found {len(self.seen_ids)} existing jobs in {self.filepath}")
            except Exception as e:
                logger.warning(f"Could not read existing file {self.filepath}: {e}")

        # Open in append mode
        self.file = open(self.filepath, "a", newline="", encoding="utf-8-sig")
        self.writer = csv.DictWriter(self.file, fieldnames=FIELDNAMES, extrasaction="ignore")

        if not file_exists or os.path.getsize(self.filepath) == 0:
            self.writer.writeheader()
            self.file.flush()

    def add_job(self, job: Dict[str, Any]) -> bool:
        """
        Adds and flushes a job record if it is not a duplicate.
        Returns True if newly added, False if duplicate.
        """
        job_id = str(job.get("job_id", "")).strip()

        # If job has an ID and we've already saved it, skip
        if job_id and job_id in self.seen_ids:
            logger.debug(f"Job ID {job_id} already saved. Skipping.")
            return False

        # Normalize fields
        row = {field: job.get(field, "") for field in FIELDNAMES}

        self.writer.writerow(row)
        self.file.flush()  # Guarantee immediate write to disk

        if job_id:
            self.seen_ids.add(job_id)
        self.count += 1
        return True

    def export_json(self, json_filepath: Optional[str] = None):
        """
        Exports the entire CSV dataset to a JSON file.
        """
        if not json_filepath:
            base, _ = os.path.splitext(self.filepath)
            json_filepath = f"{base}.json"

        jobs: List[Dict[str, Any]] = []
        if os.path.exists(self.filepath):
            with open(self.filepath, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                jobs = list(reader)

        with open(json_filepath, "w", encoding="utf-8") as f:
            json.dump(jobs, f, indent=2, ensure_ascii=False)
        logger.info(f"Exported {len(jobs)} jobs to JSON: {json_filepath}")

    def close(self):
        """Closes the underlying file handle."""
        if self.file and not self.file.closed:
            self.file.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
