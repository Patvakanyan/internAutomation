


from pathlib import Path
from parser import Parser

import models

if __name__ == "__main__":
	reference_text = Path("ref_netlist.cdl").read_text()
	netlist_text = Path("netlist.cdl").read_text()

	reference = Parser(reference_text).parse_subcircuits()
	netlist = Parser(netlist_text).parse_subcircuits()

	print("Reference subcircuits:", list(reference))
	print("Netlist subcircuits:", list(netlist))
