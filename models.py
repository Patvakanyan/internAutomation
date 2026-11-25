'''
Device model for representing electronic devices in the netlist.
'''
class Device:
	def __init__(self, name, device_type, nodes, model, parameters):
		self.name = name
		self.device_type = device_type
		self.nodes = nodes
		self.model = model
		self.parameters = parameters


class Subcircuit:
	def __init__(self, name, pins):
		self.name = name
		self.pins = pins
		self.devices = {}


class Netlist:
	def __init__(self):
		self.subcircuits = {}
