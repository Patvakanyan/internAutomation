from models import Netlist, DeviceType
from collections import deque


class Hierarchy:
	def get_children(
		self, netlist: Netlist, subcircuit_name: str
	) -> tuple[list[str], list[str]]:
		subcircuit = netlist.subcircuits[subcircuit_name.upper()]

		children: set[str] = set()
		unresolved: set[str] = set()
		for divce in subcircuit.devices.values():
			if divce.device_type != DeviceType.SUBCIRCUIT:
				continue
			child_name = divce.model.upper()
			if child_name in netlist.subcircuits:
				children.add(child_name)
			else:
				unresolved.add(child_name)
		return sorted(children), sorted(unresolved)

	def get_levels(
		self,
		netlist: Netlist,
		top_name: str,
	) -> dict[str, int]:
		top_name = top_name.upper()
		levels = {top_name: 0}
		queue = deque([top_name])
		while queue:
			current_name = queue.popleft()
			current_level = levels[current_name]
			children, _ = self.get_children(netlist, current_name)
			for child_name in children:
				if child_name in levels:
					continue
				levels[child_name] = current_level + 1
				queue.append(child_name)
		return levels

	def _get_depth(
		self, netlist: Netlist, subcircuit_name: str, cycle: set[str]
	) -> int | None:
		children, unresolved = self.get_children(netlist, subcircuit_name)
		subcircuit_name = subcircuit_name.upper()

		if subcircuit_name in cycle:
			raise ValueError(f"Cycle detected: {subcircuit_name}")
		cycle.add(subcircuit_name)
		try:
			if unresolved:
				return None
			if not children:
				return 0
			max_depth = 0
			for child_name in children:
				ret = self._get_depth(netlist, child_name, cycle)
				if ret is None:
					return None
				max_depth = max(max_depth, ret)
			return max_depth + 1
		finally:
			cycle.remove(subcircuit_name)

	def get_depth(self, netlist: Netlist, subcircuit_name: str) -> int | None:
		return self._get_depth(netlist, subcircuit_name, set())
