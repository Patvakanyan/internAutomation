"""Print netlist differences with tab-indented sections."""

from pathlib import Path

from comparator import NetlistComparator
from parser import Parser


def print_comparison(comparison: dict, indent: int = 0) -> None:
	"""Print nested changes, showing changed values as reference -> current."""
	prefix = "\t" * indent

	for name, value in comparison.items():
		if isinstance(value, dict):
			print(f"{prefix}{name}:")
			if value:
				print_comparison(value, indent + 1)
			else:
				print(f"{prefix}\tNone")
		elif isinstance(value, list):
			names = ", ".join(value) if value else "None"
			print(f"{prefix}{name}: {names}")
		elif isinstance(value, tuple):
			reference_value, current_value = value
			print(f"{prefix}{name}: {reference_value} -> {current_value}")
		else:
			print(f"{prefix}{name}: {value}")


def main() -> None:
	"""Load both example files from the project's directory."""
	project_directory = Path(__file__).resolve().parent
	reference_text = (project_directory / "ref_netlist.cdl").read_text()
	netlist_text = (project_directory / "netlist.cdl").read_text()

	reference = Parser(reference_text).parse_netlist()
	current = Parser(netlist_text).parse_netlist()

	comparator = NetlistComparator()
	comparison = comparator.compare_netlists(reference, current)

	print_comparison(comparison)


if __name__ == "__main__":
	main()
