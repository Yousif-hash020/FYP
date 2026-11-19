import pytest

from phone_training.provenance import snapshot


def test_resume_binds_training_configuration_and_retains_source_bytes(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    config = tmp_path / "config.json"
    config.write_text('{"seed":1}')
    dataset = tmp_path / "dataset.json"
    dataset.write_text('{"samples":[]}')
    first = snapshot(run, config, dataset, resume=False)
    assert (run / "source/pilot.py").is_file()
    assert snapshot(run, config, dataset, resume=True) == first
    config.write_text('{"seed":2}')
    with pytest.raises(ValueError, match="changed"):
        snapshot(run, config, dataset, resume=True)
