import sys
from pathlib import Path

# Support direct execution from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import runtime as rt

import shutil

from ultralytics import YOLO

# Trains our own ball detector on the two Roboflow ball datasets.
# First, once:  venv\Scripts\python tools\prepare_ball_dataset.py
# Then:         venv\Scripts\python phase_4\01_train_ball_model.py

DATA = rt.asset("datasets/ball/merged/data.yaml")
START_MODEL = rt.asset(
    "models/yolo11n.pt"
)  # start from the pretrained YOLO, so it only has to learn what a padel ball is
EPOCHS = 100  # how many times it goes through all the training images
PATIENCE = 20  # stop early if the validation score has not improved for this many epochs
IMAGE_SIZE = 640  # train at 640: the training balls are then 5 - 8 px, the same as our ball at 1280 on the video
BATCH = 16  # images per step; fits in the 8 GB of the RTX 2070
OUTPUT_MODEL = rt.asset("models/ball_yolo11n.pt")

# On Windows, training with several data loader workers must be started from inside this block.
if __name__ == "__main__":
    if not Path(DATA).is_file():
        raise FileNotFoundError("Prepare the ball dataset first; see docs/ASSETS.md")
    model = YOLO(START_MODEL)
    model.train(
        data=DATA,
        epochs=EPOCHS,
        patience=PATIENCE,
        imgsz=IMAGE_SIZE,
        batch=BATCH,
        device=rt.DEVICE,  # automatic CPU/GPU selection
        workers=4,  # processes that load and augment images while the GPU trains
        project=rt.asset("runs/ball"),
        name="yolo11n",
        exist_ok=False,
        hsv_h=0.0,  # do not shift the colour: the yellow of the ball is one of the best clues
        close_mosaic=10,  # the last 10 epochs see whole, normal images instead of 4 stitched together
        plots=True,
    )

    # Keep the best model next to the others. (Ask the trainer where it saved it: newer Ultralytics
    # versions put the run folder under runs/detect/.)
    if Path(OUTPUT_MODEL).exists():
        print(f"Existing model preserved; new weights: {model.trainer.best}")
    else:
        shutil.copy(model.trainer.best, OUTPUT_MODEL)
        print(f"Best model saved to {OUTPUT_MODEL}")
