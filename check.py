"""Run a few netlist checks: python3 check.py. No extra packages needed."""

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast

from comparator import NetlistComparator
from hierarchy import Hierarchy
from models import Netlist
from parser import Parser


CASES = Path(__file__).resolve().parent / "testNetlists" / "cases"


def parse(filename: str) -> Netlist:
	"""Parse a CDL fixture relative to the test cases directory."""
	return Parser(CASES / filename).parse_netlist()


def check(name: str, actual: object, expected: object) -> None:
	"""Raise AssertionError on a mismatch; otherwise print the check's name."""
	if actual != expected:
		raise AssertionError(f"{name}\nExpected: {expected!r}\nActual:   {actual!r}")
	print(f"OK: {name}")


def main() -> None:
	"""Run the comparison, parameter, parser validation, and hierarchy checks."""
	no_changes: dict[str, object] = {"parameters": {}, "subcircuits": {"added": [], "removed": [], "changed": {}}}
	for prefix in ("comparison", "parameters"):
		reference = parse(f"{prefix}_reference.cdl")
		current = parse(f"{prefix}_equivalent.cdl")
		check(f"{prefix}: equivalent files", NetlistComparator(reference, current).compare_netlists(), no_changes)

	parameter_cases: list[
		tuple[
			str,
			dict[str, tuple[str | None, str | None]],
			dict[str, dict[str, object]],
		]
	] = [
		(
			"parameters",
			{
				"NEW_BIAS": (None, "0.9"),
				"OLD_BIAS": ("0.6", None),
				"RLOAD": ("1k", "2k"),
				"SUPPLY": ("1.2", "1.8"),
			},
			{},
		),
		(
			"scoped_parameters",
			{"BIAS": ("1", "2")},
			{
				"FIRST": {"parameters": {"NEW": (None, "2"), "OFFSET": ("0", "0.1"), "OLD": ("1", None)}},
			},
		),
		(
			"header_parameters",
			{},
			{
				"FIRST": {"parameters": {"GAIN": ("2", "3"), "NEW": (None, "2"), "OLD": ("1", None)}},
			},
		),
	]
	for prefix, global_changes, local_changes in parameter_cases:
		reference = parse(f"{prefix}_reference.cdl")
		current = parse(f"{prefix}_changed.cdl")
		check(
			prefix,
			NetlistComparator(reference, current).compare_netlists(),
			{
				"parameters": global_changes,
				"subcircuits": {"added": [], "removed": [], "changed": local_changes},
			},
		)

	comparison = NetlistComparator(
		parse("comparison_reference.cdl"), parse("comparison_changed.cdl")
	).compare_netlists()
	subcircuits = cast(dict[str, object], comparison["subcircuits"])
	changed_subcircuits = cast(dict[str, dict[str, object]], subcircuits["changed"])
	leaf_devices = cast(dict[str, object], changed_subcircuits["LEAF"]["devices"])
	changed_devices = cast(dict[str, dict[str, object]], leaf_devices["changed"])
	check("added subcircuits", subcircuits["added"], ["EXTRA"])
	check("removed subcircuits", subcircuits["removed"], ["LEGACY"])
	check(
		"device parameter change",
		changed_devices["R1"],
		{
			"parameters": {"R": ("1k", "2k")},
		},
	)

	netlist = parse("header_parameters_reference.cdl")
	check("global scope", netlist.parameters, {"GAIN": "10"})
	check("header pins", netlist.subcircuits["FIRST"].pins, ["a", "b"])
	check(
		"header and body parameters",
		netlist.subcircuits["FIRST"].parameters,
		{
			"GAIN": "2",
			"OLD": "1",
			"STABLE": "5",
			"OFFSET": "0",
		},
	)
	check("separate subcircuit scope", netlist.subcircuits["SECOND"].parameters, {"GAIN": "3"})
	check("instance parameters", netlist.subcircuits["SECOND"].devices["X1"].parameters, {"GAIN": "4"})
	with TemporaryDirectory() as directory:
		filename = Path(directory) / "cell.cdl"
		filename.write_text(".SUBCKT cell a gain=2\n.param gain=3\n.ENDS", encoding="utf-8")
		cell = Parser(filename).parse_subcircuits()["CELL"]
	check("body overrides header default", cell.parameters, {"GAIN": "3"})

	with TemporaryDirectory() as directory:
		filename = Path(directory) / "invalid_device.cdl"
		for device in (
			"M1 d g s b W=1u", "R1 a b R=1k", "C1 a b C=1p",
			"L1 a b L=1n", "D1 a b AREA=1",
			"M2 d g s W=1u L=0.18u", "R2 a R=1k TC=0",
		):
			filename.write_text(f".SUBCKT cell a b\n{device}\n.ENDS\n", encoding="utf-8")
			try:
				Parser(filename).parse_netlist()
			except ValueError as error:
				check(f"reject incomplete device: {device.split()[0]}", str(error).startswith("Line 2:"), True)
			else:
				raise AssertionError(f"Incomplete device was accepted: {device}")

	netlist = parse("hierarchy_shared.cdl")
	check("top subcircuits", Hierarchy.get_top_subcircuits(netlist), ["STANDALONE", "TOP"])
	check("hierarchy depth", Hierarchy.get_depth(netlist, "TOP"), 3)
	check("unresolved hierarchy", Hierarchy.get_depth(parse("hierarchy_unresolved.cdl"), "TOP"), None)
	try:
		Hierarchy.get_instance_levels(parse("hierarchy_cycle.cdl"), "TOP")
	except ValueError as error:
		check("hierarchy cycle", str(error).startswith("Cycle detected"), True)
	else:
		raise AssertionError("Hierarchy cycle was accepted")

	for path in sorted((CASES / "invalid").glob("*.cdl")):
		try:
			parse(f"invalid/{path.name}")
		except ValueError as error:
			check(f"reject {path.name}", str(error).startswith("Line "), True)
		else:
			raise AssertionError(f"Invalid file was accepted: {path.name}")

	print("\nAll checks passed.")


if __name__ == "__main__":
	try:
		main()
	except (AssertionError, OSError, ValueError) as error:
		raise SystemExit(f"FAIL: {error}")
