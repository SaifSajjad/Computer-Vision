# MobileNetV2 — Lab 7H / Project 1

Saif ur Rehman | SAP ID 70148404 | BS Robotics & AI | University of Lahore

Small-scale reproduction of the linear bottleneck ablation from MobileNetV2 (Sandler et al., CVPR 2018).

## Files
- paper.ipynb — Colab notebook with paper notes, custom model, tests, reference and custom experiments, and saved results.
- model.py — custom architecture extracted from the notebook.
- test_model.py — block shape, parameter count, full model and hand-calculated checks.
- report.pdf — two-page reproduction report.

## Running
Open paper.ipynb in Google Colab to inspect saved results. For fresh experiments, use a GPU runtime and run cells in order. CIFAR-10 and the instructor's lab7_checks.py are downloaded by the notebook.

For standalone CPU checks:
```bash
pip install torch
python test_model.py
```

For local notebook execution, also install torchvision, numpy, pandas, matplotlib, scikit-learn, opencv-python and Jupyter.

## Saved Colab results
| Model | Linear mean ± SD | ReLU6 mean ± SD |
|---|---:|---:|
| Torchvision reference (latest saved run) | 26.86 ± 2.53% | 14.18 ± 1.64% |
| Custom PyTorch model | 26.57 ± 2.03% | 15.76 ± 1.20% |

Three seeds per setting, 10 epochs, 5,000 training images and 10,000 test images. Full-width parameter check: 3,504,872.

## Provenance and AI use
The notebook is based on the instructor's Lab 7H template. Part A remains in the original notebook; the submission copy contains Part B only. ChatGPT supplied the custom code, experiments, tests, debugging and documentation assistance. The custom model was AI-assisted, not independently student-written. The student ran the Colab experiments. The saved checks and outputs were inspected; the extracted standalone tests were syntax-checked but not re-executed locally.

Paper: https://arxiv.org/abs/1801.04381

Course template: https://github.com/Kazimbalti/intelligent-vision-systems/blob/main/LAB/Lab_7/08-implement-your-own-paper.ipynb
