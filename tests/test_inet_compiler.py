"""Synthetic graph fixtures. Optionally execute the emitted ROM on upstream RTL."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from xdsl.context import Context
from xdsl.dialects.builtin import ArrayAttr, Builtin, StringAttr
from xdsl.parser import Parser
from xdsl.utils.exceptions import VerifyException

from inet import Inet, from_net, interpret, lower, prepare
from inet.dialect import BatchOp, PairOp, RecordOp
from inet.snapshot import graph_of
from interaction_net import Boundary, Delta, Epsilon, Gamma, Net, lafont_rules, rewrite
from test_matmul import execute


def fixture(n, shift=0, symbols=(Gamma,Gamma)):
    net = Net()
    left = [net.agent(symbols[0]) for _ in range(n)]
    right = [net.agent(symbols[1]) for _ in range(n)]
    pairs = list(zip(left, right))
    for a,b in pairs:
        net.connect(a.principal,b.principal)
    ports = [p for a,b in pairs for p in a.auxiliary+b.auxiliary]
    for i,p in enumerate(ports):
        net.connect(p, net.interface(f"x{(i+shift)%len(ports):03d}"))
    return net, pairs


def topology(net):
    # Canonical for these fixtures: agent order follows original/declarative
    # creation order. Include ordered port indices and multiplicity of loops.
    agents = sorted(net.agents, key=lambda a:a.id)
    def name(p):
        if isinstance(p, Boundary):
            return ("boundary", p.name)
        return ("agent", agents.index(p.agent), p.index)
    return ([a.symbol for a in agents], net.loops,
            {frozenset((name(p),name(q))) for p,q in net.wires.items()})


def reference(net, pairs):
    for pair in pairs:
        rewrite(net, pair, lafont_rules())
    return topology(net)


def emulate(launch):
    image = bytearray(launch.memory)
    trace = execute(launch.words, image, launch.threads)
    return image, trace


class InetTests(unittest.TestCase):
    def test_all_rules_roundtrip_and_reference(self):
        for symbols in [(Gamma,Gamma),(Delta,Delta),(Epsilon,Epsilon),
                        (Epsilon,Gamma),(Epsilon,Delta),(Delta,Gamma)]:
            with self.subTest(symbols=symbols):
                net,pairs = fixture(2, symbols=symbols)
                ctx = Context()
                ctx.load_dialect(Builtin)
                ctx.load_dialect(Inet)
                module = Parser(ctx, str(from_net(net))).parse_module()
                expected = reference(net,pairs)
                self.assertEqual(topology(interpret(module)), expected)
                lowered = lower(module)
                self.assertEqual(topology(interpret(lowered)), expected)
                self.assertEqual(sum(isinstance(op,RecordOp) for op in graph_of(lowered).body.block.ops), 2)

    def test_loops_and_internal_auxiliary_rejected_only_by_device(self):
        net = Net()
        a,b = net.agent(Gamma),net.agent(Gamma)
        net.connect(a.principal,b.principal)
        net.connect(a.auxiliary[0],b.auxiliary[1])
        net.connect(a.auxiliary[1],b.auxiliary[0])
        net.add_loop()
        with self.assertRaisesRegex(ValueError, "external"):
            prepare(net)
        result = interpret(from_net(net))
        self.assertEqual(result.loops, 3)
        self.assertEqual(topology(result), reference(net,[(a,b)]))

    def test_cross_pair_conflict(self):
        net = Net()
        a,b,c,d = [net.agent(Gamma) for _ in range(4)]
        net.connect(a.principal,b.principal)
        net.connect(c.principal,d.principal)
        net.connect(a.auxiliary[0],c.auxiliary[1])
        for agent in (a,b,c,d):
            for p in agent.auxiliary:
                if p not in net.wires:
                    net.connect(p,net.interface(f"{agent.id}.{p.index}"))
        with self.assertRaises(VerifyException):
            from_net(net,[(a,b),(c,d)])
        launch = prepare(net)
        self.assertEqual(launch.threads, 1)
        before = topology(interpret(launch.module))
        launch.commit(net, emulate(launch)[0])
        self.assertEqual(topology(net), before)

    def test_ir_rejects_duplicate_mixed_batches_and_corrupt_recipe(self):
        net,pairs = fixture(1)
        with self.assertRaises(VerifyException):
            from_net(net,pairs+pairs)
        d,e = net.agent(Epsilon),net.agent(Epsilon)
        net.connect(d.principal,e.principal)
        graph = graph_of(from_net(net))
        block = graph.body.block
        for op in list(block.ops):
            if isinstance(op, BatchOp):
                block.erase_op(op)
        block.add_op(BatchOp.create(operands=[p.ref for p in block.ops if isinstance(p,PairOp)]))
        with self.assertRaises(VerifyException):
            graph.verify()
        module = lower(from_net(net))
        rec = next(op for op in graph_of(module).body.block.ops if isinstance(op,RecordOp))
        rec.attributes["joins"] = ArrayAttr([StringAttr("L1 R1")])
        with self.assertRaises(VerifyException):
            module.verify()

    def test_gpu_limits_and_unsupported_rules(self):
        for n in (0,26):
            with self.assertRaisesRegex(ValueError,"1..25"):
                prepare(fixture(n)[0])
        with self.assertRaisesRegex(ValueError,"Gamma/Gamma"):
            prepare(fixture(1,symbols=(Delta,Delta))[0])

    def test_runtime_gather_same_rom_different_wiring(self):
        for n in (1,4,5,25):
            runs = []
            for shift in (0,1):
                net,pairs = fixture(n,shift)
                ref,rpairs = fixture(n,shift)
                launch = prepare(net, list(reversed(pairs)))
                image,trace = emulate(launch)
                reads = sum(len(addresses) for (_,pc),addresses in trace.items()
                            if launch.words[pc] >> 12 == 7)
                self.assertEqual(reads, 6*n)
                self.assertEqual(len(launch.memory), 256)
                launch.commit(net,image)
                self.assertEqual(topology(net), reference(ref,rpairs))
                runs.append((launch.words, image[6*n:10*n]))
            self.assertEqual(runs[0][0], runs[1][0])
            self.assertNotEqual(runs[0][1], runs[1][1])

    def test_same_rom_follows_runtime_descriptors(self):
        # Reordering two task descriptors swaps the output slots at run time.
        # The validated host rejects an unsolicited change to its launch order.
        net, _ = fixture(2)
        launch = prepare(net)
        original, _ = emulate(launch)
        changed = bytearray(launch.memory)
        changed[:4] = changed[2:4] + changed[:2]
        execute(launch.words, changed, 2)
        self.assertEqual(changed[12:20], original[16:20] + original[12:16])
        with self.assertRaises(ValueError):
            launch.commit(net, changed)

    def test_host_atomicity_and_replay(self):
        net,pairs = fixture(4)
        launch = prepare(net)
        image,_ = emulate(launch)
        before = topology(net)
        for pos in (0,39,255):
            bad = bytearray(image)
            bad[pos] ^= 1
            with self.assertRaises(ValueError):
                launch.commit(net,bad)
            self.assertEqual(topology(net), before)
        rewrite(net,pairs[-1],lafont_rules())
        stale = topology(net)
        with self.assertRaisesRegex(ValueError,"stale"):
            launch.commit(net,image)
        self.assertEqual(topology(net),stale)

    def test_provenance(self):
        net,pairs = fixture(2)
        launch = prepare(net,pairs)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "graph.json"
            launch.export(path)
            meta = json.loads(path.read_text())
        self.assertEqual([pc["word"] for pc in meta["shared_kernel_pcs"]],list(launch.words))
        for t,lane in enumerate(meta["lanes"]):
            self.assertEqual(lane["source_agents"],[a.id for a in pairs[t]])
            self.assertEqual(meta["graph_ir"][lane["pair_ir"]]["op"],"inet.active_pair")
            self.assertEqual(meta["record_ir"][lane["record_ir"]]["op"],"inet.rewrite_record")
            self.assertEqual(meta["graph_ir"][lane["batch_ir"]]["op"],"inet.batch")
            self.assertEqual(lane["shared_pc_range"],[0,len(launch.words)])
            self.assertEqual(lane["record_offset"],12+4*t)

    @unittest.skipUnless(os.environ.get("TINYGPU_RTL"), "set TINYGPU_RTL for upstream RTL")
    def test_rtl_runtime_gather(self):
        root = Path(__file__).resolve().parents[1]
        sources = sorted((Path(os.environ["TINYGPU_RTL"])/"src").glob("*.sv"))
        self.assertTrue(sources, "missing upstream RTL sources")
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            with (work/"gpu.v").open("w") as f:
                subprocess.run([os.environ.get("SV2V","sv2v"),*sources],stdout=f,check=True)
            subprocess.run(["iverilog","-g2012","-s","inet_tb","-o","sim","gpu.v",
                            root/"tests/inet_tb.sv"],cwd=work,check=True)
            observed = []
            for shift in (0,1):
                net,_ = fixture(4,shift)
                ref,rpairs = fixture(4,shift)
                launch = prepare(net)
                program = launch.words + (0,)*(256-len(launch.words))
                if not observed:
                    (work/"program.hex").write_text("".join(f"{w:04x}\n" for w in program))
                else:
                    self.assertEqual(launch.words, observed[0][0])
                (work/"memory.hex").write_text("".join(f"{b:02x}\n" for b in launch.memory))
                run = subprocess.run(["vvp","sim","+threads=4"],cwd=work,text=True,
                                     capture_output=True,check=True,timeout=30)
                returned = bytes(int(line,16) for line in (work/"returned.hex").read_text().splitlines()
                                 if not line.startswith("//"))
                self.assertEqual(returned, emulate(launch)[0])
                launch.commit(net,returned)
                self.assertEqual(topology(net),reference(ref,rpairs))
                observed.append((launch.words,returned[24:40]))
                self.assertIn("24 byte reads, 16 byte writes",run.stdout)
                print(run.stdout.splitlines()[0], "records", returned[24:40].hex())
            self.assertNotEqual(observed[0][1],observed[1][1])
