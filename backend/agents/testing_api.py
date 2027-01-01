"""Local collection check that reports aggregate information only."""
from backend.injection.chroma import collection


if __name__ == "__main__":
    target = collection()
    print(f"{target.name}: {target.count()} chunks")
