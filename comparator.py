"""Compare parsed netlist devices and subcircuits."""

from typing import cast

from models import Device, DeviceType, Netlist, Subcircuit


class NetlistComparator:
	"""Report changed fields as (reference_value, current_value) pairs."""

	def __init__(self, reference_netlist: Netlist, current_netlist: Netlist) -> None:
		"""Store the reference and current netlists to compare."""
		self.reference_netlist = reference_netlist
		self.current_netlist = current_netlist

	def compare_parameters(
		self, reference_parameters: dict[str, str], current_parameters: dict[str, str]
	) -> dict[str, tuple[str | None, str | None]]:
		"""Find added, removed, or changed parameters by name."""
		differences: dict[str, tuple[str | None, str | None]] = {}

		all_parameter_names = reference_parameters.keys() | current_parameters.keys()

		for parameter_name in sorted(all_parameter_names):
			reference_value = reference_parameters.get(parameter_name)
			current_value = current_parameters.get(parameter_name)

			if reference_value != current_value:
				differences[parameter_name] = (
					reference_value,
					current_value,
				)

		return differences

	def compare_device(self, reference_device: Device, current_device: Device) -> dict[str, object]:
		"""Compare a device's type, ordered nodes, model, and parameters."""
		differences: dict[str, object] = {}

		if reference_device.device_type != current_device.device_type:
			differences["device_type"] = (
				reference_device.device_type,
				current_device.device_type,
			)

		if reference_device.nodes != current_device.nodes:
			differences["nodes"] = (
				reference_device.nodes.copy(),
				current_device.nodes.copy(),
			)

		models_match = reference_device.model == current_device.model
		if reference_device.device_type == current_device.device_type == DeviceType.SUBCIRCUIT:
			models_match = reference_device.model.upper() == current_device.model.upper()

		if not models_match:
			differences["model"] = (
				reference_device.model,
				current_device.model,
			)

		parameter_differences = self.compare_parameters(
			reference_device.parameters,
			current_device.parameters,
		)

		if parameter_differences:
			differences["parameters"] = parameter_differences

		return differences

	def compare_devices(
		self, reference_devices: dict[str, Device], current_devices: dict[str, Device]
	) -> dict[str, object]:
		"""Group device differences into added, removed, and changed entries."""
		reference_names = reference_devices.keys()
		current_names = current_devices.keys()
		common_names = reference_names & current_names
		changed_devices: dict[str, dict[str, object]] = {}

		for device_name in sorted(common_names):
			device_difference = self.compare_device(
				reference_devices[device_name],
				current_devices[device_name],
			)
			if device_difference:
				changed_devices[device_name] = device_difference

		return {
			"added": sorted(current_names - reference_names),
			"removed": sorted(reference_names - current_names),
			"changed": changed_devices,
		}

	def compare_subcircuit(self, reference_subcircuit: Subcircuit, current_subcircuit: Subcircuit) -> dict[str, object]:
		"""Compare a subcircuit's ordered pins, local parameters, and devices."""
		differences: dict[str, object] = {}

		if reference_subcircuit.pins != current_subcircuit.pins:
			differences["pins"] = (
				reference_subcircuit.pins.copy(),
				current_subcircuit.pins.copy(),
			)

		parameter_differences = self.compare_parameters(
			reference_subcircuit.parameters,
			current_subcircuit.parameters,
		)
		if parameter_differences:
			differences["parameters"] = parameter_differences

		device_differences = self.compare_devices(
			reference_subcircuit.devices,
			current_subcircuit.devices,
		)

		if any(device_differences.values()):
			differences["devices"] = device_differences

		return differences

	def compare_netlists(self) -> dict[str, object]:
		"""Compare the reference and current netlists supplied at initialization."""
		changes_subcircuits: dict[str, dict[str, object]] = {}
		parameter_differences = self.compare_parameters(
			self.reference_netlist.parameters,
			self.current_netlist.parameters,
		)
		reference_names = self.reference_netlist.subcircuits.keys()
		current_names = self.current_netlist.subcircuits.keys()
		common = reference_names & current_names
		for name in sorted(common):
			diff = self.compare_subcircuit(
				self.reference_netlist.subcircuits[name],
				self.current_netlist.subcircuits[name],
			)
			if diff:
				changes_subcircuits[name] = diff
		return {
			"parameters": parameter_differences,
			"subcircuits": {
				"added": sorted(current_names - reference_names),
				"removed": sorted(reference_names - current_names),
				"changed": changes_subcircuits,
			},
		}

	@staticmethod
	def print_depth(comparison: dict[str, object], index: int = 0) -> None:
		"""Print nested changes with sibling fields at the same indentation."""
		if not comparison:
			return
		prefix = "    " * index
		for name, obj in comparison.items():
			if isinstance(obj, list):
				names = cast(list[str], obj)
				out = ", ".join(names) if names else "none"
				print(f"{prefix}{name}: {out}")
			elif isinstance(obj, dict):
				changes = cast(dict[str, object], obj)
				print(f"{prefix}{name}:")

				if not changes:
					print(f"{prefix}    none")
				else:
					NetlistComparator.print_depth(changes, index + 1)
			elif isinstance(obj, tuple):
				old_value, new_value = cast(tuple[object, object], obj)
				old_value = "<missing>" if old_value is None else old_value
				new_value = "<missing>" if new_value is None else new_value
				print(f"{prefix}{name}: {old_value} -> {new_value}")

	@staticmethod
	def print_comparison(comparison: dict[str, object]) -> None:
		"""Print parameter and subcircuit changes in reference -> current order."""
		print("NETLIST COMPARISON")
		parameter_differences = cast(dict[str, object], comparison["parameters"])
		subcircuit_differences = cast(dict[str, object], comparison["subcircuits"])

		if not parameter_differences and not any(subcircuit_differences.values()):
			print("No differences found.")
			return

		NetlistComparator.print_depth(
			{
				"parameters": parameter_differences,
				"subcircuits": subcircuit_differences,
			}
		)
