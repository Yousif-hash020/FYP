import pytest
import torch

from phone_training.checkpoint import load, save


def test_optimizer_scheduler_and_rng_resume_and_corruption(tmp_path):
    torch.manual_seed(431)
    model = torch.nn.Linear(2, 1)
    optimizer = torch.optim.SGD(model.parameters(), lr=0.1, momentum=0.9)
    scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=1, gamma=0.8)

    def step():
        optimizer.zero_grad()
        model(torch.rand(3, 2)).square().sum().backward()
        optimizer.step()
        scheduler.step()

    step()
    bindings = {"config": "a" * 64, "dataset": "b" * 64, "framework": torch.__version__}
    generation = save(
        tmp_path,
        {
            "model": model.state_dict(),
            "optimizer": optimizer.state_dict(),
            "scheduler": scheduler.state_dict(),
            "rng": torch.get_rng_state(),
            "progress": {"steps": 1, "offset": 4},
        },
        bindings=bindings,
    )
    step()
    expected = {k: v.clone() for k, v in model.state_dict().items()}
    restored = load(tmp_path, bindings=bindings)
    model.load_state_dict(restored["model"])
    optimizer.load_state_dict(restored["optimizer"])
    scheduler.load_state_dict(restored["scheduler"])
    torch.set_rng_state(restored["rng"])
    step()
    assert all(torch.equal(v, expected[k]) for k, v in model.state_dict().items())
    with pytest.raises(ValueError, match="config/data/framework"):
        load(tmp_path, bindings={**bindings, "dataset": "c" * 64})
    with (generation / "state.safetensors").open("ab") as stream:
        stream.write(b"corrupted")
    with pytest.raises(ValueError, match="integrity"):
        load(tmp_path, bindings=bindings)
