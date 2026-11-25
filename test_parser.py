from pathlib import Path
import subprocess
import sys
import unittest

from parser import DeviceType, Parser


PROJECT_DIR = Path(__file__).resolve().parent


class ParserTests(unittest.TestCase):
	def test_main_prints_all_example_devices(self):
		result = subprocess.run(
			[sys.executable, str(PROJECT_DIR / "main.py")],
			capture_output=True,
			text=True,
			check=True,
			timeout=5,
		)
		lines = result.stdout.splitlines()
		self.assertEqual(
			lines[0],
			"Subcircuit Name: fable_grove, Pins: ['a', 'z', 'rail_high', 'rail_low']",
		)
		device_lines = lines[1:]
		self.assertEqual(len(device_lines), 20)
		self.assertTrue(all(line.startswith("Device Name: ") for line in device_lines))
		self.assertIn("Device Name: MP_alder01,", device_lines[0])
		self.assertIn("Device Name: MN_alder10,", device_lines[-1])
		self.assertEqual(result.stderr, "")

	def test_project_netlists_keep_devices_in_their_subcircuits(self):
		for filename, top_count in (("netlist.cdl", 16), ("ref_netlist.cdl", 18)):
			with self.subTest(filename=filename):
				data = (PROJECT_DIR / filename).read_text()
				subcircuits = Parser(data).parse_subcircuits()
				self.assertEqual(
					{name: len(subcircuit.devices) for name, subcircuit in subcircuits.items()},
					{"fable_grove": 20, "fable_harbor": 30, "fable_top": top_count},
				)
				grove = subcircuits["fable_grove"]
				self.assertEqual(grove.pins, ["a", "z", "rail_high", "rail_low"])
				mos = grove.devices["MP_ALDER01"]
				self.assertEqual(mos.device_type, DeviceType.MOS)
				self.assertEqual(mos.nodes, ["n01", "a", "rail_high", "rail_high"])
				self.assertEqual(mos.model, "pfet_fable")
				self.assertEqual(mos.parameters, {"W": "0.8u", "L": "0.04u", "M": "1"})
				instance = subcircuits["fable_top"].devices["XR_CANVAS"]
				self.assertEqual(instance.device_type, DeviceType.SUBCIRCUIT)
				self.assertEqual(instance.parameters["$SUB"], "rail_low")

	def test_ends_closes_the_current_subcircuit(self):
		data = """.subckt first a b
* A comment inside the subcircuit
.param scale=1
R1 a b resistor R=1k
.ends FIRST
R_outside a b resistor R=2k
.SUBCKT second c d
R1 c d resistor R=3k
.ENDS
"""
		subcircuits = Parser(data).parse_subcircuits()
		self.assertEqual(set(subcircuits["first"].devices), {"R1"})
		self.assertEqual(set(subcircuits["second"].devices), {"R1"})
		self.assertEqual(subcircuits["first"].devices["R1"].parameters["R"], "1k")
		self.assertEqual(subcircuits["second"].devices["R1"].nodes, ["c", "d"])

	def test_new_subcircuit_requires_previous_ends(self):
		data = ".SUBCKT first a b\nR1 a b resistor R=1k\n.SUBCKT second c d\n.ENDS"
		with self.assertRaisesRegex(ValueError, r"Line 3: .*\.ENDS.*first"):
			Parser(data).parse_subcircuits()

	def test_subcircuit_requires_ends_at_eof(self):
		for suffix in ("", "\n", "\n* trailing comment\n"):
			with self.subTest(suffix=suffix):
				data = "\n.SUBCKT first a b\nR1 a b resistor R=1k" + suffix
				with self.assertRaisesRegex(ValueError, r"Line 2: .*\.ENDS.*first"):
					Parser(data).parse_subcircuits()

	def test_named_ends_must_match_subcircuit(self):
		data = ".SUBCKT first a b\nR1 a b resistor R=1k\n.ENDS other"
		with self.assertRaisesRegex(ValueError, r"Line 3: .*other.*first"):
			Parser(data).parse_subcircuits()


if __name__ == "__main__":
	unittest.main()
