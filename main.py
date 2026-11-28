"""Print netlist differences and hierarchy levels."""

from pathlib import Path
import sys

from comparator import NetlistComparator
from hierarchy import Hierarchy
from parser import Parser


def main() -> None:
	argv = sys.argv

	if len(argv) != 3:
		print(f"Usage: python {argv[0]} <reference_file> <netlist_file>")
		sys.exit(1)

	reference_file = argv[1]
	netlist_file = argv[2]

	reference_text = Path(reference_file).read_text(encoding="utf-8")
	netlist_text = Path(netlist_file).read_text(encoding="utf-8")

	reference_parser = Parser(reference_text)
	current_parser = Parser(netlist_text)

	reference_netlist = reference_parser.parse_netlist()
	current_netlist = current_parser.parse_netlist()

	comparator = NetlistComparator(
		reference_netlist,
		current_netlist,
	)

	comparison = comparator.compare_netlists()
	comparator.print_comparison(comparison)

	print("\nREFERENCE HIERARCHY")
	for top_name in Hierarchy.get_top_subcircuits(reference_netlist):
		Hierarchy.print_hierarchy(reference_netlist, top_name)

	print("\nCURRENT HIERARCHY")
	for top_name in Hierarchy.get_top_subcircuits(current_netlist):
		Hierarchy.print_hierarchy(current_netlist, top_name)


if __name__ == "__main__":
	main()
