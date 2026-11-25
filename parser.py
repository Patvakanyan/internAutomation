"""
MP_alder02   -> имя устройства
M			-> MOS transistor

n02		  -> drain
n01		  -> gate
rail_high	-> source
rail_high	-> bulk

pfet_fable   -> model

W=0.8u
L=0.04u
M=1		  -> parameters
MP_alder02 n02 n01 rail_high rail_high pfet_fable W=0.8u L=0.04u M=1
"""

from enum import Enum

from models import Device, Subcircuit


class DeviceType(Enum):
	MOS = "M"
	RESISTOR = "R"
	CAPACITOR = "C"
	INDUCTOR = "L"
	DIODE = "D"
	SUBCIRCUIT = "X"

	@classmethod
	def from_line(cls, line):
		line = line.strip()
		if not line:
			raise ValueError("Empty device line")
		first_char = line[0].upper()
		for device_type in cls:
			if device_type.value == first_char:
				return device_type
		raise ValueError(f"Unknown device type: {first_char}")


class Parser:
	def __init__(self, data) -> None:
		self.data = data

	def parse_parameters(self, tokens: list[str], line_number: int) -> dict:
		parameters = {}

		for token in tokens:
			key, separator, value = token.partition("=")
			if not separator or not key or not value:
				raise ValueError(f"Line {line_number}: invalid parameter {token!r}")
			parameters[key.upper()] = value
		return parameters

	def parse_mos(self, line: str, line_number: int) -> Device:
		parts = line.split()
		if len(parts) < 6:
			raise ValueError(f"Line {line_number}: invalid MOS device definition")
		name = parts[0]
		nodes = parts[1:5]

		model = parts[5]
		parameters = self.parse_parameters(parts[6:], line_number)
		return Device(name, DeviceType.MOS, nodes, model, parameters)

	def parse_res_cap_ind_diode(self, line: str, line_number: int) -> Device:
		parts = line.split()

		if len(parts) < 4:
			raise ValueError(f"Line {line_number}: invalid device definition")
		name = parts[0]
		nodes = parts[1:3]
		model = parts[3]
		parameters = self.parse_parameters(parts[4:], line_number)

		return Device(name, DeviceType.from_line(line), nodes, model, parameters)

	def parse_instance(self, line: str, line_number: int) -> Device:
		parts = line.split()
		if len(parts) < 3:
			raise ValueError(
				f"Line {line_number}: invalid subcircuit instance definition"
			)

		name = parts[0]
		parameter_start = len(parts)

		for i in range(1, len(parts)):
			if "=" in parts[i]:
				parameter_start = i
				break
		positional = parts[1:parameter_start]
		if len(positional) < 2:
			raise ValueError(f"Line {line_number}: invalid subcircuit instance")
		nodes = positional[:-1]
		model = positional[-1]
		parameters = self.parse_parameters(parts[parameter_start:], line_number)

		return Device(name, DeviceType.SUBCIRCUIT, nodes, model, parameters)

	def parse_device(self, line: str, line_number: int) -> Device:
		device_type = DeviceType.from_line(line)
		if device_type == DeviceType.MOS:
			return self.parse_mos(line, line_number)
		elif device_type in {
			DeviceType.RESISTOR,
			DeviceType.CAPACITOR,
			DeviceType.INDUCTOR,
			DeviceType.DIODE,
		}:
			return self.parse_res_cap_ind_diode(line, line_number)
		elif device_type == DeviceType.SUBCIRCUIT:
			return self.parse_instance(line, line_number)
		raise ValueError(f"Line {line_number}: unknown device type {device_type}")

	def parse_subcircuits(self) -> dict[str, Subcircuit]:
		subcircuits = {}
		current_subcircuit = None
		subcircuit_start_line = None
		for line_number, line in enumerate(self.data.splitlines(), start=1):
			line = line.strip()
			if not line or line.startswith("*"):
				continue
			parts = line.split()
			if parts[0].upper() == ".SUBCKT":
				if current_subcircuit is not None:
					raise ValueError(
						f"Line {line_number}: missing .ENDS for subcircuit "
						f"{current_subcircuit.name} before .SUBCKT"
					)
				if len(parts) < 3:
					raise ValueError(
						f"Line {line_number}: invalid subcircuit definition"
					)

				name = parts[1]
				pins = parts[2:]
				if name in subcircuits:
					raise ValueError(f"Line {line_number}: duplicate subcircuit {name}")
				current_subcircuit = Subcircuit(name, pins)
				subcircuit_start_line = line_number
				subcircuits[name] = current_subcircuit
			elif parts[0].upper() == ".ENDS":
				if current_subcircuit is None:
					raise ValueError(f"Line {line_number}: .ENDS without .SUBCKT")
				if (
					len(parts) > 1
					and parts[1].upper() != current_subcircuit.name.upper()
				):
					raise ValueError(
						f"Line {line_number}: .ENDS name {parts[1]} does not match "
						f"subcircuit {current_subcircuit.name}"
					)
				current_subcircuit = None
				subcircuit_start_line = None
			elif current_subcircuit is not None and not line.startswith("."):
				device = self.parse_device(line, line_number)
				device_key = device.name.upper()
				if device_key in current_subcircuit.devices:
					raise ValueError(
						f"Line {line_number}: duplicate device {device.name}"
					)
				current_subcircuit.devices[device_key] = device
		if current_subcircuit is not None:
			raise ValueError(
				f"Line {subcircuit_start_line}: missing .ENDS for subcircuit "
				f"{current_subcircuit.name} at end of input"
			)
		return subcircuits

