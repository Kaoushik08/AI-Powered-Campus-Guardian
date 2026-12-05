from pathlib import Path
import shutil
import random

random.seed(42)

SOURCE = Path(r"C:\CampusGuardian_Datasets\coco")
DEST = Path(r"C:\CampusGuardian_Datasets\campus_person")


def prepare_dataset(source_split, target_split, limit):

    image_dir = SOURCE / "images" / source_split
    label_dir = SOURCE / "labels" / source_split

    output_images = DEST / "images" / target_split
    output_labels = DEST / "labels" / target_split

    output_images.mkdir(parents=True, exist_ok=True)
    output_labels.mkdir(parents=True, exist_ok=True)

    files = sorted(label_dir.glob("*.txt"))
    random.shuffle(files)

    count = 0

    for label_file in files:

        lines = label_file.read_text().splitlines()

        person_labels = [
            line for line in lines
            if line.strip() and line.split()[0] == "0"
        ]

        if not person_labels:
            continue

        image_file = image_dir / (label_file.stem + ".jpg")

        if not image_file.exists():
            continue

        shutil.copy2(
            image_file,
            output_images / image_file.name
        )

        (output_labels / label_file.name).write_text(
            "\n".join(person_labels) + "\n"
        )

        count += 1

        if count % 100 == 0:
            print(f"{target_split}: {count}/{limit}")

        if count >= limit:
            break

    print(f"{target_split} completed: {count} images")


prepare_dataset("train2017", "train", 5000)
prepare_dataset("val2017", "val", 1000)

print("DATASET PREPARATION COMPLETED")