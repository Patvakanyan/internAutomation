"""Check hierarchy depth for shared children, unresolved references, and cycles."""

import unittest
from textwrap import dedent

from hierarchy import Hierarchy
from parser import Parser


class HierarchyDepthTests(unittest.TestCase):
	def test_shared_child_is_not_a_cycle(self) -> None:
		netlist = Parser(dedent("""\
			.SUBCKT top a b
			X1 a b left
			X2 a b right
			.ENDS
			.SUBCKT left a b
			X1 a b leaf
			.ENDS
			.SUBCKT right a b
			X1 a b leaf
			.ENDS
			.SUBCKT leaf a b
			.ENDS
			""")).parse_netlist()
		self.assertEqual(Hierarchy().get_depth(netlist, "top"), 2)

	def test_depth_uses_the_longest_path(self) -> None:
		netlist = Parser(dedent("""\
			.SUBCKT top a b
			X1 a b leaf
			X2 a b middle
			.ENDS
			.SUBCKT middle a b
			X1 a b leaf
			.ENDS
			.SUBCKT leaf a b
			.ENDS
			""")).parse_netlist()
		self.assertEqual(Hierarchy().get_depth(netlist, "ToP"), 2)

	def test_leaf_depth_is_zero(self) -> None:
		netlist = Parser(".SUBCKT leaf a b\n.ENDS").parse_netlist()
		self.assertEqual(Hierarchy().get_depth(netlist, "leaf"), 0)

	def test_unresolved_descendant_makes_depth_unknown(self) -> None:
		netlist = Parser(dedent("""\
			.SUBCKT top a b
			X1 a b child
			.ENDS
			.SUBCKT child a b
			X1 a b external
			.ENDS
			""")).parse_netlist()
		self.assertIsNone(Hierarchy().get_depth(netlist, "top"))

	def test_real_cycles_are_rejected(self) -> None:
		for child in ("top", "branch"):
			with self.subTest(child=child):
				netlist = Parser(dedent(f"""\
					.SUBCKT top a b
					X1 a b {child}
					.ENDS
					.SUBCKT branch a b
					X1 a b top
					.ENDS
					""")).parse_netlist()
				with self.assertRaisesRegex(ValueError, r"Cycle detected: TOP"):
					Hierarchy().get_depth(netlist, "top")


if __name__ == "__main__":
	unittest.main()
