"""Parse CDL subcircuits and their device definitions."""

from pathlib import Path

from models import Device, DeviceType, Netlist, Subcircuit


class Parser:
	"""Build subcircuits from a CDL file and report invalid line numbers."""

	def __init__(self, filename: str | Path) -> None:
		"""Store the CDL file path to open for each parse."""
		self.filename = Path(filename)

	def parse_parameters(self, tokens: list[str], line_number: int) -> dict[str, str]:
		"""Read KEY=value tokens, normalizing parameter names to uppercase."""
		parameters: dict[str, str] = {}

		for token in tokens:
			key, separator, value = token.partition("=")
			if not separator or not key or not value:
				raise ValueError(f"Line {line_number}: invalid parameter {token!r}")
			parameters[key.upper()] = value

		return parameters

	def parse_param_line(self, line: str, line_number: int) -> dict[str, str]:
		"""Parse a .PARAM line, normalizing parameter names to uppercase."""
		tokens = line.split()
		return self.parse_parameters(tokens[1:], line_number)

	def parse_mos(self, line: str, line_number: int) -> Device:
		"""Parse a MOS device with drain, gate, source, and bulk nodes."""
		tokens = line.split()
		if len(tokens) < 6 or any("=" in token for token in tokens[1:6]):
			raise ValueError(f"Line {line_number}: invalid MOS device definition")

		return Device(
			name=tokens[0],
			device_type=DeviceType.MOS,
			nodes=tokens[1:5],
			model=tokens[5],
			parameters=self.parse_parameters(tokens[6:], line_number),
		)

	def parse_res_cap_ind_diode(self, line: str, line_number: int) -> Device:
		"""Parse a resistor, capacitor, inductor, or diode with two nodes."""
		tokens = line.split()

		if len(tokens) < 4 or any("=" in token for token in tokens[1:4]):
			raise ValueError(f"Line {line_number}: invalid device definition")

		parameters = self.parse_parameters(tokens[4:], line_number)

		return Device(
			name=tokens[0],
			device_type=DeviceType.from_line(line, line_number),
			nodes=tokens[1:3],
			model=tokens[3],
			parameters=parameters,
		)

	def parse_instance(self, line: str, line_number: int) -> Device:
		"""Parse a subcircuit instance with a variable number of nodes."""
		tokens = line.split()
		if len(tokens) < 3:
			raise ValueError(f"Line {line_number}: invalid subcircuit instance definition")

		parameter_start = len(tokens)

		for token_index, token in enumerate(tokens[1:], start=1):
			if "=" in token:
				parameter_start = token_index
				break

		positional_tokens = tokens[1:parameter_start]
		if len(positional_tokens) < 2:
			raise ValueError(f"Line {line_number}: invalid subcircuit instance")

		return Device(
			name=tokens[0],
			device_type=DeviceType.SUBCIRCUIT,
			nodes=positional_tokens[:-1],
			model=positional_tokens[-1],
			parameters=self.parse_parameters(tokens[parameter_start:], line_number),
		)

	def parse_device(self, line: str, line_number: int) -> Device:
		"""Choose the parser that matches the device prefix."""
		device_type = DeviceType.from_line(line, line_number)

		if device_type == DeviceType.MOS:
			return self.parse_mos(line, line_number)

		if device_type == DeviceType.SUBCIRCUIT:
			return self.parse_instance(line, line_number)

		if device_type in {
			DeviceType.RESISTOR,
			DeviceType.CAPACITOR,
			DeviceType.INDUCTOR,
			DeviceType.DIODE,
		}:
			return self.parse_res_cap_ind_diode(line, line_number)

		raise ValueError(f"Line {line_number}: unknown device type {device_type}")

	def _parse_subcircuit_header(self, tokens: list[str], line_number: int) -> Subcircuit:
		"""Read ordered pins followed by local KEY=value parameter defaults."""
		if len(tokens) < 3:
			raise ValueError(f"Line {line_number}: invalid subcircuit definition")

		parameter_start = len(tokens)

		for token_index, token in enumerate(tokens[2:], start=2):
			if "=" in token:
				parameter_start = token_index
				break

		pins = tokens[2:parameter_start]
		if not pins:
			raise ValueError(f"Line {line_number}: invalid subcircuit definition")

		parameters = self.parse_parameters(tokens[parameter_start:], line_number)

		subcircuit = Subcircuit(
			name=tokens[1],
			pins=pins,
		)
		subcircuit.parameters.update(parameters)

		return subcircuit

	def _validate_subcircuit_end(self, tokens: list[str], subcircuit: Subcircuit, line_number: int) -> None:
		"""Check that an optional .ENDS name matches the open subcircuit."""
		if len(tokens) > 1 and tokens[1].upper() != subcircuit.name.upper():
			raise ValueError(f"Line {line_number}: .ENDS name {tokens[1]} does not match subcircuit {subcircuit.name}")

	def parse_subcircuits(self) -> dict[str, Subcircuit]:
		"""Collect subcircuits by uppercase key, preserving their original names."""
		return self.parse_netlist().subcircuits

	def parse_netlist(self) -> Netlist:
		"""Parse global parameters and subcircuits with their local parameters."""
		netlist = Netlist()
		subcircuits = netlist.subcircuits
		current_subcircuit: Subcircuit | None = None
		subcircuit_start_line = None

		with self.filename.open("r", encoding="utf-8") as file:
			for line_number, line in enumerate(file, start=1):
				line = line.strip()
				if not line or line.startswith("*"):
					continue

				tokens = line.split()
				directive = tokens[0].upper()
				if directive == ".SUBCKT":
					if current_subcircuit is not None:
						raise ValueError(
							f"Line {line_number}: missing .ENDS for subcircuit {current_subcircuit.name} before .SUBCKT"
						)

					new_subcircuit = self._parse_subcircuit_header(tokens, line_number)
					subcircuit_key = new_subcircuit.name.upper()
					if subcircuit_key in subcircuits:
						raise ValueError(f"Line {line_number}: duplicate subcircuit {new_subcircuit.name}")

					current_subcircuit = new_subcircuit
					subcircuit_start_line = line_number
					subcircuits[subcircuit_key] = new_subcircuit
					continue

				if directive == ".ENDS":
					if current_subcircuit is None:
						raise ValueError(f"Line {line_number}: .ENDS without .SUBCKT")

					self._validate_subcircuit_end(tokens, current_subcircuit, line_number)
					current_subcircuit = None
					subcircuit_start_line = None
					continue

				if directive == ".PARAM":
					parameters = self.parse_param_line(line, line_number)
					if current_subcircuit is None:
						netlist.parameters.update(parameters)
					else:
						current_subcircuit.parameters.update(parameters)
					continue

				if current_subcircuit is None or line.startswith("."):
					continue

				device = self.parse_device(line, line_number)
				device_key = device.name.upper()
				if device_key in current_subcircuit.devices:
						raise ValueError(f"Line {line_number}: duplicate device {device.name}")
				current_subcircuit.devices[device_key] = device

		if current_subcircuit is not None:
			raise ValueError(
				f"Line {subcircuit_start_line}: missing .ENDS for subcircuit {current_subcircuit.name} at end of input"
			)

		return netlist
