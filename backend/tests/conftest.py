import os
from pathlib import Path
import tempfile

# Set configuration before app imports construct the engine.
TEST_HOME = tempfile.TemporaryDirectory(prefix="energyquant-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(TEST_HOME.name) / 'test.sqlite'}"
os.environ["MODEL_DIRECTORY"] = TEST_HOME.name

os.environ["DATA_DIRECTORY"] = TEST_HOME.name
