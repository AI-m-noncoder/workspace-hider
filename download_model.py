"""Download and unpack the Vosk Russian model into models/."""
import pathlib
import urllib.request
import zipfile
import sys

MODEL_NAME = "vosk-model-small-ru-0.22"
MODEL_URL  = f"https://alphacephei.com/vosk/models/{MODEL_NAME}.zip"
DEST_DIR   = pathlib.Path("models")
ZIP_PATH   = DEST_DIR / f"{MODEL_NAME}.zip"
MODEL_PATH = DEST_DIR / MODEL_NAME


def download():
    DEST_DIR.mkdir(exist_ok=True)

    if MODEL_PATH.exists():
        print(f"Model already exists at {MODEL_PATH}, skipping download.")
        return

    print(f"Downloading {MODEL_URL}")
    print("(~45 MB, please wait...)\n")

    def _progress(block_num, block_size, total_size):
        downloaded = block_num * block_size
        if total_size > 0:
            pct = min(downloaded / total_size * 100, 100)
            bar = "#" * int(pct / 2)
            sys.stdout.write(f"\r  [{bar:<50}] {pct:.0f}%")
            sys.stdout.flush()

    urllib.request.urlretrieve(MODEL_URL, ZIP_PATH, reporthook=_progress)
    print("\n\nExtracting...")

    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zf.extractall(DEST_DIR)

    ZIP_PATH.unlink()
    print(f"Done! Model saved to {MODEL_PATH.resolve()}")


if __name__ == "__main__":
    download()
