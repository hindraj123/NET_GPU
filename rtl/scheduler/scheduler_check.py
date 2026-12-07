"""Run from NET_GPU root with PYTHONPATH=.:tests and TINYGPU_RTL set."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from inet import prepare
from inet.profile import _rtl
from test_inet_compiler import fixture, emulate, topology, reference

pin = "02b6c2ce223f606051a6d3a35ca942fbb1dffde2"
baseline = Path(os.environ["TINYGPU_RTL"]).resolve()
output = Path(sys.argv[1]).resolve()
output.mkdir(parents=True, exist_ok=True)
sv2v = os.environ.get("SV2V", "sv2v")
patch = Path(__file__).with_name("scheduler.patch").resolve()
rows = []
with tempfile.TemporaryDirectory() as tmp:
    fixed = Path(tmp)/"fixed"
    subprocess.run(["git","clone","-q","--no-hardlinks",baseline,fixed], check=True)
    subprocess.run(["git","checkout","-q","--detach",pin],cwd=fixed,check=True)
    work = Path(tmp)/"run"
    work.mkdir()
    # Compile the pristine baseline and prepare the same one-thread ROM.
    launch = prepare(fixture(1)[0])
    try:
        _rtl(launch,work,fixed,sv2v,False)
    except RuntimeError as error:
        if "kernel timed out" not in str(error):
            raise
    else:
        raise AssertionError("expected pinned baseline to stall")
    run = subprocess.run(["vvp","sim","+threads=1","+vcd","+short_watchdog"],cwd=work,
                         capture_output=True,text=True,timeout=30)
    assert run.returncode and "partial block timeout" in run.stdout
    (work/"execution.vcd").replace(output/"baseline-one.vcd")
    subprocess.run(["git","apply",patch],cwd=fixed,check=True)
    for n in (1,2,3,4,5,7,8,25):
        net,pairs = fixture(n,shift=2)
        ref,refpairs = fixture(n,shift=2)
        launch = prepare(net,pairs)
        memory,rtl = _rtl(launch,work,fixed,sv2v,n==1)
        assert memory == emulate(launch)[0]
        launch.commit(net,memory)
        assert topology(net) == reference(ref,refpairs)
        counts = rtl["byte_transactions"]
        assert counts == {"read":6*n,"write":4*n}
        rows.append(dict(pairs=n,cycles=rtl["launch_cycles"],**counts))
        if n==1:
            (work/"execution.vcd").replace(output/"corrected-one.vcd")
    for script in ("scripts/smoke_test.sh","scripts/rtl_smoke.sh"):
        subprocess.run([script],env=dict(os.environ,TINYGPU_RTL=str(fixed)),check=True)
(output/"results.json").write_text(json.dumps(rows,indent=2)+"\n")
print(rows)
