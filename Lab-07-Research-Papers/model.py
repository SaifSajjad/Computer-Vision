"""MobileNetV2 custom model extracted from the AI-assisted Lab 7H notebook."""

import torch
import torch.nn as nn


class MyInvertedResidual(nn.Module):

    def __init__(self, cin, cout, stride=1, t=6):
        super().__init__()

        hidden = cin * t
        self.use_skip = stride == 1 and cin == cout

        # Expansion
        self.expand = nn.Identity()

        if t != 1:
            self.expand = nn.Sequential(
                nn.Conv2d(cin, hidden, 1, bias=False),
                nn.BatchNorm2d(hidden),
                nn.ReLU6()
            )

        # Depthwise convolution
        self.depthwise = nn.Sequential(
            nn.Conv2d(hidden, hidden, 3, stride, 1,
                      groups=hidden, bias=False),
            nn.BatchNorm2d(hidden),
            nn.ReLU6()
        )

        # Linear projection
        self.project = nn.Sequential(
            nn.Conv2d(hidden, cout, 1, bias=False),
            nn.BatchNorm2d(cout)
        )

    def forward(self, x):
        out = self.expand(x)
        out = self.depthwise(out)
        out = self.project(out)

        if self.use_skip:
            out = out + x

        return out


def round_channels(c):
    n = max(8, int(c + 4) // 8 * 8)
    return n + 8 if n < 0.9 * c else n


class MyMobileNetV2(nn.Module):

    def __init__(self, num_classes=1000,
                 width_mult=1.0, linear=True):
        super().__init__()

        settings = [
            (1, 16, 1, 1),
            (6, 24, 2, 2),
            (6, 32, 3, 2),
            (6, 64, 4, 2),
            (6, 96, 3, 1),
            (6, 160, 3, 2),
            (6, 320, 1, 1)
        ]

        cin = round_channels(32 * width_mult)

        layers = [
            nn.Conv2d(3, cin, 3, 2, 1, bias=False),
            nn.BatchNorm2d(cin),
            nn.ReLU6()
        ]

        for t, c, n, s in settings:
            cout = round_channels(c * width_mult)

            for i in range(n):
                block = MyInvertedResidual(
                    cin, cout, s if i == 0 else 1, t
                )

                if not linear:
                    block.project.append(nn.ReLU6())

                layers.append(block)
                cin = cout

        last = round_channels(1280 * max(1.0, width_mult))

        layers.extend([
            nn.Conv2d(cin, last, 1, bias=False),
            nn.BatchNorm2d(last),
            nn.ReLU6()
        ])

        self.features = nn.Sequential(*layers)
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Sequential(
            nn.Dropout(0.2),
            nn.Linear(last, num_classes)
        )

    def forward(self, x):
        x = self.features(x)
        x = self.pool(x)
        return self.classifier(torch.flatten(x, 1))
