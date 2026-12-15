import gnssjam
from gnssjam import config


def test_package_imports():
    assert gnssjam.__version__


def test_data_dirs_defined():
    assert config.DATA_DIR.name == "data"
