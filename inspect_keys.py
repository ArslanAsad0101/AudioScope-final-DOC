
import datasets
ds = datasets.load_dataset("ashraq/esc50", split="train", streaming=True)
print(next(iter(ds)).keys())
