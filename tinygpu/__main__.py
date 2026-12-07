import argparse

from .backend import encode
from .frontend import lower_matmul


def main():
    parser = argparse.ArgumentParser(description="Compile row-major u8 matrix multiplication.")
    parser.add_argument("rows", type=int)
    parser.add_argument("inner", type=int)
    parser.add_argument("cols", type=int)
    parser.add_argument("--emit", choices=["mlir", "hex"], default="hex")
    args = parser.parse_args()
    try:
        module = lower_matmul(args.rows, args.inner, args.cols)
        words = encode(module)
    except ValueError as error:
        parser.error(str(error))
    if args.emit == "mlir":
        print(module)
    else:
        for word in words:
            print(f"{word:04x}")


if __name__ == "__main__":
    main()
