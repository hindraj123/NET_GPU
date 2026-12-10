import unittest
from interaction_net import Gamma, Epsilon
from test_inet_compiler import fixture
from performance.layout import choose_layout
from xdsl.utils.exceptions import VerifyException


class Legality(unittest.TestCase):
    def test_conflicting_records(self):
        net,pairs=fixture(2)
        with self.assertRaises((VerifyException,ValueError)):
            choose_layout(net,[pairs[0],pairs[0]],"soa",lambda _: (1,1))

    def test_unsupported_rule(self):
        net,pairs=fixture(1,symbols=(Gamma,Epsilon))
        with self.assertRaises((VerifyException,ValueError)):
            choose_layout(net,pairs,"soa",lambda _: (1,1))


if __name__=="__main__":
    unittest.main()
