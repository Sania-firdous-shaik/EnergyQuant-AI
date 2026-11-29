import os
import subprocess
import sys

from app.pipelines.demo import sample
from app.pipelines.history import normalize


def test_synthetic_demo_is_deterministic_and_usable():
    first = sample()
    assert first.equals(sample())
    frame, quality = normalize(first)
    assert len(frame) == 1440
    assert quality['cadence_minutes'] == 60
    assert frame[['price', 'demand', 'wind', 'solar']].notna().all().all()


def test_production_refuses_demo_database():
    result = subprocess.run(
        [sys.executable, '-c', 'import app.repositories.store'],
        env={**os.environ, 'APP_ENV': 'production',
             'DATABASE_URL': 'postgresql+psycopg://energyquant:energyquant-local@localhost/energyquant'},
        capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0
    assert 'configured non-demo database password' in result.stderr


def test_production_refuses_wildcard_cors():
    result = subprocess.run(
        [sys.executable, '-c', 'import app.main'],
        env={**os.environ, 'APP_ENV': 'production', 'JWT_SECRET': 'test-only-fixture-' * 3,
             'DATABASE_URL': 'postgresql+psycopg://demo:testing@localhost/demo', 'CORS_ORIGINS': '*'},
        capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0
    assert 'Production CORS requires exact HTTPS origins' in result.stderr
