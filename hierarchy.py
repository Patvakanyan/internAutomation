from collections import deque

from models import DeviceType, Netlist


class Hierarchy:
	@staticmethod
	def get_top_subcircuits(netlist: Netlist) -> list[str]:
		"""Return sorted names of subcircuits that no subcircuit references."""
		all_subcircuits = set(netlist.subcircuits)
		referenced_subcircuits: set[str] = set()

		for subcircuit in netlist.subcircuits.values():
			for device in subcircuit.devices.values():
				if device.device_type != DeviceType.SUBCIRCUIT:
					continue
				child_name = device.model.upper()
				if child_name in netlist.subcircuits:
					referenced_subcircuits.add(child_name)

		return sorted(all_subcircuits - referenced_subcircuits)

	@staticmethod
	def get_children(netlist: Netlist, subcircuit_name: str) -> tuple[list[str], list[str]]:
		"""Return sorted lists of defined and unresolved child subcircuit names."""
		subcircuit = netlist.subcircuits[subcircuit_name.upper()]

		children: set[str] = set()
		unresolved: set[str] = set()
		for device in subcircuit.devices.values():
			if device.device_type != DeviceType.SUBCIRCUIT:
				continue
			child_name = device.model.upper()
			if child_name in netlist.subcircuits:
				children.add(child_name)
			else:
				unresolved.add(child_name)
		return sorted(children), sorted(unresolved)

	@staticmethod
	def get_instance_levels(netlist: Netlist, top_name: str) -> dict[str, int]:
		"""Map instance paths to levels from zero, raising ValueError on cycles."""
		top_name = top_name.upper()
		levels = {top_name: 0}
		queue = deque([(top_name, top_name, {top_name})])
		while queue:
			subcircuit_name, instance_path, ancestors = queue.popleft()
			subcircuit = netlist.subcircuits.get(subcircuit_name)
			if subcircuit is None:
				continue
			for device_name, device in subcircuit.devices.items():
				if device.device_type != DeviceType.SUBCIRCUIT:
					continue
				child_name = device.model.upper()
				child_path = f"{instance_path}/{device_name}"
				if child_name in ancestors:
					raise ValueError(f"Cycle detected at {child_path}: {child_name}")
				levels[child_path] = levels[instance_path] + 1
				if child_name not in netlist.subcircuits:
					continue
				queue.append((child_name, child_path, ancestors | {child_name}))
		return levels

	@staticmethod
	def _get_depth(netlist: Netlist, subcircuit_name: str, cycle: set[str]) -> int | None:
		"""Find maximum child depth while tracking ancestors to detect cycles.

		Return None for unresolved descendants and raise ValueError on cycles.
		"""
		children, unresolved = Hierarchy.get_children(netlist, subcircuit_name)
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
				ret = Hierarchy._get_depth(netlist, child_name, cycle)
				if ret is None:
					return None
				max_depth = max(max_depth, ret)
			return max_depth + 1
		finally:
			cycle.remove(subcircuit_name)

	@staticmethod
	def get_depth(netlist: Netlist, subcircuit_name: str) -> int | None:
		"""Return maximum nesting depth, or None for unresolved descendants.
		Leaf subcircuits have depth zero. Raise ValueError if a cycle is found.
		"""
		return Hierarchy._get_depth(netlist, subcircuit_name, set())

	@staticmethod
	def print_depths(netlist: Netlist) -> None:
		"""Print each subcircuit's depth, using Unknown for unresolved descendants."""
		print("Subcircuit depths:")
		for subcircuit_name in netlist.subcircuits:
			depth = Hierarchy.get_depth(netlist, subcircuit_name)
			if depth is None:
				print(f"    {subcircuit_name}: Unknown")
			else:
				print(f"    {subcircuit_name}: {depth}")

	@staticmethod
	def print_hierarchy(netlist: Netlist, top_name: str) -> None:
		"""Print instance paths, types, and levels, followed by all subcircuit depths."""
		levels = Hierarchy.get_instance_levels(netlist, top_name)
		instance_types = {top_name.upper(): top_name.upper()}

		print("Hierarchy:")
		for path, level in levels.items():
			subcircuit_name = instance_types[path]
			subcircuit = netlist.subcircuits.get(subcircuit_name)
			type_name = subcircuit_name if subcircuit is not None else "Unknown"
			print(f"    {path} : type={type_name}, level={level}")
			if subcircuit is None:
				continue
			for device_name, device in subcircuit.devices.items():
				if device.device_type == DeviceType.SUBCIRCUIT:
					instance_types[f"{path}/{device_name}"] = device.model.upper()
		Hierarchy.print_depths(netlist)
