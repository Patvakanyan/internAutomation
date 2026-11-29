"""Data models for devices, subcircuits, and netlists."""

from enum import Enum


class DeviceType(Enum):
	"""Device categories identified by the first letter of an instance name."""

	MOS = "M"
	RESISTOR = "R"
	CAPACITOR = "C"
	INDUCTOR = "L"
	DIODE = "D"
	SUBCIRCUIT = "X"

	@classmethod
	def from_line(cls, line: str, line_number: int | None = None) -> "DeviceType":
		"""Find the device category from a nonempty netlist line."""
		line = line.strip()
		error_prefix = f"Line {line_number}: " if line_number is not None else ""
		if not line:
			raise ValueError(f"{error_prefix}Empty device line")

		prefix = line[0].upper()
		for device_type in cls:
			if device_type.value == prefix:
				return device_type

		raise ValueError(f"{error_prefix}Unknown device type: {prefix}")


class Device:
	"""A named device with ordered nodes, a model, and named parameters."""

	def __init__(
		self,
		name: str,
		device_type: DeviceType,
		nodes: list[str],
		model: str,
		parameters: dict[str, str],
	) -> None:
		"""Store the device's name, type, ordered nodes, model, and parameters."""
		self.name = name
		self.device_type = device_type
		self.nodes = nodes
		self.model = model
		self.parameters = parameters


class Subcircuit:
	"""A named group of devices with ordered pins and local parameters."""

	def __init__(self, name: str, pins: list[str]) -> None:
		"""Store the name and pins, and initialize empty devices and parameters."""
		self.name = name
		self.pins = pins
		self.devices: dict[str, Device] = {}
		self.parameters: dict[str, str] = {}


class Netlist:
	"""A collection of subcircuits and global parameters."""

	def __init__(self) -> None:
		"""Initialize empty subcircuit and global parameter mappings."""
		self.subcircuits: dict[str, Subcircuit] = {}
		self.parameters: dict[str, str] = {}
