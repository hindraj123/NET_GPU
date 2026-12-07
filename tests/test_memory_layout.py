import json
import os
from itertools import product
from pathlib import Path
import tempfile
import unittest

from xdsl.context import Context
from xdsl.dialects.builtin import ArrayAttr, Builtin, StringAttr
from xdsl.parser import Parser
from xdsl.utils.exceptions import VerifyException

from inet import Inet, prepare
from inet.layout import Layout, classify, cost
from inet.profile import emulate_profile, profile
from inet.snapshot import graph_of
from test_inet_compiler import fixture, reference, topology


class MemoryLayoutTests(unittest.TestCase):
    def test_lane_patterns_and_alignment(self):
        for addresses, pattern, words in [
            ([7,7,7,7],"broadcast",1), ([0,1,2,3],"contiguous",1),
            ([1,2,3,4],"contiguous",2), ([0,2,4,6],"strided",2),
            ([7,6,5,4],"strided",1), ([9,4,9,13],"irregular",3),
            ([255],"single",1),
        ]:
            result = classify(addresses)
            self.assertEqual((result["pattern"],result["predicted_words"]),(pattern,words))
        self.assertEqual(classify([9,4,9,13])["broadcast_addresses"],[9])
        self.assertEqual(classify([1,1],"write")["predicted_words"],2)

    def test_all_abis_roundtrip_reference_and_model(self):
        for fields in product(("aos","soa"), repeat=3):
            for n in (1,5,8,25):
                with self.subTest(fields=fields, n=n):
                    net,pairs = fixture(n,shift=n//2)
                    other,expected = fixture(n,shift=n//2)
                    order = pairs[::2]+pairs[1::2]
                    launch = prepare(net,order,layout=Layout(*fields))
                    image, emu = emulate_profile(launch)
                    self.assertEqual(emu["byte_transactions"],{"read":6*n,"write":4*n})
                    predicted = sum(emu["predicted_aligned_word_transactions"].values())
                    self.assertEqual(predicted,launch.provenance["predicted_word_transactions"])
                    touched = {a for group in emu["lane_groups"] for a in group["addresses"]}
                    self.assertEqual(touched,set(range(10*n)))
                    launch.commit(net,image)
                    self.assertEqual(topology(net),reference(other,expected))
                    self.assertEqual(launch.layout.fields,fields)
        with self.assertRaises(ValueError):
            prepare(fixture(26)[0],layout="soa")

    def test_ir_metadata_selection_and_permutations(self):
        net,pairs = fixture(8)
        order = [pairs[i] for i in (0,7,2,4,5,1,6,3)]
        launch = prepare(net,order,layout="auto")
        candidates = [Layout(*f) for f in product(("aos","soa"),repeat=3)]
        ids = [(a.id,b.id) for a,b in order]
        self.assertEqual(launch.layout,min(candidates,key=lambda layout:cost(layout,ids)))
        self.assertEqual(prepare(net,order,layout="auto").words,launch.words)
        self.assertEqual(prepare(fixture(1)[0],layout="auto").layout,Layout())
        _,emu = emulate_profile(launch)
        self.assertTrue(any(g["indirect"] and g["pattern"]=="irregular" for g in emu["lane_groups"]))
        ctx = Context()
        ctx.load_dialect(Builtin)
        ctx.load_dialect(Inet)
        graph = graph_of(Parser(ctx,str(launch.lowered)).parse_module())
        self.assertEqual(tuple(v.data for v in graph.memory_layout),launch.layout.fields)
        graph.attributes["memory_layout"] = ArrayAttr([StringAttr("bad")])
        with self.assertRaises(VerifyException):
            graph.verify()

    def test_soa_transactional_commit(self):
        net,pairs = fixture(5,shift=2)
        launch = prepare(net,pairs,layout="soa")
        image,_ = emulate_profile(launch)
        before = topology(net)
        for byte in (0,10,launch.layout.record(5,4,3),255):
            bad = bytearray(image)
            bad[byte] ^= 1
            with self.assertRaises(ValueError):
                launch.commit(net,bad)
            self.assertEqual(topology(net),before)

    @unittest.skipUnless(os.environ.get("TINYGPU_RTL"),"requires upstream TinyGPU RTL")
    def test_scalar_rtl_profiles_wave_and_save(self):
        net,pairs = fixture(8,shift=3)
        order = [pairs[i] for i in (0,7,2,4,5,1,6,3)]
        with tempfile.TemporaryDirectory() as tmp:
            for kind in ("aos","soa"):
                out = Path(tmp)/kind
                launch = prepare(net,order,layout=kind)
                report = profile(launch,out,rtl=os.environ["TINYGPU_RTL"],
                                 sv2v=os.environ.get("SV2V","sv2v"),waveform=kind=="soa")
                self.assertEqual(report["rtl"]["byte_transactions"],{"read":48,"write":32})
                self.assertEqual(json.loads((out/"profile.json").read_text())["rtl"],report["rtl"])
                cycles = [e["cycle"] for e in report["rtl"]["transactions"]]
                self.assertEqual(cycles,sorted(cycles))
                self.assertGreater(report["rtl"]["launch_cycles"],0)
                self.assertEqual((out/"execution.vcd").exists(),kind=="soa")
                if kind=="soa":
                    header = (out/"execution.vcd").read_text().split("$enddefinitions")[0]
                    for line in (out/"execution.gtkw").read_text().splitlines():
                        if line.startswith("inet_tb."):
                            signal = line.split(".")[1].split("[")[0]
                            self.assertIn(" "+signal+" ",header)
                prov = json.loads((out/"provenance.json").read_text())
                self.assertEqual(prov["memory_layout"]["records"],kind)
