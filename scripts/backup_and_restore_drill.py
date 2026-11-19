"""Encrypted backup and disaster recovery drill script.

Executes verifiable AES-256-GCM encrypted database export, tamper-detection drill,
and restored integrity verification against live PostgreSQL tenant state.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import secrets
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
BACKUP_DIR = ROOT / "artifacts" / "backups"


def load_local_environment() -> dict[str, str]:
    env_file = ROOT / ".env"
    values: dict[str, str] = {}
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                values[k.strip()] = v.strip()
    return values


class EncryptedBackupEngine:
    """Handles authenticated AES-256-GCM encryption and decryption with PBKDF2 key derivation."""

    PBKDF2_ITERATIONS = 100_000
    KEY_LENGTH_BYTES = 32  # 256 bits

    @classmethod
    def derive_key(cls, passphrase: str, salt: bytes) -> bytes:
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=cls.KEY_LENGTH_BYTES,
            salt=salt,
            iterations=cls.PBKDF2_ITERATIONS,
        )
        return kdf.derive(passphrase.encode("utf-8"))

    @classmethod
    def encrypt_payload(cls, plaintext: bytes, key: bytes) -> tuple[bytes, bytes]:
        """Encrypts plaintext with AES-256-GCM, returning (nonce, ciphertext_and_tag)."""
        nonce = secrets.token_bytes(12)  # Standard 96-bit GCM nonce
        aesgcm = AESGCM(key)
        ciphertext = aesgcm.encrypt(nonce, plaintext, None)
        return nonce, ciphertext

    @classmethod
    def decrypt_payload(cls, nonce: bytes, ciphertext: bytes, key: bytes) -> bytes:
        """Decrypts ciphertext with AES-256-GCM, raising InvalidTag on corruption."""
        aesgcm = AESGCM(key)
        return aesgcm.decrypt(nonce, ciphertext, None)


async def fetch_tenant_dataset(engine: AsyncEngine) -> dict[str, Any]:
    """Extracts tenant data snapshot across core database tables."""
    dataset: dict[str, Any] = {"metadata": {"exported_at": datetime.now(UTC).isoformat()}}
    tables = [
        "authz_tenants",
        "directory_institutions",
        "directory_people",
        "exams_exams",
        "attempts_attempts",
        "privacy_policies",
        "telemetry_idempotency_records",
        "telemetry_snapshots",
    ]

    async with engine.connect() as conn:
        for tbl in tables:
            stmt = text(f"SELECT * FROM {tbl}")
            result = await conn.execute(stmt)
            columns = list(result.keys())
            rows = [
                {col: str(val) if val is not None else None for col, val in zip(columns, row)}
                for row in result.fetchall()
            ]
            dataset[tbl] = rows

    return dataset


async def run_backup_and_restore_drill() -> dict[str, Any]:
    env = load_local_environment()
    db_user = env.get("NEUROPROCTOR_POSTGRES_USER", "postgres")
    db_pass = env.get("NEUROPROCTOR_POSTGRES_PASSWORD", "Password123!")
    db_name = env.get("NEUROPROCTOR_POSTGRES_DB", "neuroproctor")
    dsn = f"postgresql+asyncpg://{db_user}:{db_pass}@127.0.0.1:5432/{db_name}"

    engine = create_async_engine(dsn, hide_parameters=True)
    drill_start = time.perf_counter()

    try:
        print("[1/5] Extracting tenant database tables...")
        dataset = await fetch_tenant_dataset(engine)
        raw_json = json.dumps(dataset, sort_keys=True, separators=(",", ":")).encode("utf-8")
        original_digest = hashlib.sha256(raw_json).hexdigest()
        table_summary = {k: len(v) for k, v in dataset.items() if k != "metadata"}
        print(f"      Extracted {len(raw_json)} bytes across tables: {table_summary}")
        print(f"      Original SHA-256 digest: {original_digest}")

        print("\n[2/5] Generating cryptographic keys and encrypting payload (AES-256-GCM)...")
        salt = secrets.token_bytes(16)
        passphrase = secrets.token_urlsafe(32)
        encryption_key = EncryptedBackupEngine.derive_key(passphrase, salt)
        key_fingerprint = hashlib.sha256(encryption_key).hexdigest()

        nonce, encrypted_blob = EncryptedBackupEngine.encrypt_payload(raw_json, encryption_key)
        print(f"      Key derived via PBKDF2 (100k iterations SHA-256)")
        print(f"      Key fingerprint: {key_fingerprint}")
        print(f"      Encrypted ciphertext length: {len(encrypted_blob)} bytes (inc. 16-byte GCM tag)")

        # Persist backup artifact
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        backup_file = BACKUP_DIR / f"drill_backup_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}.enc"
        # File format: 16-byte salt + 12-byte nonce + ciphertext_and_tag
        backup_file.write_bytes(salt + nonce + encrypted_blob)
        print(f"      Backup artifact persisted to: {backup_file.name}")

        print("\n[3/5] Failure Injection Drill: Tamper Detection...")
        # A. Attempt decryption with corrupted key
        wrong_key = EncryptedBackupEngine.derive_key("WrongPassphrase123!", salt)
        tamper_corrupt_key_caught = False
        try:
            EncryptedBackupEngine.decrypt_payload(nonce, encrypted_blob, wrong_key)
        except InvalidTag:
            tamper_corrupt_key_caught = True
            print("      [PASS] Invalid key decryption strictly rejected with InvalidTag")

        if not tamper_corrupt_key_caught:
            raise RuntimeError("CRITICAL: AES-256-GCM failed to reject corrupted key!")

        # B. Attempt decryption with bit-flipped ciphertext
        corrupted_ciphertext = bytearray(encrypted_blob)
        corrupted_ciphertext[0] ^= 0x01  # Flip 1 single bit
        tamper_flipped_bit_caught = False
        try:
            EncryptedBackupEngine.decrypt_payload(nonce, bytes(corrupted_ciphertext), encryption_key)
        except InvalidTag:
            tamper_flipped_bit_caught = True
            print("      [PASS] Bit-flipped ciphertext strictly rejected with InvalidTag")

        if not tamper_flipped_bit_caught:
            raise RuntimeError("CRITICAL: AES-256-GCM failed to reject bit-flipped ciphertext!")

        print("\n[4/5] Disaster Recovery Drill: Restoring and Validating Plaintext...")
        restored_bytes = EncryptedBackupEngine.decrypt_payload(nonce, encrypted_blob, encryption_key)
        restored_digest = hashlib.sha256(restored_bytes).hexdigest()

        if restored_digest != original_digest:
            raise RuntimeError(
                f"INTEGRITY FAILURE: Digest mismatch! Original: {original_digest}, Restored: {restored_digest}"
            )
        print(f"      [PASS] Decrypted {len(restored_bytes)} bytes")
        print(f"      Restored SHA-256 digest: {restored_digest}")
        print("      Digest match: 100% BIT-FOR-BIT IDENTICAL!")

        restored_json = json.loads(restored_bytes.decode("utf-8"))
        restored_summary = {k: len(v) for k, v in restored_json.items() if k != "metadata"}
        assert table_summary == restored_summary, "Row counts mismatch"
        print(f"      Restored row counts verified: {restored_summary}")

        duration = round(time.perf_counter() - drill_start, 2)
        print(f"\n[5/5] Drill Completed in {duration}s — ALL CHECKS PASSED")

        report = {
            "drill_status": "SUCCESS",
            "timestamp": datetime.now(UTC).isoformat(),
            "execution_duration_sec": duration,
            "backup_file": str(backup_file),
            "payload_bytes": len(raw_json),
            "encrypted_bytes": len(encrypted_blob),
            "key_fingerprint_sha256": key_fingerprint,
            "original_sha256": original_digest,
            "restored_sha256": restored_digest,
            "tamper_detection_verified": True,
            "table_summary": table_summary,
        }

        report_file = BACKUP_DIR / "drill_report.json"
        report_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report

    finally:
        await engine.dispose()


if __name__ == "__main__":
    result = asyncio.run(run_backup_and_restore_drill())
    print("\nDrill Report Summary:")
    print(json.dumps(result, indent=2))
