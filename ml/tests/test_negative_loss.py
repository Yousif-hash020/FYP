import pytest
import torch

from phone_training.negative_loss import explicit_negative_loss


def test_explicit_negative_has_finite_nonzero_gradient_without_positive_boxes():
    logits = torch.tensor([[[0.0, 5.0], [0.0, 2.0]]], requires_grad=True)
    loss = explicit_negative_loss(logits, [{"boxes": torch.empty((0, 4))}])
    loss.backward()
    assert loss.item() > 0 and torch.isfinite(logits.grad).all()
    assert (logits.grad[..., 1] > 0).all()  # gradient descent lowers false object logits
    assert (logits.grad[..., 0] < 0).all()


def test_weight_scales_only_explicit_empty_image_gradient_and_invalid_weights_fail():
    targets = [{"boxes": torch.empty((0, 4))}, {"boxes": torch.ones((1, 4))}]
    gradients = []
    for weight in (1.0, 2.0):
        logits = torch.tensor([[[0.0, 5.0]], [[0.0, 5.0]]], requires_grad=True)
        explicit_negative_loss(logits, targets, weight=weight).backward()
        gradients.append(logits.grad.clone())
    assert torch.allclose(gradients[1][0], gradients[0][0] * 2)
    assert gradients[1][1].count_nonzero() == 0
    for bad in (True, 0, -1, 5, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="weight"):
            explicit_negative_loss(logits, targets, weight=bad)
