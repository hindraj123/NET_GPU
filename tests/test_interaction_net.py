import unittest

from interaction_net import (
    Delta, Epsilon, Gamma, Net, Port, RuleBook, Symbol,
    lafont_rules, plan_batch, reduce_sequential, rewrite,
)


def pair(net, left, right):
    a, b = net.agent(left), net.agent(right)
    net.connect(a.principal, b.principal)
    return a, b


def expose(net, agent, prefix):
    ends = []
    for port in agent.auxiliary:
        end = net.interface(f"{prefix}{port.index}")
        net.connect(port, end)
        ends.append(end)
    return ends


def snapshot(net):
    return net.agents, dict(net.wires), dict(net.boundary), net.loops


class GraphTests(unittest.TestCase):
    def test_ports_and_ownership(self):
        net = Net()
        a, b = pair(net, Symbol("ternary", 3), Epsilon)
        self.assertNotEqual(a.id, b.id)
        self.assertEqual([p.index for p in a.auxiliary], [1, 2, 3])
        with self.assertRaises(ValueError):
            Port(a, 4)
        with self.assertRaises(ValueError):
            Symbol("invalid", -1)
        with self.assertRaises(ValueError):
            net.connect(a.auxiliary[0], a.auxiliary[0])
        ends = expose(net, a, "out")
        with self.assertRaises(ValueError):
            net.interface("out1")
        with self.assertRaises(ValueError):
            net.connect(a.principal, ends[0])
        with self.assertRaises(ValueError):
            net.connect(ends[0], Net().interface("out1"))
        net.verify()
        for p, q in net.wires.items():
            self.assertEqual(net.wires[q], p)
        self.assertEqual(net.active_pairs(), [(a, b)])

    def test_integrity_and_nonprincipal_connections(self):
        net = Net()
        a = net.agent(Gamma)
        net.connect(a.principal, a.auxiliary[0])
        with self.assertRaises(ValueError):
            net.verify()
        end = net.interface("end")
        net.connect(end, a.auxiliary[1])
        net.verify()
        self.assertEqual(net.active_pairs(), [])
        # Simulate storage corruption to exercise the independent verifier.
        net._wires[end] = a.principal
        with self.assertRaises(ValueError):
            net.verify()


class ReductionTests(unittest.TestCase):
    def setUp(self):
        self.rules = lafont_rules()

    def test_annihilation_ordered_boundary(self):
        for symbol, order in ((Gamma, (1, 0)), (Delta, (0, 1)), (Epsilon, ())):
            with self.subTest(symbol=symbol):
                net = Net()
                a, b = pair(net, symbol, symbol)
                left, right = expose(net, a, "a"), expose(net, b, "b")
                rewrite(net, (b, a), self.rules)
                net.verify()
                self.assertFalse(net.agents)
                self.assertEqual(net.loops, 0)
                self.assertEqual([net.wires[x] for x in left], [right[i] for i in order])

    def test_erasure_both_orientations(self):
        for symbol in (Gamma, Delta):
            for reverse in (True, False):
                net = Net()
                a, b = pair(net, symbol, Epsilon)
                ends = expose(net, a, "x")
                rewrite(net, (b, a) if reverse else (a, b), self.rules)
                net.verify()
                self.assertEqual(len(net.agents), 2)
                self.assertEqual(set(net.wires[e] for e in ends),
                                 {agent.principal for agent in net.agents})
                self.assertTrue(all(agent.symbol == Epsilon for agent in net.agents))

    def test_commutation_all_ports(self):
        net = Net()
        d, g = pair(net, Delta, Gamma)
        ds, gs = expose(net, d, "d"), expose(net, g, "g")
        rewrite(net, (d, g), self.rules)
        net.verify()
        self.assertEqual(len(net.agents), 4)
        self.assertTrue(net.agents.isdisjoint((d, g)))
        for i, old_g in enumerate(gs):
            dp = net.wires[old_g]
            self.assertEqual((dp.index, dp.agent.symbol), (0, Delta))
            for j, old_d in enumerate(ds):
                gp = net.wires[old_d]
                self.assertEqual((gp.index, gp.agent.symbol), (0, Gamma))
                self.assertEqual(net.wires[dp.agent.auxiliary[j]], gp.agent.auxiliary[i])

    def test_internal_paths_and_unrelated_wires(self):
        net = Net()
        a, b = pair(net, Delta, Delta)
        x, y = net.interface("x"), net.interface("y")
        net.connect(x, a.auxiliary[0])
        net.connect(b.auxiliary[0], b.auxiliary[1])
        net.connect(a.auxiliary[1], y)
        u, v = net.interface("u"), net.interface("v")
        net.connect(u, v)
        rewrite(net, (a, b), self.rules)
        net.verify()
        self.assertEqual(net.wires[x], y)
        self.assertEqual(net.wires[u], v)
        self.assertEqual(net.loops, 0)

    def test_all_closed_binary_auxiliary_matchings(self):
        # Independent oracle: union of identical perfect matchings gives
        # two cycles; distinct matchings on four endpoints give one cycle.
        matchings = (((0, 1), (2, 3)), ((0, 2), (1, 3)), ((0, 3), (1, 2)))
        for symbol, rhs in ((Delta, matchings[1]), (Gamma, matchings[2])):
            for wiring in matchings:
                net = Net()
                net.add_loop()
                a, b = pair(net, symbol, symbol)
                ports = a.auxiliary + b.auxiliary
                for i, j in wiring:
                    net.connect(ports[i], ports[j])
                rewrite(net, (a, b), self.rules)
                net.verify()
                self.assertFalse(net.wires)
                self.assertEqual(net.loops, 1 + (2 if wiring == rhs else 1))

    def test_custom_rule_stale_pair_and_unknown_pair(self):
        net = Net()
        unary = Symbol("Unary", 1)
        a, b = pair(net, unary, unary)
        ends = expose(net, a, "a") + expose(net, b, "b")
        book = RuleBook()
        self.assertEqual(plan_batch(net, book), [])
        self.assertEqual(reduce_sequential(net, book, max_steps=0), 0)
        with self.assertRaises(ValueError):
            rewrite(net, (a, b), book)

        def join(rhs, left, right):
            rhs.connect(left[0], right[0])

        book.register(unary, unary, join)
        rewrite(net, (a, b), book)
        before = snapshot(net)
        with self.assertRaises(ValueError):
            rewrite(net, (a, b), book)
        self.assertEqual(snapshot(net), before)
        self.assertEqual(net.wires[ends[0]], ends[1])

    def test_failed_rule_is_atomic(self):
        def invalid(rhs, left, right):
            rhs.agent(Epsilon)

        def extra_boundary(rhs, left, right):
            rhs.connect(rhs.interface("extra"), rhs.interface("also extra"))

        def raises(rhs, left, right):
            raise ValueError("builder failed")

        for build in (invalid, extra_boundary, raises):
            net, book = Net(), RuleBook()
            active = pair(net, Epsilon, Epsilon)
            book.register(Epsilon, Epsilon, build)
            before = snapshot(net)
            with self.assertRaises(ValueError):
                rewrite(net, active, book)
            self.assertEqual(snapshot(net), before)
            net.verify()
        book = RuleBook()
        book.register(Gamma, Delta, raises)
        with self.assertRaises(ValueError):
            book.register(Delta, Gamma, raises)

    def test_sequential_discovers_new_pairs_and_enforces_budget(self):
        net = Net()
        a, b = pair(net, Gamma, Epsilon)
        for port in a.auxiliary:
            net.connect(port, net.agent(Epsilon).principal)
        with self.assertRaisesRegex(RuntimeError, "limit"):
            reduce_sequential(net, self.rules, max_steps=1)
        self.assertEqual(len(net.active_pairs()), 2)
        self.assertEqual(reduce_sequential(net, self.rules, max_steps=2), 2)
        self.assertFalse(net.agents)
        self.assertEqual(reduce_sequential(net, self.rules, max_steps=0), 0)

    def test_conflicting_batch_and_commuting_orders(self):
        def scenario(reverse):
            net = Net()
            p = pair(net, Delta, Delta)
            q = pair(net, Gamma, Gamma)
            independent = pair(net, Epsilon, Epsilon)
            net.connect(p[0].auxiliary[0], q[0].auxiliary[0])
            for idx, agent in enumerate((*p, *q)):
                for port in agent.auxiliary:
                    if port not in net.wires:
                        net.connect(port, net.interface(f"{idx}.{port.index}"))
            batch = plan_batch(net, self.rules)
            self.assertEqual(batch, [p, independent])
            for active in reversed(batch) if reverse else batch:
                rewrite(net, active, self.rules)
            self.assertEqual(plan_batch(net, self.rules), [q])
            rewrite(net, q, self.rules)
            net.verify()
            return {name: net.wires[end].name for name, end in net.boundary.items()}
        self.assertEqual(scenario(True), scenario(False))

    def test_commutation_followed_by_erasure_to_empty_net(self):
        def run(batched):
            net = Net()
            agents = pair(net, Gamma, Delta)
            for agent in agents:
                for port in agent.auxiliary:
                    net.connect(port, net.agent(Epsilon).principal)
            if batched:
                steps = 0
                while batch := plan_batch(net, self.rules):
                    for active in reversed(batch):
                        rewrite(net, active, self.rules)
                        steps += 1
                        self.assertLessEqual(steps, 9)
            else:
                steps = reduce_sequential(net, self.rules, max_steps=9)
            net.verify()
            self.assertEqual((steps, len(net.agents), net.loops), (9, 0, 0))
        run(False)
        run(True)
