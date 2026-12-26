"""Standalone checks extracted from the saved Colab verification cells.
These checks can be run with Python or pytest.
"""
import torch
from model import MyInvertedResidual, MyMobileNetV2


def count_params(model):
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


def test_block_shape_and_parameters():
    block = MyInvertedResidual(16, 24, stride=2)
    x = torch.randn(2, 16, 32, 32)

    output = block(x)
    params = count_params(block)

    assert output.shape == (2, 24, 16, 16)
    assert params == 5136

    print("Output shape:", output.shape)
    print("Parameters:", params)
    print("Block checks passed")


def test_full_model():
    model = MyMobileNetV2().eval()

    with torch.no_grad():
        output = model(torch.randn(2, 3, 224, 224))

    params = count_params(model)

    print("Output shape:", output.shape)
    print("Parameters:", params)

    assert output.shape == (2, 1000)
    assert params == 3504872

    print("Full model checks passed")


def test_hand_calculated_value():
    b = MyInvertedResidual(1, 1, t=1).eval()

    with torch.no_grad():
        b.depthwise[0].weight.zero_()
        b.depthwise[0].weight[0, 0, 1, 1] = 1
        b.project[0].weight.fill_(-2)

        x = torch.ones(1, 1, 3, 3)
        output = b(x)

    assert torch.allclose(output, -x, atol=1e-4)

    print("Hand-calculated test passed")


if __name__ == "__main__":
    test_block_shape_and_parameters()
    test_full_model()
    test_hand_calculated_value()
