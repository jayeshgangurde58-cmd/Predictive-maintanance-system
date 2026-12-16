from .motor_engine import MotorEngine
from .pump_engine import PumpEngine
from .compressor_engine import CompressorEngine
from .gearbox_engine import GearboxEngine
from .cnc_engine import CNCEngine
from .base_engine import BaseEngine
from .unknown_engine import UnknownMachineEngine, build_unknown_machine_profile
import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_DIR = os.path.dirname(BASE_DIR)
CATALOG_FILE = os.path.join(ROOT_DIR, 'equipment_data', 'catalog', 'machines.json')


def get_engine(machine_id, allow_unknown=True):
    try:
        with open(CATALOG_FILE, 'r', encoding='utf-8') as f:
            catalog = json.load(f)
        machines = {m['id']: m for m in catalog['machines']}
    except Exception:
        return UnknownMachineEngine(machine_id) if allow_unknown else None

    exact_match = machine_id in machines
    machine = dict(machines[machine_id]) if exact_match else None

    if not machine:
        alias_map = {
            'pump': 'centrifugal_pump',
            'motor': 'induction_motor',
            'cnc': 'cnc_milling',
            'compressor': 'screw_compressor',
            'gearbox': 'industrial_gearbox',
            'turbine': 'steam_turbine',
            'boiler': 'industrial_boiler',
            'generator': 'generator'
        }
        prefix = str(machine_id).split('-')[0].lower()
        target_fam = alias_map.get(prefix)
        if target_fam:
            for m in machines.values():
                if m.get('family') == target_fam or m.get('type') == target_fam:
                    machine = dict(m)
                    machine['_family_fallback'] = True
                    machine['_requested_id'] = machine_id
                    break
        if not machine:
            for m in machines.values():
                if str(machine_id) in m['id']:
                    machine = dict(m)
                    machine['_family_fallback'] = True
                    machine['_requested_id'] = machine_id
                    break

    if not machine:
        return UnknownMachineEngine(machine_id) if allow_unknown else None

    mtype = machine['type']
    if mtype in ['induction_motor', 'generator']:
        return MotorEngine(machine)
    elif mtype in ['centrifugal_pump', 'steam_turbine', 'industrial_boiler']:
        return PumpEngine(machine)
    elif mtype in ['air_compressor', 'screw_compressor']:
        return CompressorEngine(machine)
    elif mtype in ['industrial_gearbox']:
        return GearboxEngine(machine)
    elif mtype in ['cnc_machining_center', 'cnc_milling']:
        return CNCEngine(machine)

    return BaseEngine(machine)
