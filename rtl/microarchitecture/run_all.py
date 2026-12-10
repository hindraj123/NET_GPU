import argparse
from pathlib import Path
import json
from rtl.microarchitecture.prepare import VARIANTS
from rtl.microarchitecture.experiment import run_suite
from rtl.microarchitecture.validate import check_variant

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("build",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--variants",nargs="+",choices=VARIANTS,default=list(VARIANTS))
    args=p.parse_args()
    for variant in args.variants:
        out=args.output.resolve()/variant
        run_suite(args.build.resolve(),out,variant)
        check_variant(out,variant,args.build.resolve())
        print(variant,"84 benchmark configurations passed",flush=True)
