"""
CSV storage handler with real-time flushing, UTF-8 BOM encoding, and in-memory
deduplication for the LinkedIn Job Scraper.

``JobStorage`` is the single point of contact for persisting scraped job records.
It is designed to be used as a context manager so that the underlying file
handle is always closed cleanly, even when the scraper is interrupted.

Key design decisions:

* **Real-time flush** – every record is written *and* flushed to disk immediately
  after being added so that no data is lost if the process is killed mid-run.
* **Resume / deduplication** – if the output file already exists, all stored job
  IDs are loaded into memory on initialisation.  Subsequent ``add_job`` calls
  silently skip jobs whose IDs were already saved.
* **UTF-8 BOM encoding** (``utf-8-sig``) – makes the CSV directly readable in
  Microsoft Excel and Google Sheets without re-encoding.
"""

import os
import csv
import json
import logging
from typing import Dict, Any, Set, List, Optional

logger = logging.getLogger(__name__)

FIELDNAMES: List[str] = [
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
"""
Ordered list of CSV column names written to the output file.

The order determines the column order in the CSV header row.  Any extra keys
present in a job dictionary are silently ignored (``extrasaction="ignore"``).
"""


class JobStorage:
    """
    Manages incremental, real-time saving of scraped LinkedIn job listings to a
    CSV file with in-memory deduplication and optional JSON export.

    The class follows the context-manager protocol (``with JobStorage(...) as s``),
    which guarantees that the underlying file handle is closed on exit regardless
    of whether an exception occurred.

    Attributes:
        filepath (str): Absolute or relative path to the CSV output file.
        seen_ids (Set[str]): Set of job IDs that have already been written to the
            CSV file (populated from an existing file on initialisation).
        count (int): Number of new job records added during the current session.
    """

    def __init__(self, filepath: str = "jobs.csv") -> None:
        """
        Initialises the ``JobStorage`` instance and opens the CSV file for writing.

        If the file already exists it is opened in **append** mode and all
        existing job IDs are loaded into ``seen_ids`` to support resumable
        scraping sessions.  If the file does not exist (or is empty) a fresh
        CSV header row is written.

        Args:
            filepath (str): Path to the output CSV file.  Defaults to
                ``"jobs.csv"`` in the current working directory.

        Returns:
            None

        Raises:
            OSError: If the file cannot be opened for reading or writing (e.g.
                due to permission issues or the parent directory not existing).
            csv.Error: If the existing CSV file is malformed and cannot be
                parsed during the resume-ID loading step.
        """
        self.filepath: str = filepath
        self.seen_ids: Set[str] = set()
        self.file = None
        self.writer = None
        self.count: int = 0
        self._initialize_file()

    def _initialize_file(self) -> None:
        """
        Internal helper that opens the CSV file and pre-loads existing job IDs.

        Called once during ``__init__``.  If the output file already exists,
        all rows are scanned and their ``job_id`` values are added to
        ``self.seen_ids`` so that the current session can skip duplicates.

        The file is then opened (or created) in **append** mode with UTF-8 BOM
        encoding.  A header row is written only when the file is newly created
        or empty.

        Args:
            None

        Returns:
            None

        Raises:
            OSError: If the file cannot be opened.
            csv.Error: If the existing file cannot be parsed as CSV.
        """
        file_exists = os.path.exists(self.filepath)

        if file_exists:
            try:
                with open(self.filepath, "r", encoding="utf-8-sig") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        jid = row.get("job_id", "").strip()
                        if jid:
                            self.seen_ids.add(jid)
                logger.info(
                    f"Resuming: found {len(self.seen_ids)} existing jobs in {self.filepath}"
                )
            except Exception as e:
                logger.warning(f"Could not read existing file {self.filepath}: {e}")

        self.file = open(self.filepath, "a", newline="", encoding="utf-8-sig")
        self.writer = csv.DictWriter(
            self.file, fieldnames=FIELDNAMES, extrasaction="ignore"
        )

        if not file_exists or os.path.getsize(self.filepath) == 0:
            self.writer.writeheader()
            self.file.flush()

    def add_job(self, job: Dict[str, Any]) -> bool:
        """
        Writes a single job record to the CSV file if it has not been saved before.

        The job dictionary is normalised against ``FIELDNAMES``—any missing keys
        default to ``""`` and any extra keys are ignored.  After writing the row
        the file buffer is flushed immediately (``file.flush()``) to guarantee
        the record is persisted to disk even if the process is interrupted.

        The job's ``job_id`` is added to ``self.seen_ids`` after a successful
        write so that the same ID is not written again within the same session.

        Args:
            job (Dict[str, Any]): A dictionary containing scraped job data.
                Keys should correspond to the column names listed in ``FIELDNAMES``.
                Extra keys are silently ignored; missing keys default to ``""``.

        Returns:
            bool: ``True`` if the record was newly written to the CSV.
            ``False`` if the record was skipped because its ``job_id`` already
            exists in ``seen_ids``.

        Raises:
            csv.Error: If the row cannot be serialised to CSV format.
            OSError: If the file write or flush operation fails (e.g. disk full).
        """
        job_id = str(job.get("job_id", "")).strip()

        if job_id and job_id in self.seen_ids:
            logger.debug(f"Job ID {job_id} already saved. Skipping.")
            return False

        row = {field: job.get(field, "") for field in FIELDNAMES}
        self.writer.writerow(row)
        self.file.flush()

        if job_id:
            self.seen_ids.add(job_id)
        self.count += 1
        return True

    def export_json(self, json_filepath: Optional[str] = None) -> None:
        """
        Exports the complete contents of the CSV file to a JSON file.

        Reads all rows from the existing CSV output file and writes them as a
        JSON array.  If the CSV file does not exist an empty array is written.

        The JSON file is encoded in UTF-8 (without BOM) and uses 2-space
        indentation for readability.  Non-ASCII characters (e.g. in job titles
        or descriptions) are preserved as-is (``ensure_ascii=False``).

        Args:
            json_filepath (Optional[str]): Destination path for the JSON file.
                When ``None``, the JSON file is placed in the same directory as
                the CSV file with the same stem and a ``.json`` extension
                (e.g. ``"jobs.csv"`` → ``"jobs.json"``).

        Returns:
            None

        Raises:
            OSError: If the JSON file cannot be created or written.
            csv.Error: If the CSV file cannot be parsed during the read step.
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

    def close(self) -> None:
        """
        Closes the underlying CSV file handle if it is currently open.

        Safe to call multiple times; subsequent calls after the first are no-ops.

        Args:
            None

        Returns:
            None

        Raises:
            None
        """
        if self.file and not self.file.closed:
            self.file.close()

    def __enter__(self) -> "JobStorage":
        """
        Enables use of ``JobStorage`` as a context manager.

        Args:
            None

        Returns:
            JobStorage: The current instance, ready for use inside the ``with``
            block.

        Raises:
            None
        """
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """
        Ensures the CSV file is closed when exiting a ``with`` block.

        Called automatically by the Python runtime when the ``with`` block ends,
        whether normally or due to an exception.  Delegates to :meth:`close`.

        Args:
            exc_type: Exception class if an exception occurred, else ``None``.
            exc_val: Exception instance if an exception occurred, else ``None``.
            exc_tb: Traceback object if an exception occurred, else ``None``.

        Returns:
            None: Returning ``None`` (falsy) means any active exception is
            re-raised after the file is closed.

        Raises:
            None
        """
        self.close()
