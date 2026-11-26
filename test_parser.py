"""Check example netlists, subcircuit boundaries, and command output."""

import subprocess
import sys
import unittest
from pathlib import Path
from textwrap import dedent

from comparator import NetlistComparator
from models import DeviceType
from parser import Parser

PROJECT_DIR = Path(__file__).resolve().parent


class ParserTests(unittest.TestCase):
	def test_main_prints_tab_indented_comparison(self) -> None:
		result = subprocess.run(
			[sys.executable, str(PROJECT_DIR / "main.py")],
			cwd=PROJECT_DIR.parent,
			capture_output=True,
			text=True,
			check=True,
			timeout=5,
		)
		self.assertTrue(result.stdout.startswith("added: None\nremoved: None\nchanged:\n"))
		for name in ("fable_grove", "fable_harbor", "fable_top"):
			self.assertIn(f"\t{name.upper()}:\n", result.stdout)
		self.assertIn("\t" * 4 + "MP_ALDER02:\n", result.stdout)
		self.assertIn("\t" * 6 + "M: 1 -> 2\n", result.stdout)
		self.assertIn("\t" * 3 + "removed: L_ASPEN, MP_THISTLE\n", result.stdout)
		self.assertEqual(result.stderr, "")

	def test_project_netlists_keep_devices_in_their_subcircuits(self) -> None:
		for filename, top_device_count in (
			("netlist.cdl", 16),
			("ref_netlist.cdl", 18),
		):
			with self.subTest(filename=filename):
				data = (PROJECT_DIR / filename).read_text()
				subcircuits = Parser(data).parse_subcircuits()
				actual_device_counts = {
					name: len(subcircuit.devices)
					for name, subcircuit in subcircuits.items()
				}
				expected_device_counts = {
					"FABLE_GROVE": 20,
					"FABLE_HARBOR": 30,
					"FABLE_TOP": top_device_count,
				}
				self.assertEqual(actual_device_counts, expected_device_counts)

				grove = subcircuits["FABLE_GROVE"]
				self.assertEqual(grove.pins, ["a", "z", "rail_high", "rail_low"])

				mos = grove.devices["MP_ALDER01"]
				self.assertEqual(mos.device_type, DeviceType.MOS)
				self.assertEqual(
					mos.nodes,
					["n01", "a", "rail_high", "rail_high"],
				)
				self.assertEqual(mos.model, "pfet_fable")
				self.assertEqual(
					mos.parameters,
					{"W": "0.8u", "L": "0.04u", "M": "1"},
				)

				instance = subcircuits["FABLE_TOP"].devices["XR_CANVAS"]
				self.assertEqual(instance.device_type, DeviceType.SUBCIRCUIT)
				self.assertEqual(instance.parameters["$SUB"], "rail_low")

	def test_ends_closes_the_current_subcircuit(self) -> None:
		data = dedent("""\
			.subckt first a b
			* A comment inside the subcircuit
			.param scale=1
			R1 a b resistor R=1k
			.ends FIRST
			R_outside a b resistor R=2k
			.SUBCKT second c d
			R1 c d resistor R=3k
			.ENDS
			""")
		subcircuits = Parser(data).parse_subcircuits()
		self.assertEqual(set(subcircuits["FIRST"].devices), {"R1"})
		self.assertEqual(set(subcircuits["SECOND"].devices), {"R1"})
		self.assertEqual(
			subcircuits["FIRST"].devices["R1"].parameters["R"],
			"1k",
		)
		self.assertEqual(subcircuits["SECOND"].devices["R1"].nodes, ["c", "d"])

	def test_subcircuit_names_and_references_ignore_case(self) -> None:
		text = ".SUBCKT cell a b\nR1 a b resistor R=1k\n.ENDS cell\n.SUBCKT top a b\nX1 a b cell\n.ENDS top"
		reference = Parser(text).parse_netlist()
		current = Parser(text.replace("cell", "CELL").replace("top", "TOP")).parse_netlist()
		self.assertEqual(reference.subcircuits["CELL"].name, "cell")
		self.assertEqual(
			NetlistComparator().compare_netlists(reference, current),
			{"added": [], "removed": [], "changed": {}},
		)

	def test_duplicate_subcircuit_names_ignore_case(self) -> None:
		text = ".SUBCKT cell a b\n.ENDS\n.SUBCKT CELL a b\n.ENDS"
		with self.assertRaisesRegex(ValueError, r"^Line 3: duplicate subcircuit CELL$"):
			Parser(text).parse_netlist()

	def test_device_type_errors_include_line_numbers(self) -> None:
		text = "* comment\n.SUBCKT cell a b\nZ1 a b model\n.ENDS"
		with self.assertRaisesRegex(ValueError, r"^Line 3: Unknown device type: Z$"):
			Parser(text).parse_netlist()
		with self.assertRaisesRegex(ValueError, r"^Line 7: Empty device line$"):
			Parser("").parse_device("", 7)
		with self.assertRaisesRegex(ValueError, r"^Line 9: Unknown device type: Z$"):
			Parser("").parse_res_cap_ind_diode("Z1 a b model", 9)

	def test_new_subcircuit_requires_previous_ends(self) -> None:
		data = dedent("""\
			.SUBCKT first a b
			R1 a b resistor R=1k
			.SUBCKT second c d
			.ENDS
			""")
		with self.assertRaisesRegex(ValueError, r"Line 3: .*\.ENDS.*first"):
			Parser(data).parse_subcircuits()

	def test_subcircuit_requires_ends_at_eof(self) -> None:
		data = "\n.SUBCKT first a b\nR1 a b resistor R=1k"

		for suffix in ("", "\n", "\n* trailing comment\n"):
			with self.subTest(suffix=suffix):
				with self.assertRaisesRegex(ValueError, r"Line 2: .*\.ENDS.*first"):
					Parser(data + suffix).parse_subcircuits()

	def test_named_ends_must_match_subcircuit(self) -> None:
		data = dedent("""\
			.SUBCKT first a b
			R1 a b resistor R=1k
			.ENDS other
			""")
		with self.assertRaisesRegex(ValueError, r"Line 3: .*other.*first"):
			Parser(data).parse_subcircuits()


if __name__ == "__main__":
	unittest.main()
