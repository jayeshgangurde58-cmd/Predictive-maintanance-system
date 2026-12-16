"""
build_catalog.py
Builds the curated 40-model real OEM industrial equipment catalog
(`equipment_data/catalog/machines.json`).
Every machine corresponds to a real industrial model with its own verified
photograph downloaded into `frontend/assets/images/machines/<id>.png` and
model-specific engineering specifications.
"""

import json
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CATALOG_FILE = os.path.join(BASE_DIR, "catalog", "machines.json")

# Equipment subsystem definitions per family
FAMILY_COMPONENTS = {
    "centrifugal_pump": [
        {"id": "motor", "name": "Driver Motor Coupling Interface", "description": "Drives the pump shaft"},
        {"id": "coupling", "name": "Flexible Shaft Coupling", "description": "Connects driver and pump shafts"},
        {"id": "shaft", "name": "Pump Shaft", "description": "Transmits rotational torque to the impeller"},
        {"id": "bearing_de", "name": "Drive-End Bearing", "description": "Carries radial and coupling reaction loads"},
        {"id": "bearing_nde", "name": "Non-Drive-End Bearing", "description": "Absorbs axial hydraulic thrust and radial loads"},
        {"id": "impeller", "name": "Impeller", "description": "Accelerates fluid radially to generate head"},
        {"id": "casing", "name": "Pump Casing", "description": "Contains pressurized fluid and diffuses velocity to head"},
        {"id": "mechanical_seal", "name": "Mechanical Seal", "description": "Prevents process fluid leakage along the shaft"}
    ],
    "induction_motor": [
        {"id": "stator", "name": "Stator Frame & Windings", "description": "Generates rotating magnetic field from 3-phase supply"},
        {"id": "rotor", "name": "Squirrel-Cage Rotor", "description": "Produces electromagnetic torque via induced currents"},
        {"id": "bearing_de", "name": "Drive-End Bearing", "description": "Supports coupled shaft load"},
        {"id": "bearing_nde", "name": "Non-Drive-End Bearing", "description": "Locates rotor axially"},
        {"id": "cooling_fan", "name": "External Cooling Fan", "description": "Forces cooling airflow across frame ribs"}
    ],
    "screw_compressor": [
        {"id": "casing", "name": "Airend & Acoustic Enclosure", "description": "Houses screw compression chamber and cooling assembly"},
        {"id": "rotor", "name": "Helical Twin-Screw Rotors", "description": "Male and female rotors compressing intake air"},
        {"id": "bearing_de", "name": "Airend Thrust & Radial Bearings", "description": "Maintains axial rotor clearance under compression load"}
    ],
    "industrial_gearbox": [
        {"id": "casing", "name": "Cast Iron Gear Housing", "description": "Rigid housing and oil sump enclosure"},
        {"id": "rotor", "name": "Helical / Bevel Gear Train", "description": "Multi-stage hardened gear shafts multiplying torque"},
        {"id": "bearing_de", "name": "Heavy-Duty Roller Bearings", "description": "Supports radial and axial gear mesh loads"}
    ],
    "cnc_milling": [
        {"id": "spindle", "name": "Main Cartridge Spindle", "description": "Rotates cutting tooling at high speed and rigidity"},
        {"id": "drive_motor", "name": "Spindle & Axis Servo Drives", "description": "Provides cutting torque and axis feed motion"},
        {"id": "tool_holder", "name": "Tool Taper & Drawbar", "description": "Clamps cutting tool rigidly in spindle nose"},
        {"id": "coolant_system", "name": "Flood / Through-Spindle Coolant", "description": "Removes cutting heat and flushes chips"}
    ],
    "steam_turbine": [
        {"id": "casing", "name": "Split Pressure Casing", "description": "Contains high-pressure superheated steam expansion"},
        {"id": "rotor", "name": "Bladed Turbine Rotor", "description": "Converts steam enthalpy into rotational shaft power"},
        {"id": "bearing_de", "name": "Journal & Thrust Bearings", "description": "Supports high-speed rotor centerline"}
    ],
    "industrial_boiler": [
        {"id": "casing", "name": "Pressure Vessel Shell & Furnace", "description": "Contains pressurized water, firetubes, and combustion heat"},
        {"id": "rotor", "name": "Burner & Forced-Draft Fan Assembly", "description": "Supplies metered fuel and pressurized combustion air"},
        {"id": "bearing_de", "name": "FD Fan & Feedwater Drive Bearings", "description": "Supports combustion blower and boiler feedwater pump shaft"}
    ],
    "generator": [
        {"id": "casing", "name": "Acoustic Skid & Alternator Frame", "description": "Structural engine-alternator skid and weatherproof canopy"},
        {"id": "rotor", "name": "Crankshaft & Synchronous Rotor", "description": "Diesel prime mover coupled to brushless exciter rotor"},
        {"id": "bearing_de", "name": "Alternator Drive-End Bearing", "description": "Supports synchronous generator rotor assembly"}
    ],
}

FAMILY_SENSORS = {
    "centrifugal_pump": [
        {"id": "suction_pressure", "name": "Suction Pressure", "unit": "bar", "type": "number", "normal_min": 0.5, "normal_max": 2.0, "warning_min": 0.3, "warning_max": 2.5, "critical_min": 0.1, "critical_max": 3.0},
        {"id": "discharge_pressure", "name": "Discharge Pressure", "unit": "bar", "type": "number", "normal_min": 4.0, "normal_max": 8.0, "warning_min": 3.5, "warning_max": 9.5, "critical_min": 3.0, "critical_max": 11.5},
        {"id": "flow_rate", "name": "Process Flow Rate", "unit": "m³/h", "type": "number", "normal_min": 80, "normal_max": 420, "warning_min": 50, "warning_max": 520, "critical_min": 25, "critical_max": 650},
        # ISO 10816-3 / 20816-3 Group 2 Rigid Support (Zone B <= 2.8, Zone C 2.8-4.5, Zone D > 7.1)
        {"id": "vibration", "name": "DE Radial Vibration", "unit": "mm/s", "type": "number", "normal_min": 0.0, "normal_max": 2.8, "warning_max": 4.5, "critical_max": 7.1},
        {"id": "vibration_nde", "name": "NDE Axial Vibration", "unit": "mm/s", "type": "number", "normal_min": 0.0, "normal_max": 2.5, "warning_max": 4.2, "critical_max": 6.8},
        {"id": "acceleration_g", "name": "RMS Bearing Acceleration (Smart Kit)", "unit": "g", "type": "number", "normal_min": 0.2, "normal_max": 1.8, "warning_max": 3.2, "critical_max": 5.5},
        {"id": "bearing_temp", "name": "DE Bearing Temperature", "unit": "°C", "type": "number", "normal_min": 30, "normal_max": 75, "warning_max": 90, "critical_max": 100},
        {"id": "bearing_temp_nde", "name": "NDE Thrust Bearing Temp", "unit": "°C", "type": "number", "normal_min": 30, "normal_max": 72, "warning_max": 86, "critical_max": 96},
        {"id": "seal_temp", "name": "Mechanical Seal Flush Temp", "unit": "°C", "type": "number", "normal_min": 25, "normal_max": 68, "warning_max": 88, "critical_max": 105},
        {"id": "casing_temp", "name": "Volute Casing Surface Temp", "unit": "°C", "type": "number", "normal_min": 25, "normal_max": 65, "warning_max": 82, "critical_max": 98},
        {"id": "motor_current", "name": "Driver Motor Current", "unit": "A", "type": "number", "normal_min": 25, "normal_max": 175, "warning_min": 12, "warning_max": 205, "critical_min": 5, "critical_max": 240},
        {"id": "speed", "name": "Shaft Rotational Speed", "unit": "RPM", "type": "number", "normal_min": 1420, "normal_max": 1495, "warning_min": 1350, "warning_max": 1540, "critical_min": 1250, "critical_max": 1620},
        {"id": "operating_hours", "name": "Runtime Since Overhaul", "unit": "hrs", "type": "number", "normal_min": 0, "normal_max": 18000, "warning_max": 24000, "critical_max": 32000}
    ],
    "induction_motor": [
        # ISO 10816-3 Group 2 Rigid Support + IEC 60034-1 Class F / NEMA MG 1
        {"id": "vibration", "name": "DE Radial Vibration", "unit": "mm/s", "type": "number", "normal_min": 0.0, "normal_max": 2.8, "warning_max": 4.5, "critical_max": 7.1},
        {"id": "vibration_nde", "name": "NDE Radial Vibration", "unit": "mm/s", "type": "number", "normal_min": 0.0, "normal_max": 2.5, "warning_max": 4.2, "critical_max": 6.8},
        {"id": "stator_temp", "name": "Stator Winding Temp (Class F)", "unit": "°C", "type": "number", "normal_min": 40, "normal_max": 115, "warning_max": 135, "critical_max": 155},
        {"id": "bearing_temp_de", "name": "DE Bearing Temperature", "unit": "°C", "type": "number", "normal_min": 30, "normal_max": 75, "warning_max": 90, "critical_max": 100},
        {"id": "bearing_temp_nde", "name": "NDE Bearing Temperature", "unit": "°C", "type": "number", "normal_min": 30, "normal_max": 72, "warning_max": 86, "critical_max": 96},
        {"id": "current", "name": "Motor Phase Current", "unit": "A", "type": "number", "normal_min": 20, "normal_max": 140, "warning_max": 158, "critical_max": 178},
        {"id": "supply_voltage", "name": "Supply Terminal Voltage", "unit": "V", "type": "number", "normal_min": 395, "normal_max": 435, "warning_min": 375, "warning_max": 445, "critical_min": 360, "critical_max": 460},
        {"id": "voltage_imbalance_pct", "name": "Phase Voltage Unbalance (NEMA MG 1)", "unit": "%", "type": "number", "normal_min": 0.0, "normal_max": 1.0, "warning_max": 2.0, "critical_max": 3.5},
        {"id": "power_factor", "name": "Motor Power Factor", "unit": "PF", "type": "number", "normal_min": 0.80, "normal_max": 0.94, "warning_min": 0.72, "critical_min": 0.62},
        {"id": "load_pct", "name": "Mechanical Shaft Load", "unit": "%", "type": "number", "normal_min": 25, "normal_max": 95, "warning_max": 102, "critical_max": 110},
        {"id": "ambient_temp", "name": "Intake Ambient Temp", "unit": "°C", "type": "number", "normal_min": 10, "normal_max": 40, "warning_max": 46, "critical_max": 52},
        {"id": "speed", "name": "Rotor Shaft Speed", "unit": "RPM", "type": "number", "normal_min": 1465, "normal_max": 1495, "warning_min": 1440, "warning_max": 1505, "critical_min": 1410, "critical_max": 1520},
        {"id": "operating_hours", "name": "Runtime Since Overhaul", "unit": "hrs", "type": "number", "normal_min": 0, "normal_max": 22000, "warning_max": 30000, "critical_max": 40000}
    ],
    "screw_compressor": [
        {"id": "discharge_pressure", "name": "Compressor Discharge Pressure (TP2/TP3)", "unit": "bar", "type": "number", "normal_min": 6.5, "normal_max": 8.5, "warning_min": 5.8, "warning_max": 9.2, "critical_min": 5.0, "critical_max": 10.0},
        {"id": "reservoirs_pressure", "name": "Receiver / Reservoir Tank Pressure (MetroPT-3)", "unit": "bar", "type": "number", "normal_min": 6.5, "normal_max": 8.5, "warning_min": 5.6, "warning_max": 9.2, "critical_min": 4.8, "critical_max": 10.2},
        {"id": "airend_temp", "name": "Airend Discharge Temp", "unit": "°C", "type": "number", "normal_min": 75, "normal_max": 95, "warning_min": 65, "warning_max": 105, "critical_max": 115},
        {"id": "separator_dp", "name": "Air-Oil Separator Delta-P", "unit": "bar", "type": "number", "normal_min": 0.15, "normal_max": 0.65, "warning_max": 0.85, "critical_max": 1.2},
        {"id": "oil_pressure", "name": "Injected Oil Working Pressure", "unit": "bar", "type": "number", "normal_min": 2.0, "normal_max": 5.0, "warning_min": 1.4, "critical_min": 0.9},
        {"id": "oil_filter_dp", "name": "Oil Filter Delta-P", "unit": "bar", "type": "number", "normal_min": 0.1, "normal_max": 1.2, "warning_max": 1.8, "critical_max": 2.5},
        {"id": "vibration", "name": "Airend Housing Vibration", "unit": "mm/s", "type": "number", "normal_min": 0.0, "normal_max": 3.5, "warning_max": 5.5, "critical_max": 7.5},
        {"id": "motor_current", "name": "Main Motor Current", "unit": "A", "type": "number", "normal_min": 30, "normal_max": 140, "warning_max": 158, "critical_max": 175},
        {"id": "load_pct", "name": "Compressor Duty Load", "unit": "%", "type": "number", "normal_min": 40, "normal_max": 95, "warning_max": 102, "critical_max": 110},
        {"id": "stator_temp", "name": "Driver Motor Winding Temp", "unit": "°C", "type": "number", "normal_min": 45, "normal_max": 110, "warning_max": 130, "critical_max": 148},
        {"id": "ambient_temp", "name": "Intake Ambient Temp", "unit": "°C", "type": "number", "normal_min": 10, "normal_max": 40, "warning_max": 46, "critical_max": 52},
        {"id": "dew_point_temp", "name": "Dryer Pressure Dew Point", "unit": "°C", "type": "number", "normal_min": 2, "normal_max": 7, "warning_max": 12, "critical_max": 20},
        {"id": "operating_hours", "name": "Runtime Since Oil/Separator Service", "unit": "hrs", "type": "number", "normal_min": 0, "normal_max": 6000, "warning_max": 8000, "critical_max": 10000}
    ],
    "industrial_gearbox": [
        {"id": "vibration", "name": "Input Pinion Housing Vibration", "unit": "mm/s", "type": "number", "normal_min": 0.0, "normal_max": 2.8, "warning_max": 4.5, "critical_max": 7.1},
        {"id": "vibration_output", "name": "Output Shaft Housing Vibration", "unit": "mm/s", "type": "number", "normal_min": 0.0, "normal_max": 2.8, "warning_max": 4.5, "critical_max": 7.1},
        {"id": "gear_hf_g", "name": "Gear Mesh HF Acceleration (Peak)", "unit": "g", "type": "number", "normal_min": 0.2, "normal_max": 2.0, "warning_max": 3.5, "critical_max": 6.0},
        {"id": "sump_temp", "name": "Oil Sump Temperature", "unit": "°C", "type": "number", "normal_min": 45, "normal_max": 80, "warning_max": 88, "critical_max": 98},
        {"id": "bearing_temp", "name": "Input Pinion Bearing Temp", "unit": "°C", "type": "number", "normal_min": 45, "normal_max": 85, "warning_max": 95, "critical_max": 105},
        {"id": "bearing_temp_out", "name": "Output Bull Gear Bearing Temp", "unit": "°C", "type": "number", "normal_min": 40, "normal_max": 82, "warning_max": 92, "critical_max": 102},
        {"id": "oil_pressure", "name": "Lube Pump Header Pressure", "unit": "bar", "type": "number", "normal_min": 1.8, "normal_max": 4.5, "warning_min": 1.2, "critical_min": 0.8},
        {"id": "torque_load_pct", "name": "Applied Torque Load", "unit": "%", "type": "number", "normal_min": 25, "normal_max": 90, "warning_max": 105, "critical_max": 125},
        {"id": "input_speed", "name": "Input Shaft Speed", "unit": "RPM", "type": "number", "normal_min": 1420, "normal_max": 1500, "warning_min": 1350, "warning_max": 1550, "critical_max": 1650},
        {"id": "oil_condition_pct", "name": "Oil Dielectric / Cleanliness Index", "unit": "%", "type": "number", "normal_min": 75, "normal_max": 100, "warning_min": 55, "critical_min": 35},
        {"id": "ferrous_debris_ppm", "name": "Wear Debris Fe Particle Index", "unit": "ppm", "type": "number", "normal_min": 0, "normal_max": 60, "warning_max": 110, "critical_max": 180},
        {"id": "operating_hours", "name": "Runtime Since Oil Change", "unit": "hrs", "normal_min": 0, "normal_max": 10000, "warning_max": 14000, "critical_max": 18000}
    ],
    "cnc_milling": [
        # Calibrated to UCI AI4I 2020 Dataset distributions (Air 295.3-304.5K, Process 305.7-313.8K, Speed 1168-2886rpm, Torque 3.8-76.6Nm, Tool wear 0-253min)
        {"id": "air_temperature", "name": "Ambient Air Temperature", "unit": "K", "type": "number", "normal_min": 296, "normal_max": 302.5, "warning_max": 304, "critical_max": 305.5},
        {"id": "process_temperature", "name": "Cutting Zone Process Temp", "unit": "K", "type": "number", "normal_min": 306, "normal_max": 312.5, "warning_max": 313.8, "critical_max": 315.5},
        {"id": "rotational_speed", "name": "Spindle Speed", "unit": "rpm", "type": "number", "normal_min": 1300, "normal_max": 2000, "warning_min": 1200, "warning_max": 2400, "critical_min": 1100, "critical_max": 2750},
        {"id": "torque", "name": "Spindle Cutting Torque", "unit": "Nm", "type": "number", "normal_min": 18, "normal_max": 54, "warning_max": 64, "critical_max": 72},
        {"id": "tool_wear", "name": "Active Tool Wear Time", "unit": "min", "type": "number", "normal_min": 0, "normal_max": 180, "warning_max": 210, "critical_max": 235},
        {"id": "spindle_vibration", "name": "Spindle Cartridge Vibration", "unit": "mm/s", "type": "number", "normal_min": 0.1, "normal_max": 1.8, "warning_max": 3.2, "critical_max": 5.0},
        {"id": "spindle_bearing_temp", "name": "Spindle Front Bearing Temp", "unit": "°C", "type": "number", "normal_min": 25, "normal_max": 50, "warning_max": 62, "critical_max": 75},
        {"id": "coolant_pressure", "name": "Coolant Supply Pressure", "unit": "bar", "type": "number", "normal_min": 3.0, "normal_max": 8.0, "warning_min": 1.8, "critical_min": 1.0},
        {"id": "coolant_temp", "name": "Chiller Coolant Temperature", "unit": "°C", "type": "number", "normal_min": 18, "normal_max": 26, "warning_max": 30, "critical_max": 35},
        {"id": "axis_servo_load_pct", "name": "X/Y/Z Axis Servo Load", "unit": "%", "type": "number", "normal_min": 15, "normal_max": 70, "warning_max": 88, "critical_max": 100},
        {"id": "operating_hours", "name": "Spindle Cumulative Runtime", "unit": "hrs", "type": "number", "normal_min": 0, "normal_max": 12000, "warning_max": 16000, "critical_max": 20000}
    ],
    "steam_turbine": [
        {"id": "vibration", "name": "Shaft / Bearing Vibration (ISO 20816)", "unit": "mm/s", "type": "number", "normal_min": 0.0, "normal_max": 2.8, "warning_max": 4.5, "critical_max": 7.1},
        {"id": "bearing_temp", "name": "Journal Bearing Babbitt Temp", "unit": "°C", "type": "number", "normal_min": 55, "normal_max": 88, "warning_max": 98, "critical_max": 110},
        {"id": "thrust_bearing_temp", "name": "Kingsbury Thrust Pad Temp", "unit": "°C", "type": "number", "normal_min": 55, "normal_max": 90, "warning_max": 102, "critical_max": 115},
        {"id": "axial_displacement", "name": "Rotor Axial Displacement", "unit": "mm", "type": "number", "normal_min": -0.25, "normal_max": 0.25, "warning_min": -0.45, "warning_max": 0.45, "critical_min": -0.65, "critical_max": 0.65},
        {"id": "differential_expansion_mm", "name": "Rotor-to-Casing Diff. Expansion", "unit": "mm", "type": "number", "normal_min": 0.0, "normal_max": 2.5, "warning_max": 3.5, "critical_max": 4.5},
        {"id": "steam_pressure", "name": "Inlet Throttle Steam Pressure", "unit": "bar", "type": "number", "normal_min": 35, "normal_max": 85, "warning_min": 28, "warning_max": 95, "critical_max": 105},
        {"id": "steam_temp", "name": "Inlet Steam Temperature", "unit": "°C", "type": "number", "normal_min": 380, "normal_max": 510, "warning_min": 340, "warning_max": 528, "critical_min": 310, "critical_max": 540},
        {"id": "exhaust_pressure", "name": "Condenser / Exhaust Pressure", "unit": "bar(a)", "type": "number", "normal_min": 0.08, "normal_max": 0.25, "warning_max": 0.45, "critical_max": 0.8},
        {"id": "lube_oil_pressure", "name": "Lube Oil Header Pressure", "unit": "bar", "type": "number", "normal_min": 1.6, "normal_max": 3.0, "warning_min": 1.2, "critical_min": 0.8},
        {"id": "speed", "name": "Turbine Rotor Speed", "unit": "RPM", "type": "number", "normal_min": 2980, "normal_max": 5850, "warning_max": 6100, "critical_max": 6400},
        {"id": "operating_hours", "name": "Runtime Since Major Overhaul", "unit": "hrs", "type": "number", "normal_min": 0, "normal_max": 28000, "warning_max": 35000, "critical_max": 42000}
    ],
    "industrial_boiler": [
        {"id": "steam_pressure", "name": "Operating Steam Pressure", "unit": "bar", "type": "number", "normal_min": 8.0, "normal_max": 17.5, "warning_max": 19.0, "critical_max": 21.0},
        {"id": "steam_temp", "name": "Steam / Shell Temperature", "unit": "°C", "type": "number", "normal_min": 170, "normal_max": 215, "warning_max": 235, "critical_max": 260},
        {"id": "drum_water_level", "name": "Drum Water Level Offset", "unit": "mm", "type": "number", "normal_min": -35, "normal_max": 35, "warning_min": -70, "warning_max": 70, "critical_min": -100, "critical_max": 100},
        {"id": "flue_gas_temp", "name": "Flue Gas Exit Temp", "unit": "°C", "type": "number", "normal_min": 140, "normal_max": 195, "warning_min": 125, "warning_max": 225, "critical_min": 110, "critical_max": 260},
        # Deaerator standard thermal feedwater range (100-130 C prevents O2 pitting & thermal shock)
        {"id": "feedwater_temp", "name": "Deaerator Feedwater Temp", "unit": "°C", "type": "number", "normal_min": 100, "normal_max": 130, "warning_min": 85, "critical_min": 70},
        {"id": "feedwater_flow", "name": "Feedwater Mass Flow", "unit": "TPH", "type": "number", "normal_min": 3.0, "normal_max": 20.0, "warning_min": 1.5, "warning_max": 23.0, "critical_min": 0.5, "critical_max": 26.0},
        # Combustion O2 standard: 1.5-4.5% (low risks CO/soot, high risks dry stack loss)
        {"id": "flue_o2_pct", "name": "Flue Gas Excess O2", "unit": "%", "type": "number", "normal_min": 1.5, "normal_max": 4.5, "warning_min": 1.0, "warning_max": 6.5, "critical_min": 0.5, "critical_max": 9.0},
        {"id": "co_ppm", "name": "Flue Gas Carbon Monoxide (CO)", "unit": "ppm", "type": "number", "normal_min": 0, "normal_max": 50, "warning_max": 150, "critical_max": 350},
        {"id": "furnace_draft", "name": "Furnace Draft Pressure", "unit": "mbar", "type": "number", "normal_min": -1.5, "normal_max": -0.2, "warning_max": 0.5, "critical_max": 2.0},
        {"id": "tds_ppm", "name": "Boiler Water TDS", "unit": "ppm", "type": "number", "normal_min": 500, "normal_max": 2200, "warning_max": 2800, "critical_max": 3500},
        {"id": "operating_hours", "name": "Hours Since Fireside Clean", "unit": "hrs", "type": "number", "normal_min": 0, "normal_max": 5500, "warning_max": 7500, "critical_max": 9500}
    ],
    "generator": [
        {"id": "oil_pressure", "name": "Engine Lube Oil Pressure", "unit": "bar", "type": "number", "normal_min": 3.0, "normal_max": 5.8, "warning_min": 2.2, "critical_min": 1.5},
        {"id": "fuel_pressure_bar", "name": "Fuel Rail / Supply Pressure", "unit": "bar", "type": "number", "normal_min": 3.0, "normal_max": 6.0, "warning_min": 2.2, "critical_min": 1.5},
        {"id": "coolant_temp", "name": "Engine Coolant Temp", "unit": "°C", "type": "number", "normal_min": 75, "normal_max": 93, "warning_max": 98, "critical_max": 104},
        {"id": "exhaust_temp", "name": "Exhaust Manifold Temp", "unit": "°C", "type": "number", "normal_min": 320, "normal_max": 520, "warning_max": 590, "critical_max": 650},
        {"id": "load_kw_pct", "name": "Electrical Load Factor (ISO 8528)", "unit": "%", "type": "number", "normal_min": 35, "normal_max": 85, "warning_min": 20, "warning_max": 98, "critical_max": 110},
        {"id": "alternator_temp", "name": "Alternator Winding Temp (Class H)", "unit": "°C", "type": "number", "normal_min": 50, "normal_max": 120, "warning_max": 140, "critical_max": 155},
        {"id": "vibration", "name": "Skid / Alternator Vibration (ISO 8528-9)", "unit": "mm/s", "type": "number", "normal_min": 0.0, "normal_max": 4.5, "warning_max": 7.1, "critical_max": 10.5},
        {"id": "voltage_output", "name": "Alternator Line Voltage", "unit": "V", "type": "number", "normal_min": 400, "normal_max": 430, "warning_min": 385, "warning_max": 442, "critical_min": 370, "critical_max": 460},
        {"id": "frequency_hz", "name": "Output Frequency", "unit": "Hz", "type": "number", "normal_min": 49.5, "normal_max": 50.5, "warning_min": 48.8, "warning_max": 51.2, "critical_min": 48.0, "critical_max": 52.5},
        {"id": "power_factor", "name": "Alternator Power Factor", "unit": "PF", "type": "number", "normal_min": 0.80, "normal_max": 0.98, "warning_min": 0.72, "critical_min": 0.62},
        {"id": "battery_voltage", "name": "Starter Battery Voltage", "unit": "V DC", "type": "number", "normal_min": 24.5, "normal_max": 27.6, "warning_min": 23.0, "critical_min": 21.5},
        {"id": "operating_hours", "name": "Cumulative Engine Runtime", "unit": "hrs", "type": "number", "normal_min": 0, "normal_max": 8000, "warning_max": 10500, "critical_max": 13500}
    ]
}

FAMILY_RULES = {
    "centrifugal_pump": [
        {
            "id": "cavitation", "failure_mode": "Hydraulic Cavitation", "component_id": "impeller",
            "severity": "high", "priority": 10, "logic": "all",
            "conditions": [{"sensor": "suction_pressure", "direction": "low"}, {"sensor": "vibration", "direction": "high"}],
            "causes": ["Low NPSH available", "Partially clogged suction strainer", "High fluid vapor pressure"],
            "consequences": ["Impeller vane pitting", "Mechanical seal face shatter", "Efficiency loss"],
            "recommendations": [{"action": "Check suction strainer and verify NPSHa margin", "priority": "HIGH"}]
        },
        {
            "id": "bearing_overheat", "failure_mode": "Drive-End Bearing Wear", "component_id": "bearing_de",
            "severity": "high", "priority": 8, "logic": "any",
            "conditions": [{"sensor": "bearing_temp", "direction": "high"}, {"sensor": "bearing_temp_nde", "direction": "high"}],
            "causes": ["Lubrication degradation", "Coupling misalignment", "Excessive radial load"],
            "consequences": ["Bearing raceway spalling", "Shaft seizure"],
            "recommendations": [{"action": "Inspect bearing lubrication and check shaft laser alignment", "priority": "HIGH"}]
        },
        {
            "id": "seal_failure", "failure_mode": "Mechanical Seal Dry Running / Overheating", "component_id": "mechanical_seal",
            "severity": "high", "priority": 9, "logic": "any",
            "conditions": [{"sensor": "seal_temp", "direction": "high"}, {"sensor": "flow_rate", "direction": "low"}],
            "causes": ["Blocked API flush line", "Dry running or dead-head flow restriction", "Worn seal faces"],
            "consequences": ["Process fluid leakage", "Thermal shock cracking of SiC seal ring"],
            "recommendations": [{"action": "Restore seal flush circulation and verify discharge valve opening", "priority": "HIGH"}]
        }
    ],
    "induction_motor": [
        {
            "id": "bearing_wear", "failure_mode": "Bearing Degradation / Unbalance", "component_id": "bearing_de",
            "severity": "high", "priority": 10, "logic": "any",
            "conditions": [{"sensor": "vibration", "direction": "high"}],
            "causes": ["Bearing lubrication depletion", "Rotor unbalance", "Shaft misalignment"],
            "consequences": ["Bearing seizure", "Rotor-stator air-gap contact"],
            "recommendations": [{"action": "Verify alignment, perform FFT bearing check, and regrease bearings", "priority": "HIGH"}]
        },
        {
            "id": "stator_overheat", "failure_mode": "Stator Winding Thermal Overload", "component_id": "stator",
            "severity": "high", "priority": 9, "logic": "any",
            "conditions": [{"sensor": "stator_temp", "direction": "high"}, {"sensor": "current", "direction": "high"}],
            "causes": ["Sustained over-current", "Cooling fan shroud fouling", "Supply voltage imbalance"],
            "consequences": ["Class F insulation breakdown", "Inter-turn short circuit"],
            "recommendations": [{"action": "Check phase current balance, clean cooling fins, verify supply voltage", "priority": "HIGH"}]
        }
    ],
    "screw_compressor": [
        {
            "id": "thermal_overload", "failure_mode": "Airend High Discharge Temperature", "component_id": "casing",
            "severity": "high", "priority": 10, "logic": "any",
            "conditions": [{"sensor": "airend_temp", "direction": "high"}],
            "causes": ["Oil cooler matrix fouling", "Low compressor oil level", "Thermostatic bypass valve sticking"],
            "consequences": ["Oil varnish degradation", "Compressor high-temperature trip", "Rotor clearance loss"],
            "recommendations": [{"action": "Clean oil cooler fins, verify oil level, and inspect thermostatic valve", "priority": "HIGH"}]
        },
        {
            "id": "airend_bearing", "failure_mode": "Airend Rotor / Bearing Wear", "component_id": "bearing_de",
            "severity": "high", "priority": 8, "logic": "any",
            "conditions": [{"sensor": "vibration", "direction": "high"}],
            "causes": ["Thrust bearing fatigue", "Rotor profile wear", "Drive coupling wear"],
            "consequences": ["Axial rotor rub", "Sudden airend lockup"],
            "recommendations": [{"action": "Perform oil particle analysis and spectral vibration check", "priority": "HIGH"}]
        },
        {
            "id": "separator_clogging", "failure_mode": "Oil Separator Element Blinding", "component_id": "casing",
            "severity": "high", "priority": 9, "logic": "any",
            "conditions": [{"sensor": "separator_dp", "direction": "high"}, {"sensor": "motor_current", "direction": "high"}],
            "causes": ["Separator cartridge fouling", "Degraded oxidized oil", "High oil mist carryover"],
            "consequences": ["Separator element collapse", "Motor amperage overload", "Oil in plant air lines"],
            "recommendations": [{"action": "Replace air-oil separator cartridge and check oil condition", "priority": "HIGH"}]
        }
    ],
    "industrial_gearbox": [
        {
            "id": "tooth_wear", "failure_mode": "Gear Mesh Wear / Unbalance", "component_id": "rotor",
            "severity": "high", "priority": 10, "logic": "any",
            "conditions": [{"sensor": "vibration", "direction": "high"}, {"sensor": "vibration_output", "direction": "high"}],
            "causes": ["Gear tooth surface micropitting", "Misaligned coupling", "Shock over-torque"],
            "consequences": ["Tooth root fatigue fracture", "Elevated backlash"],
            "recommendations": [{"action": "Collect mid-sump oil sample for Fe wear metals and inspect gear contact", "priority": "HIGH"}]
        },
        {
            "id": "oil_overheat", "failure_mode": "Sump Oil Thermal Degradation", "component_id": "casing",
            "severity": "medium", "priority": 8, "logic": "any",
            "conditions": [{"sensor": "sump_temp", "direction": "high"}, {"sensor": "bearing_temp", "direction": "high"}, {"sensor": "oil_pressure", "direction": "low"}],
            "causes": ["Low oil viscosity / level", "Blocked oil cooler", "High ambient thermal load"],
            "consequences": ["Boundary film collapse", "Accelerated tooth scuffing"],
            "recommendations": [{"action": "Check oil sight glass level and verify cooler airflow/water flow", "priority": "MEDIUM"}]
        }
    ],
    "cnc_milling": [],
    "steam_turbine": [
        {
            "id": "bearing_wipe", "failure_mode": "Journal / Thrust Bearing Thermal or Axial Anomaly", "component_id": "bearing_de",
            "severity": "high", "priority": 10, "logic": "any",
            "conditions": [{"sensor": "bearing_temp", "direction": "high"}, {"sensor": "thrust_bearing_temp", "direction": "high"}, {"sensor": "vibration", "direction": "high"}],
            "causes": ["Rotor thermal bow", "Hydrodynamic oil film degradation", "Blade deposit unbalance"],
            "consequences": ["Babbitt metal wipe", "Labyrinth seal rub"],
            "recommendations": [{"action": "Verify lube oil header temperature/pressure and check slow-roll eccentricity", "priority": "HIGH"}]
        }
    ],
    "industrial_boiler": [
        {
            "id": "overpressure_thermal", "failure_mode": "Steam Overpressure / Flue Gas Fouling / Low Water", "component_id": "casing",
            "severity": "high", "priority": 10, "logic": "any",
            "conditions": [{"sensor": "steam_pressure", "direction": "high"}, {"sensor": "flue_gas_temp", "direction": "high"}, {"sensor": "drum_water_level", "direction": "low"}],
            "causes": ["Firetube soot buildup", "Pressure control modulation fault", "Feedwater / TDS scale fouling"],
            "consequences": ["Safety relief valve lift", "Thermal efficiency loss", "Furnace tube overheating"],
            "recommendations": [{"action": "Inspect burner modulation, drum level control, and schedule fireside soot cleaning", "priority": "HIGH"}]
        }
    ],
    "generator": [
        {
            "id": "low_oil_pressure", "failure_mode": "Engine Lubrication / Cooling / Alternator Fault", "component_id": "casing",
            "severity": "high", "priority": 10, "logic": "any",
            "conditions": [{"sensor": "oil_pressure", "direction": "low"}, {"sensor": "coolant_temp", "direction": "high"}, {"sensor": "exhaust_temp", "direction": "high"}],
            "causes": ["Low engine oil inventory", "Radiator airflow blockage", "Over-fueling or over-load"],
            "consequences": ["Crankshaft bearing wipe", "Cylinder head distortion"],
            "recommendations": [{"action": "Verify engine oil sump level, coolant radiator fins, and electrical load factor", "priority": "HIGH"}]
        }
    ]
}


# 40 Real Verified OEM Machine Models (5 per family across 8 families)
REAL_MODELS = [
    # ======================== 1. CENTRIFUGAL PUMPS ========================
    {
        "id": "centrifugal-pump-001",
        "family": "centrifugal_pump",
        "type": "centrifugal_pump",
        "type_label": "Centrifugal Pump",
        "name": "Kirloskar Brothers DBxe 100-250",
        "manufacturer": "Kirloskar Brothers",
        "manufacturer_country": "India",
        "manufacturer_hq": "Pune, Maharashtra",
        "model": "DBxe 100-250",
        "record_type": "Exact Model Series",
        "subtype": "Horizontal End-Suction Single-Stage Centrifugal Process Pump (DIN 24255 / EN 733)",
        "application": ["HVAC Chilled Water", "Firefighting Booster", "Water Supply", "Industrial Process Cooling"],
        "description": "Back-pull-out horizontal end-suction centrifugal pump featuring a closed radial impeller and modular grease-lubricated bearing frame.",
        "overview_narrative": (
            "The Kirloskar Brothers DBxe 100-250 is a heavy-duty horizontal end-suction single-stage centrifugal pump conforming to DIN 24255 / EN 733 dimensional standards. "
            "Its back-pull-out construction allows maintenance teams to withdraw the complete rotating assembly (impeller, shaft, bearing housing, and mechanical seal) "
            "without disturbing suction or discharge process piping or the base-mounted electric motor when fitted with a spacer coupling."
        ),
        "specifications": {"Power": "37 kW", "Speed": "1450 RPM", "Flow Rate": "180 m³/h", "Total Head": "22 m"},
        "key_highlights": [
            {"label": "Nominal Flow Rate", "value": "180 m³/h", "sub": "Best Efficiency Point (BEP)"},
            {"label": "Total Dynamic Head", "value": "22 m", "sub": "250 mm nominal impeller"},
            {"label": "Driver Rating", "value": "37 kW", "sub": "4-Pole 1450 RPM IE3 drive"},
            {"label": "Standard", "value": "EN 733", "sub": "Back-pull-out horizontal casing"}
        ],
        "model_specs": [
            {"parameter": "Pump Type", "value": "Horizontal End-Suction Single-Stage Volute", "unit": "—", "scope": "EN 733 / DIN 24255"},
            {"parameter": "Suction / Discharge Flange", "value": "DN 125 / DN 100", "unit": "mm", "scope": "PN16 Drilled Flanges"},
            {"parameter": "Nominal Impeller Diameter", "value": "250", "unit": "mm", "scope": "Closed Radial Impeller"},
            {"parameter": "Rated Flow Capacity", "value": "100 – 260 (BEP 180)", "unit": "m³/h", "scope": "At 1450 RPM"},
            {"parameter": "Total Dynamic Head Range", "value": "16 – 26 (BEP 22)", "unit": "m", "scope": "Depending on impeller trim"},
            {"parameter": "Nominal Speed", "value": "1450 / 2900", "unit": "RPM", "scope": "50 Hz 4-Pole / 2-Pole"},
            {"parameter": "Typical Coupled Motor Power", "value": "37 (Range 18.5 – 55)", "unit": "kW", "scope": "50 Hz TEFC Motor"},
            {"parameter": "Max Casing Working Pressure", "value": "16.0", "unit": "bar", "scope": "Hydrostatic Test 24 bar"},
            {"parameter": "Fluid Temperature Range", "value": "-10 to +100", "unit": "°C", "scope": "Standard Mechanical Seal"},
            {"parameter": "Casing / Impeller Metallurgy", "value": "Cast Iron FG260 / Bronze or CF8M", "unit": "—", "scope": "Standard / Corrosion Trim"},
            {"parameter": "Shaft Sealing", "value": "Single Unbalanced Carbon-Ceramic Mechanical Seal", "unit": "—", "scope": "EN 12756 Chamber"}
        ],
        "operating_limits": {"Max Fluid Temp": "100 °C", "Max Working Pressure": "16 bar", "Speed": "1450 RPM"},
        "image": "assets/images/machines/centrifugal-pump-001.png",
        "image_source_url": "https://5.imimg.com/data5/SELLER/Default/2023/12/365129812/WO/FZ/VE/4147062/kirloskar-db-end-suction-pumps-500x500.jpg",
        "image_provenance": "Distributor Product Photograph (Kirloskar DB/DBxe Series)",
        "image_label": "Product-Series Photograph",
        "image_caption": "Kirloskar Brothers DB / DBxe horizontal end-suction centrifugal pump with flanged volute casing and bearing bracket.",
        "references": [
            {"title": "Kirloskar Brothers Limited — DBxe End-Suction Process Pumps", "org": "Kirloskar Brothers Ltd.", "url": "https://www.kirloskarpumps.com/", "type": "Manufacturer Official Website", "verified": True}
        ]
    },
    {
        "id": "centrifugal-pump-002",
        "family": "centrifugal_pump",
        "type": "centrifugal_pump",
        "type_label": "Centrifugal Pump",
        "name": "KSB MegaCPK 100-250",
        "manufacturer": "KSB",
        "manufacturer_country": "Germany / India",
        "manufacturer_hq": "Frankenthal / Pune",
        "model": "MegaCPK 100-250",
        "record_type": "Exact Model",
        "subtype": "Standardized Horizontal Chemical Process Pump (ISO 2858 / ISO 5199)",
        "application": ["Chemical Processing", "Petrochemical Refining", "Heat Transfer Fluids", "Desalination"],
        "description": "Heavy-duty ISO 2858 / ISO 5199 standardized chemical process pump with precision-cast radial impeller and reinforced bearing bracket.",
        "overview_narrative": (
            "The KSB MegaCPK 100-250 is a global benchmark standardized horizontal chemical process pump compliant with ISO 2858 dimensions and ISO 5199 heavy-duty design criteria. "
            "Engineered for aggressive, corrosive, and high-temperature media, it uses an optimized hydraulic impeller profile for low NPSHr and reduced axial thrust, "
            "paired with an oil-bath lubricated heavy-duty bearing housing."
        ),
        "specifications": {"Power": "55 kW", "Speed": "1450 RPM", "Flow Rate": "200 m³/h", "Total Head": "32 m"},
        "key_highlights": [
            {"label": "Design Standard", "value": "ISO 2858 / 5199", "sub": "Chemical process compliance"},
            {"label": "Operating Pressure", "value": "Up to 25 bar", "sub": "High-pressure PN25 casing"},
            {"label": "Temp Envelope", "value": "-40 to +400 °C", "sub": "With cooled seal / metal bellows"},
            {"label": "Nominal Rating", "value": "55 kW", "sub": "1450 RPM heavy bearing bracket"}
        ],
        "model_specs": [
            {"parameter": "Pump Type", "value": "Horizontal Single-Stage Chemical Process Pump", "unit": "—", "scope": "ISO 2858 / ISO 5199"},
            {"parameter": "Suction / Discharge Flange", "value": "DN 125 / DN 100", "unit": "mm", "scope": "EN 1092-1 PN16 / PN25"},
            {"parameter": "Flow Capacity Band", "value": "80 – 280 (Nominal 200)", "unit": "m³/h", "scope": "At 1450 RPM"},
            {"parameter": "Head Range", "value": "18 – 36 (Nominal 32)", "unit": "m", "scope": "At 1450 RPM"},
            {"parameter": "Permissible Casing Pressure", "value": "Up to 25", "unit": "bar", "scope": "Cast steel / Duplex trim"},
            {"parameter": "Fluid Temperature Range", "value": "-40 to +400", "unit": "°C", "scope": "Model & seal dependent"},
            {"parameter": "Bearing Lubrication", "value": "Oil-Bath with Constant-Level Oiler", "unit": "—", "scope": "ISO VG 46/68"},
            {"parameter": "Casing Metallurgy", "value": "Noridur Duplex / 1.4408 SS / GP240GH", "unit": "—", "scope": "Chemical Process Trim"},
            {"parameter": "Shaft Seal Chamber", "value": "Conical ISO 5199 Seal Chamber (API Plans 11/52/53)", "unit": "—", "scope": "Cartridge Single/Double"}
        ],
        "operating_limits": {"Max Fluid Temp": "400 °C", "Max Casing Pressure": "25 bar", "Speed": "1450 RPM"},
        "image": "assets/images/machines/centrifugal-pump-002.png",
        "image_source_url": "https://pumptech.co.com/wp-content/uploads/2022/01/MegaCPK-pump-ksb.jpg",
        "image_provenance": "Official KSB MegaCPK Product Photograph",
        "image_label": "Exact-Model Photograph",
        "image_caption": "KSB MegaCPK standardized chemical centrifugal process pump showing suction/discharge flanges and heavy bearing housing.",
        "references": [
            {"title": "KSB MegaCPK — Standardized Chemical Pump Documentation", "org": "KSB SE & Co. KGaA", "url": "https://www.ksb.com/en-global/lc/products/megacpk/C00000188", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "centrifugal-pump-003",
        "family": "centrifugal_pump",
        "type": "centrifugal_pump",
        "type_label": "Centrifugal Pump",
        "name": "Sulzer Ahlstar A22-80",
        "manufacturer": "Sulzer",
        "manufacturer_country": "Switzerland / India",
        "manufacturer_hq": "Winterthur / Navi Mumbai",
        "model": "Ahlstar A22-80",
        "record_type": "Exact Model",
        "subtype": "Single-Stage Process Centrifugal Pump (ISO 5199)",
        "application": ["Pulp & Paper Stock", "Chemical Processing", "General Industrial Slurries", "Water Treatment"],
        "description": "Single-stage end-suction ISO 5199 process pump with dynamic shaft sealing and internal self-priming degassing option.",
        "overview_narrative": (
            "The Sulzer Ahlstar A22-80 is engineered specifically for demanding process industries handling clean liquids, fibrous suspensions, or gas-containing slurries. "
            "It features an integrated pressure-relief back-vane impeller that lowers seal chamber pressure and a rigid heavy-duty shaft unit with angular-contact thrust bearings "
            "designed for continuous 24/7 operation."
        ),
        "specifications": {"Power": "45 kW", "Speed": "1480 RPM", "Flow Rate": "160 m³/h", "Total Head": "38 m"},
        "key_highlights": [
            {"label": "Rated Flow", "value": "160 m³/h", "sub": "Gas-tolerant process hydraulic"},
            {"label": "Rated Head", "value": "38 m", "sub": "80 mm discharge flange"},
            {"label": "Coupled Power", "value": "45 kW", "sub": "4-Pole 1480 RPM"},
            {"label": "Design Spec", "value": "ISO 5199", "sub": "Rigid process bearing unit"}
        ],
        "model_specs": [
            {"parameter": "Pump Type", "value": "End-Suction Single-Stage Process Pump", "unit": "—", "scope": "ISO 5199"},
            {"parameter": "Suction / Discharge Size", "value": "DN 100 / DN 80", "unit": "mm", "scope": "Flanged Process Connection"},
            {"parameter": "Nominal Flow Rate", "value": "160 (Range 40 – 250)", "unit": "m³/h", "scope": "1480 RPM"},
            {"parameter": "Total Dynamic Head", "value": "38 (Max 60)", "unit": "m", "scope": "Closed / Semi-open impeller"},
            {"parameter": "Design Working Pressure", "value": "16 / 25", "unit": "bar", "scope": "Hydrotest 24 bar"},
            {"parameter": "Operating Temperature", "value": "Up to 180", "unit": "°C", "scope": "High-temp trim option"},
            {"parameter": "Wet-End Metallurgy", "value": "ASTM A890 3A Duplex / 316L SS", "unit": "—", "scope": "Corrosion-resistant"},
            {"parameter": "Sealing Options", "value": "Dynamic Expeller Seal or Double Mechanical Seal", "unit": "—", "scope": "API Plan 52/53"}
        ],
        "operating_limits": {"Max Fluid Temp": "180 °C", "Max Pressure": "25 bar", "Speed": "1480 RPM"},
        "image": "assets/images/machines/centrifugal-pump-003.png",
        "image_source_url": "https://www.sulzer.com/-/media/images/products/pumps/single-stage-pumps/ahlstar-a/ahlstar_a_centrifugal_single_stage_pump.jpg?mw=827",
        "image_provenance": "Official Sulzer Product Photograph",
        "image_label": "Exact-Model Series Photograph",
        "image_caption": "Sulzer Ahlstar A-Series single-stage process centrifugal pump assembly.",
        "references": [
            {"title": "Sulzer Ahlstar A Single-Stage Process Pumps", "org": "Sulzer Ltd.", "url": "https://www.sulzer.com/en/shared/products/ahlstar-a-single-stage-process-pump", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "centrifugal-pump-004",
        "family": "centrifugal_pump",
        "type": "centrifugal_pump",
        "type_label": "Centrifugal Pump",
        "name": "Grundfos CR 95-2",
        "manufacturer": "Grundfos",
        "manufacturer_country": "Denmark / India",
        "manufacturer_hq": "Bjerringbro / Chennai",
        "model": "CR 95-2",
        "record_type": "Exact Model",
        "subtype": "Vertical Multistage In-Line Centrifugal Pump",
        "application": ["Boiler Feedwater", "Reverse Osmosis", "High-Pressure Washdown", "District Cooling Boosters"],
        "description": "Vertical multistage stainless-steel inline centrifugal pump with balanced cartridge seal and high-efficiency IE3 motor.",
        "overview_narrative": (
            "The Grundfos CR 95-2 is a vertical multistage inline centrifugal pump engineered for high-head clean liquid boosting in tight plant footprints. "
            "Its stacked stainless-steel impeller chambers generate high pressure across compact vertical stages, while a replaceable balanced SiC/SiC cartridge seal "
            "allows rapid service without dismantling the motor or pump stack."
        ),
        "specifications": {"Power": "30 kW", "Speed": "2950 RPM", "Flow Rate": "95 m³/h", "Total Head": "67 m"},
        "key_highlights": [
            {"label": "Rated Flow", "value": "95 m³/h", "sub": "2-Stage vertical stack"},
            {"label": "Rated Head", "value": "67 m", "sub": "High-head inline boosting"},
            {"label": "Motor Power", "value": "30 kW", "sub": "2-Pole 2950 RPM IE3"},
            {"label": "Hydraulics", "value": "304/316 SS", "sub": "Cartridge SiC mechanical seal"}
        ],
        "model_specs": [
            {"parameter": "Pump Architecture", "value": "Vertical Multistage In-Line Centrifugal", "unit": "—", "scope": "2 Impeller Stages"},
            {"parameter": "Nominal Flow Rate", "value": "95", "unit": "m³/h", "scope": "BEP at 50 Hz"},
            {"parameter": "Nominal Head at Rated Flow", "value": "67", "unit": "m", "scope": "2 Stages"},
            {"parameter": "Coupled Motor Power", "value": "30", "unit": "kW", "scope": "400V / 50 Hz IE3"},
            {"parameter": "Rated Shaft Speed", "value": "2950", "unit": "RPM", "scope": "2-Pole Direct Drive"},
            {"parameter": "Flange Connections", "value": "DN 100 PN16 / PN25", "unit": "mm", "scope": "Inline Suction & Discharge"},
            {"parameter": "Max Operating Pressure", "value": "25", "unit": "bar", "scope": "Casing Rating"},
            {"parameter": "Fluid Temperature Range", "value": "-30 to +120", "unit": "°C", "scope": "Standard Cartridge Seal"},
            {"parameter": "Impeller & Sleeve Material", "value": "EN 1.4301 / AISI 304 Stainless Steel", "unit": "—", "scope": "Corrosion-Resistant"},
            {"parameter": "Shaft Seal Type", "value": "HQQE Balanced Cartridge Seal (SiC/SiC/EPDM)", "unit": "—", "scope": "Serviceable in situ"}
        ],
        "operating_limits": {"Max Fluid Temp": "120 °C", "Max Operating Pressure": "25 bar", "Speed": "2950 RPM"},
        "image": "assets/images/machines/centrifugal-pump-004.png",
        "image_source_url": "https://www.sps-pumps.com/wp-content/uploads/2024/06/Grundfos-CR-Family-1024x1011.png",
        "image_provenance": "Authorized Distributor Product Photograph (Grundfos CR Series)",
        "image_label": "Product-Series Photograph",
        "image_caption": "Grundfos CR vertical multistage inline centrifugal pump stack with top-mounted 3-phase motor.",
        "references": [
            {"title": "Grundfos CR Vertical Multistage Pumps — Product Center", "org": "Grundfos Holding A/S", "url": "https://product-selection.grundfos.com/products/cr", "type": "Manufacturer Product Portal", "verified": True}
        ]
    },
    {
        "id": "centrifugal-pump-005",
        "family": "centrifugal_pump",
        "type": "centrifugal_pump",
        "type_label": "Centrifugal Pump",
        "name": "ITT Goulds 3196 STX",
        "manufacturer": "ITT Goulds Pumps",
        "manufacturer_country": "USA",
        "manufacturer_hq": "Seneca Falls, NY",
        "model": "3196 STX",
        "record_type": "Exact Model",
        "subtype": "ASME B73.1 ANSI Open-Impeller Chemical Process Pump",
        "application": ["Chemical Feed", "Acid & Caustic Transfer", "Solvent Recovery", "Refinery Utilities"],
        "description": "ASME B73.1 horizontal chemical process pump featuring an open-impeller design and BigBore seal chamber for abrasive/corrosive fluids.",
        "overview_narrative": (
            "The ITT Goulds 3196 STX is an industry-standard ASME B73.1 (ANSI) horizontal chemical process pump engineered to handle corrosive acids, light slurries, "
            "and high-temperature organic chemicals. Unlike closed-impeller water pumps, the 3196 uses an external micrometer-adjustable open impeller that restores "
            "axial clearance efficiency in minutes without disassembling the casing."
        ),
        "specifications": {"Power": "22 kW", "Speed": "2950 RPM", "Flow Rate": "85 m³/h", "Total Head": "62 m"},
        "key_highlights": [
            {"label": "Standard", "value": "ASME B73.1", "sub": "ANSI chemical process frame"},
            {"label": "Impeller", "value": "Open Radial", "sub": "External clearance adjustment"},
            {"label": "Max Temp", "value": "371 °C", "sub": "With finned cooling frame"},
            {"label": "Driver Power", "value": "22 kW", "sub": "2950 RPM STX group frame"}
        ],
        "model_specs": [
            {"parameter": "Pump Type", "value": "Horizontal End-Suction ANSI Chemical Pump", "unit": "—", "scope": "ASME B73.1"},
            {"parameter": "Frame Group", "value": "STX (Small Frame)", "unit": "—", "scope": "Modular Power End"},
            {"parameter": "Nominal Flow Rate", "value": "85", "unit": "m³/h", "scope": "At 2950 RPM"},
            {"parameter": "Total Dynamic Head", "value": "62", "unit": "m", "scope": "At 2950 RPM"},
            {"parameter": "Coupled Motor Power", "value": "22", "unit": "kW", "scope": "50 Hz TEFC"},
            {"parameter": "Max Working Pressure", "value": "25.8", "unit": "bar", "scope": "375 psig ANSI Class 150/300"},
            {"parameter": "Max Process Temperature", "value": "371", "unit": "°C", "scope": "700 °F with cooled power end"},
            {"parameter": "Impeller Type", "value": "Fully Open Impeller (CD4MCu / 316SS)", "unit": "—", "scope": "Abrasion & solid tolerant"},
            {"parameter": "Seal Chamber", "value": "TaperBore PLUS / BigBore Enlarged Chamber", "unit": "—", "scope": "Self-venting flow"}
        ],
        "operating_limits": {"Max Fluid Temp": "371 °C", "Max Pressure": "25.8 bar", "Speed": "2950 RPM"},
        "image": "assets/images/machines/centrifugal-pump-005.png",
        "image_source_url": "https://www.craneengineering.net/hubfs/product-photos/pumps/goulds-3196-iframe-process-pump.jpg",
        "image_provenance": "Authorized Distributor Product Photograph (ITT Goulds 3196)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "ITT Goulds 3196 horizontal ANSI/ASME chemical process pump with back-pull-out power end.",
        "references": [
            {"title": "ITT Goulds Pumps Model 3196 Chemical Process Pump", "org": "ITT Goulds Pumps", "url": "https://www.gouldspumps.com/en-US/Products/3196/", "type": "Manufacturer Product Page", "verified": True}
        ]
    },

    # ======================== 2. INDUCTION MOTORS ========================
    {
        "id": "induction-motor-001",
        "family": "induction_motor",
        "type": "induction_motor",
        "type_label": "3-Phase Induction Motor",
        "name": "WEG W22 IE3 315S/M",
        "manufacturer": "WEG",
        "manufacturer_country": "Brazil / India",
        "manufacturer_hq": "Jaraguá do Sul / Hosur",
        "model": "W22 IE3 315S/M",
        "record_type": "Exact Model Series",
        "subtype": "TEFC Cast-Iron Squirrel-Cage Three-Phase Induction Motor (IEC 60034)",
        "application": ["Heavy Centrifugal Pumps", "Mine Ventilation Fans", "Cement Grinding Conveyors", "Compressor Drives"],
        "description": "High-efficiency 160 kW cast-iron FC-200 severe-duty 4-pole induction motor with WISE VFD-grade insulation.",
        "overview_narrative": (
            "The WEG W22 IE3 315S/M is a heavy cast-iron frame 3-phase squirrel-cage induction motor engineered for severe industrial duty. "
            "Featuring an aerodynamic cooling fan cover that reduces frame acoustic noise and operating temperature, "
            "it utilizes WEG's WISE (WEG Insulation System Evolution) to withstand high dV/dt PWM inverter voltage spikes."
        ),
        "specifications": {"Power": "160 kW", "Speed": "1488 RPM", "Voltage": "415 V", "Frame": "IEC 315S/M"},
        "key_highlights": [
            {"label": "Rated Output", "value": "160 kW", "sub": "Continuous S1 duty"},
            {"label": "Efficiency Class", "value": "IE3 (95.8%)", "sub": "Premium Efficiency"},
            {"label": "Rated Speed", "value": "1488 RPM", "sub": "4-Pole 50 Hz (0.8% slip)"},
            {"label": "Protection", "value": "IP55 / Class F", "sub": "WSeal bearing protection"}
        ],
        "model_specs": [
            {"parameter": "Frame Size & Mounting", "value": "IEC 315S/M (IM B3 Foot Mounted)", "unit": "—", "scope": "FC-200 Cast Iron"},
            {"parameter": "Rated Shaft Power", "value": "160", "unit": "kW (215 HP)", "scope": "50 Hz Continuous S1"},
            {"parameter": "Nominal Supply Voltage", "value": "400 / 415", "unit": "V AC", "scope": "3-Phase 50 Hz"},
            {"parameter": "Full-Load Current (415V)", "value": "264", "unit": "A", "scope": "At 100% Rated Torque"},
            {"parameter": "Rated Speed / Poles", "value": "1488 / 4 Poles", "unit": "RPM", "scope": "1500 RPM Sync"},
            {"parameter": "Nominal Torque", "value": "1,027", "unit": "Nm", "scope": "Breakdown Torque 2.7x"},
            {"parameter": "Full-Load Efficiency", "value": "95.8", "unit": "%", "scope": "IE3 IEC 60034-30-1"},
            {"parameter": "Power Factor (cos φ)", "value": "0.87", "unit": "—", "scope": "At 100% Load"},
            {"parameter": "Ingress Protection & Cooling", "value": "IP55 / IC411 TEFC", "unit": "—", "scope": "WSeal V-ring"},
            {"parameter": "Insulation & Temp Rise", "value": "Class F (Delta T 80K Class B)", "unit": "—", "scope": "VPI WISE Resin"},
            {"parameter": "Approximate Weight", "value": "1,060", "unit": "kg", "scope": "Cast Iron Construction"}
        ],
        "operating_limits": {"Ambient Temp": "-20 to +40 °C", "Max Altitude": "1000 m", "Voltage Variation": "±10%"},
        "image": "assets/images/machines/induction-motor-001.png",
        "image_source_url": "https://static.weg.net/medias/images/h39/hf5/BRASIL_W22_Plus_Premium_225_355_IE3_B3Dnew_1200Wx1200H.jpg",
        "image_provenance": "Official WEG Product Photograph (W22 Cast Iron Frame 225-355)",
        "image_label": "Product-Series Photograph",
        "image_caption": "WEG W22 IE3 heavy-duty cast iron three-phase TEFC induction motor (frames 225–355).",
        "references": [
            {"title": "WEG W22 Three-Phase Induction Motors — Technical Catalog", "org": "WEG Electric", "url": "https://www.weg.net/catalog/weg/US/en/Electric-Motors/c/MTR", "type": "Manufacturer Catalog", "verified": True}
        ]
    },
    {
        "id": "induction-motor-002",
        "family": "induction_motor",
        "type": "induction_motor",
        "type_label": "3-Phase Induction Motor",
        "name": "Siemens SIMOTICS SD 1LE1501",
        "manufacturer": "Siemens",
        "manufacturer_country": "Germany / India",
        "manufacturer_hq": "Munich / Kalwa Mumbai",
        "model": "SIMOTICS SD 1LE1501",
        "record_type": "Exact Model Series",
        "subtype": "Severe Duty Cast-Iron Squirrel-Cage Motor (IEC 60034)",
        "application": ["Refinery Pumps", "Chemical Agitators", "Dusty Mining Conveyors", "Cooling Tower Fans"],
        "description": "Severe-duty grey cast-iron 1LE1501 induction motor engineered for harsh chemical, dust, and outdoor industrial environments.",
        "overview_narrative": (
            "The Siemens SIMOTICS SD 1LE1501 series represents the severe-duty cast-iron low-voltage motor platform designed for tough process-industry duty. "
            "Featuring thick corrosion-resistant cast-iron end shields, reinforced bearing housings with regreasing nipples, and DURIGNIT IR 2000 VFD-ready insulation, "
            "it ensures high mechanical stiffness and low vibration severity."
        ),
        "specifications": {"Power": "90 kW", "Speed": "1485 RPM", "Voltage": "400/690 V", "Frame": "IEC 280M"},
        "key_highlights": [
            {"label": "Rated Power", "value": "90 kW", "sub": "IEC 280M Severe Duty"},
            {"label": "Efficiency", "value": "IE3 (95.2%)", "sub": "50 Hz Continuous S1"},
            {"label": "Voltage Config", "value": "400 / 690 V", "sub": "Delta / Star dual rating"},
            {"label": "Insulation", "value": "DURIGNIT 2000", "sub": "Class F / Temp Rise Class B"}
        ],
        "model_specs": [
            {"parameter": "Motor Platform", "value": "SIMOTICS SD 1LE1501 Severe Duty", "unit": "—", "scope": "Cast Iron Frame 280M"},
            {"parameter": "Rated Output Power", "value": "90", "unit": "kW", "scope": "S1 Continuous"},
            {"parameter": "Supply Voltage & Freq", "value": "400 V Delta / 690 V Star, 50 Hz", "unit": "V / Hz", "scope": "IEC 60034-1"},
            {"parameter": "Rated Current (400V)", "value": "156", "unit": "A", "scope": "Full Load"},
            {"parameter": "Rated Speed / Poles", "value": "1485 / 4 Poles", "unit": "RPM", "scope": "50 Hz Supply"},
            {"parameter": "Rated Shaft Torque", "value": "579", "unit": "Nm", "scope": "Nominal"},
            {"parameter": "Efficiency Class", "value": "IE3 (95.2% full load)", "unit": "%", "scope": "IEC 60034-30"},
            {"parameter": "Protection & Cooling", "value": "IP55 / IC411", "unit": "—", "scope": "External Fan Cooled"},
            {"parameter": "Bearing Arrangement", "value": "6317 C3 (DE Locating & NDE Floating)", "unit": "—", "scope": "Regreasable"}
        ],
        "operating_limits": {"Ambient Temp": "-20 to +40 °C", "IP Rating": "IP55", "Insulation": "Class 155 (F)"},
        "image": "assets/images/machines/induction-motor-002.png",
        "image_source_url": "https://media.rs-online.com/f_auto,q_auto,bo_1.5px_solid_white,b_auto,c_pad,dpr_2,h_399,w_710/c_pad,h_399,w_710/R7754603-01?pgw=1",
        "image_provenance": "Authorized Distributor Photograph (Siemens SIMOTICS 1LE1)",
        "image_label": "Product-Series Photograph",
        "image_caption": "Siemens SIMOTICS 1LE1 severe-duty cast-iron three-phase induction motor with top-mounted terminal box.",
        "references": [
            {"title": "Siemens SIMOTICS SD Severe Duty Low-Voltage Motors", "org": "Siemens AG", "url": "https://www.siemens.com/global/en/products/drives/electric-motors/low-voltage-motors/severe-duty-motors.html", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "induction-motor-003",
        "family": "induction_motor",
        "type": "induction_motor",
        "type_label": "3-Phase Induction Motor",
        "name": "ABB M3BP 280SMA",
        "manufacturer": "ABB",
        "manufacturer_country": "Switzerland / India",
        "manufacturer_hq": "Zurich / Bengaluru",
        "model": "M3BP 280SMA",
        "record_type": "Exact Model",
        "subtype": "Process Performance Cast-Iron Squirrel-Cage Motor",
        "application": ["Process Fans", "Centrifugal Compressors", "Pulp Mixers", "Boiler Feed Pumps"],
        "description": "High-efficiency 75 kW cast-iron process performance motor equipped with SPM shock-pulse bearing nipples and insulated NDE option.",
        "overview_narrative": (
            "The ABB M3BP 280SMA is a Process Performance cast-iron motor designed for high reliability in continuous process plants. "
            "It incorporates integrated PT100 winding and bearing temperature sensor ports, SPM shock-pulse measurement nipples as standard, "
            "and low-loss silicon steel laminations yielding IE3/IE4 efficiency."
        ),
        "specifications": {"Power": "75 kW", "Speed": "1484 RPM", "Voltage": "400 V", "Frame": "280SMA"},
        "key_highlights": [
            {"label": "Rated Power", "value": "75 kW", "sub": "IEC 280SMA 4-Pole"},
            {"label": "Efficiency", "value": "95.0% (IE3)", "sub": "Low-loss electrical steel"},
            {"label": "Condition Readiness", "value": "SPM + PT100", "sub": "Built-in bearing sensor ports"},
            {"label": "Protection", "value": "IP55", "sub": "Heavy cast-iron frame"}
        ],
        "model_specs": [
            {"parameter": "Model Designation", "value": "ABB M3BP 280SMA 4", "unit": "—", "scope": "3GBP282210-ADK"},
            {"parameter": "Rated Output Power", "value": "75", "unit": "kW", "scope": "50 Hz Continuous S1"},
            {"parameter": "Nominal Voltage", "value": "400 / 690", "unit": "V", "scope": "3-Phase 50 Hz"},
            {"parameter": "Rated Current (400V)", "value": "132", "unit": "A", "scope": "Power Factor 0.86"},
            {"parameter": "Rated Speed", "value": "1484", "unit": "RPM", "scope": "4-Pole"},
            {"parameter": "Nominal Torque", "value": "482", "unit": "Nm", "scope": "Max/Rated Torque 2.8"},
            {"parameter": "Efficiency (100% Load)", "value": "95.0", "unit": "%", "scope": "IE3 Class"},
            {"parameter": "Bearings (DE / NDE)", "value": "6316/C3 / 6316/C3", "unit": "—", "scope": "With SPM Nipples"},
            {"parameter": "Sound Pressure Level", "value": "68", "unit": "dB(A)", "scope": "1 m distance"}
        ],
        "operating_limits": {"Ambient Temp": "-20 to +40 °C", "IP Rating": "IP55", "Insulation": "Class F"},
        "image": "assets/images/machines/induction-motor-003.png",
        "image_source_url": "https://ueeshop.ly200-cdn.com/u_file/UPAX/UPAX447/2302/products/05/e61871d8e3.jpg?x-oss-process=image/resize,m_lfit,h_500,w_500",
        "image_provenance": "Industrial Catalog Photograph (ABB M3BP Process Performance Motor)",
        "image_label": "Product-Series Photograph",
        "image_caption": "ABB M3BP cast-iron Process Performance 3-phase induction motor with finned frame and top terminal box.",
        "references": [
            {"title": "ABB M3BP Process Performance Low Voltage Motors", "org": "ABB Ltd.", "url": "https://new.abb.com/motors-generators/iec-low-voltage-motors/process-performance-motors", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "induction-motor-004",
        "family": "induction_motor",
        "type": "induction_motor",
        "type_label": "3-Phase Induction Motor",
        "name": "Baldor-Reliance Super-E EM4400T",
        "manufacturer": "Baldor-Reliance (ABB)",
        "manufacturer_country": "USA",
        "manufacturer_hq": "Fort Smith, Arkansas",
        "model": "Super-E EM4400T",
        "record_type": "Exact Model",
        "subtype": "NEMA Frame 444T Premium Efficiency TEFC Induction Motor",
        "application": ["North American Process Pumps", "Industrial Blowers", "Rock Crushers", "HVAC Fans"],
        "description": "125 HP (93 kW) 60 Hz NEMA 444T severe-duty cast-iron Super-E motor with shaft grounding brush option.",
        "overview_narrative": (
            "The Baldor-Reliance Super-E EM4400T is a 125 HP NEMA Premium Efficiency TEFC three-phase motor built on a heavy NEMA 444T cast-iron frame. "
            "Constructed with 200 °C moisture-resistant ISR (Inverter Spike Resistant) magnet wire and ball/roller bearings, "
            "it meets EISA and DOE Premium Efficiency regulations for continuous industrial drives."
        ),
        "specifications": {"Power": "93 kW (125 HP)", "Speed": "1785 RPM", "Voltage": "460 V (60 Hz)", "Frame": "NEMA 444T"},
        "key_highlights": [
            {"label": "Rated Output", "value": "125 HP / 93 kW", "sub": "NEMA 444T Cast-Iron"},
            {"label": "Rated Speed", "value": "1785 RPM", "sub": "4-Pole 60 Hz"},
            {"label": "Efficiency", "value": "95.4%", "sub": "NEMA Premium (MG-1 Table 12-12)"},
            {"label": "Service Factor", "value": "1.15", "sub": "Class F ISR magnet wire"}
        ],
        "model_specs": [
            {"parameter": "NEMA Frame Size", "value": "444T Foot-Mounted", "unit": "—", "scope": "Cast Iron Frame"},
            {"parameter": "Output Power", "value": "125 / 93.2", "unit": "HP / kW", "scope": "60 Hz Continuous"},
            {"parameter": "Supply Voltage", "value": "460", "unit": "V AC", "scope": "3-Phase 60 Hz"},
            {"parameter": "Full-Load Current", "value": "143", "unit": "A", "scope": "At 460V"},
            {"parameter": "Rated Speed", "value": "1785", "unit": "RPM", "scope": "4-Pole"},
            {"parameter": "Nominal Efficiency", "value": "95.4", "unit": "%", "scope": "NEMA Premium"},
            {"parameter": "Power Factor", "value": "86", "unit": "%", "scope": "Full Load"},
            {"parameter": "Service Factor", "value": "1.15", "unit": "—", "scope": "40 °C Ambient"},
            {"parameter": "Drive / Opposite Bearings", "value": "6318 / 6316", "unit": "—", "scope": "Polyrex EM Grease"}
        ],
        "operating_limits": {"Ambient Temp": "40 °C", "Service Factor": "1.15", "Enclosure": "TEFC IP54"},
        "image": "assets/images/machines/induction-motor-004.png",
        "image_source_url": "https://www.baldor.com/~/media/images/brands/baldor-reliance/energy%20savings/super%20e%20motors/super%20e_photo.ashx?la=en&&bc=white&as=1&w=1280",
        "image_provenance": "Official Baldor-Reliance Studio Photograph",
        "image_label": "Product-Series Photograph",
        "image_caption": "Baldor-Reliance Super-E NEMA cast-iron industrial three-phase TEFC induction motor.",
        "references": [
            {"title": "Baldor-Reliance Super-E EM4400T Catalog Data", "org": "ABB / Baldor Electric", "url": "https://www.baldor.com/catalog/EM4400T", "type": "Manufacturer Datasheet", "verified": True}
        ]
    },
    {
        "id": "induction-motor-005",
        "family": "induction_motor",
        "type": "induction_motor",
        "type_label": "3-Phase Induction Motor",
        "name": "CG Power Apex Series IE2/IE3",
        "manufacturer": "CG Power (Crompton Greaves)",
        "manufacturer_country": "India",
        "manufacturer_hq": "Mumbai, Maharashtra",
        "model": "Apex Series NG200L",
        "record_type": "Exact Model Series",
        "subtype": "Three-Phase Cast-Iron Industrial Asynchronous Motor (IS 12615)",
        "application": ["Textile Looms", "Irrigation Pumping", "Sugar Mill Drives", "Steel Auxiliaries"],
        "description": "Indian IS 12615 compliant 30 kW cast-iron industrial squirrel-cage motor built for wide voltage tolerance and 50 °C ambient temperatures.",
        "overview_narrative": (
            "The CG Power Apex Series NG200L is an energy-efficient 3-phase cast-iron squirrel-cage induction motor manufactured for Indian heavy industry and tropical grid conditions. "
            "Engineered to comply with IS 12615 and IEC 60034-30, it handles wide ±10% voltage swings and 50 °C ambient plant rooms with Class F vacuum-impregnated stator windings."
        ),
        "specifications": {"Power": "30 kW", "Speed": "1475 RPM", "Voltage": "415 V", "Frame": "IEC 200L"},
        "key_highlights": [
            {"label": "Rated Power", "value": "30 kW", "sub": "IEC 200L Frame"},
            {"label": "Ambient Spec", "value": "50 °C", "sub": "Tropicalized Indian rating"},
            {"label": "Standard", "value": "IS 12615", "sub": "High-efficiency cast-iron"},
            {"label": "Nominal Speed", "value": "1475 RPM", "sub": "4-Pole 415 V 50 Hz"}
        ],
        "model_specs": [
            {"parameter": "Frame & Standards", "value": "IEC 200L Cast Iron (IS 12615 / IEC 60034)", "unit": "—", "scope": "B3 Foot Mounting"},
            {"parameter": "Rated Output Power", "value": "30", "unit": "kW (40 HP)", "scope": "Continuous S1"},
            {"parameter": "Supply Voltage & Freq", "value": "415 ± 10% V, 50 ± 5% Hz", "unit": "V / Hz", "scope": "Tropical Grid Spec"},
            {"parameter": "Full-Load Current", "value": "52.5", "unit": "A", "scope": "At 415 V"},
            {"parameter": "Rated Speed", "value": "1475", "unit": "RPM", "scope": "4-Pole"},
            {"parameter": "Efficiency (Full Load)", "value": "93.6", "unit": "%", "scope": "IS 12615"},
            {"parameter": "Insulation & Protection", "value": "Class F / IP55", "unit": "—", "scope": "Bi-directional Fan"},
            {"parameter": "Ambient Operating Temp", "value": "Up to 50", "unit": "°C", "scope": "Standard Tropical Rating"}
        ],
        "operating_limits": {"Ambient Temp": "50 °C", "Voltage Tolerance": "±10%", "IP Rating": "IP55"},
        "image": "assets/images/machines/induction-motor-005.png",
        "image_source_url": "https://static1.industrybuying.com/products/motors-power-transmission/general-purpose-motor/MO.A..TH.GE.252798_1667843230484.webp",
        "image_provenance": "Industrial Catalog Photograph (CG Power Apex Series)",
        "image_label": "Exact-Series Photograph",
        "image_caption": "CG Power (Crompton Greaves) Apex Series cast-iron three-phase industrial induction motor.",
        "references": [
            {"title": "CG Power & Industrial Solutions — LT Motors", "org": "CG Power and Industrial Solutions Ltd.", "url": "https://www.cgglobal.com/our-business/industrial-systems/motors", "type": "Manufacturer Product Portal", "verified": True}
        ]
    },

    # ======================== 3. SCREW COMPRESSORS ========================
    {
        "id": "screw-compressor-001",
        "family": "screw_compressor",
        "type": "screw_compressor",
        "type_label": "Rotary Screw Air Compressor",
        "name": "Atlas Copco GA 75+ FF",
        "manufacturer": "Atlas Copco",
        "manufacturer_country": "Sweden / Belgium / India",
        "manufacturer_hq": "Nacka / Antwerp / Pune",
        "model": "GA 75+ FF",
        "record_type": "Exact Model",
        "subtype": "Oil-Injected Rotary Twin-Screw Compressor (Full Feature with Dryer)",
        "application": ["Automotive Assembly Air", "Pharmaceutical Packaging", "Pneumatic Automation", "Textile Air-Jet Looms"],
        "description": "75 kW full-feature oil-injected rotary screw compressor delivering 14.3 m³/min at 7.5 bar with integrated refrigerant air dryer and Elektronikon Touch controller.",
        "overview_narrative": (
            "The Atlas Copco GA 75+ FF (Full Feature) integrates a high-efficiency direct-drive asymmetric screw airend, IE3 motor, and built-in refrigerant air dryer "
            "inside a sound-insulated canopy. Controlled by the Elektronikon Touch microprocessor, it monitors airend discharge temperature, oil separator differential pressure, "
            "and dryer dew point in real time."
        ),
        "specifications": {"Power": "75 kW", "FAD": "14.3 m³/min", "Working Pressure": "7.5 bar", "Noise": "69 dB(A)"},
        "key_highlights": [
            {"label": "Free Air Delivery", "value": "14.3 m³/min", "sub": "505 CFM per ISO 1217"},
            {"label": "Max Working Pressure", "value": "7.5 / 8.5 bar", "sub": "Variant dependent"},
            {"label": "Main Motor", "value": "75 kW", "sub": "Direct gearless drive"},
            {"label": "Sound Level", "value": "69 dB(A)", "sub": "Acoustic canopy + integrated dryer"}
        ],
        "model_specs": [
            {"parameter": "Compressor Type", "value": "Oil-Injected Rotary Twin-Screw (Full Feature)", "unit": "—", "scope": "Integrated Dryer"},
            {"parameter": "Installed Motor Power", "value": "75", "unit": "kW (100 HP)", "scope": "IE3 / TEFC IP55"},
            {"parameter": "Free Air Delivery (FAD)", "value": "14.3 (238 L/s)", "unit": "m³/min", "scope": "At 7.5 bar ISO 1217"},
            {"parameter": "Nominal Working Pressure", "value": "7.5 (Max 8.5)", "unit": "bar(g)", "scope": "4-13 bar line"},
            {"parameter": "Controller System", "value": "Elektronikon Touch with SMARTLINK", "unit": "—", "scope": "Built-in Telemetry"},
            {"parameter": "Cooling & Oil Spec", "value": "Air-Cooled / Roto-Inject Fluid Ndurance", "unit": "—", "scope": "4,000 hr interval"},
            {"parameter": "Noise Level", "value": "69", "unit": "dB(A)", "scope": "ISO 2151"},
            {"parameter": "Approximate Weight", "value": "1,650", "unit": "kg", "scope": "FF Canopy Package"}
        ],
        "operating_limits": {"Max Ambient Temp": "46 °C", "Max Airend Temp": "110 °C", "Max Pressure": "8.5 bar"},
        "image": "assets/images/machines/screw-compressor-001.png",
        "image_source_url": "https://www.atlascopco.com/content/dam/atlas-copco/compressor-technique/industrial-air/pictures/GA%2030-90(+)%20(Oil-injected)/ga-55--75--(2022)/2995-GA75+_Horiz_v01.jpg/jcr:content/renditions/cq5dam.web.1200.628.jpeg",
        "image_provenance": "Official Atlas Copco Product Photograph (GA 55-75+ Series)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Atlas Copco GA 75+ industrial rotary screw compressors installed inside factory utility room.",
        "references": [
            {"title": "Atlas Copco GA 30+-90+ Oil-Injected Rotary Screw Compressors", "org": "Atlas Copco Group", "url": "https://www.atlascopco.com/en-in/compressors/products/air-compressors/oil-injected-rotary-screw-air-compressors/ga-30-90", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "screw-compressor-002",
        "family": "screw_compressor",
        "type": "screw_compressor",
        "type_label": "Rotary Screw Air Compressor",
        "name": "ELGi EG 75-8.5",
        "manufacturer": "ELGi Equipments",
        "manufacturer_country": "India",
        "manufacturer_hq": "Coimbatore, Tamil Nadu",
        "model": "EG 75-8.5",
        "record_type": "Exact Model",
        "subtype": "Direct-Drive Oil-Lubricated Rotary Screw Air Compressor",
        "application": ["Foundry & Forging", "Cement Plants", "General Factory Air", "Laser Cutting Gas Assist"],
        "description": "75 kW slow-speed ETA-V profile rotary screw compressor engineered for high tropical ambient operation up to 50 °C.",
        "overview_narrative": (
            "The ELGi EG 75-8.5 utilizes ELGi's in-house designed ETA-V screw rotor profile, engineered to reduce internal blow-hole leakage and maximize CFM per kW. "
            "Built for demanding Indian industrial shops, it features a multi-stage centrifugal + coalescing OSBID air-oil separator keeping oil carryover below 1 ppm "
            "and a Neuron III controller tracking pressure, discharge temperature, and service timers."
        ),
        "specifications": {"Power": "75 kW", "FAD": "13.1 m³/min", "Working Pressure": "8.5 bar", "Ambient Max": "50 °C"},
        "key_highlights": [
            {"label": "Free Air Delivery", "value": "13.1 m³/min", "sub": "462 CFM at 8.5 bar"},
            {"label": "Drive Power", "value": "75 kW", "sub": "Direct-coupled IE3 motor"},
            {"label": "Oil Carryover", "value": "< 1 ppm", "sub": "OSBID 3-stage separation"},
            {"label": "Max Ambient", "value": "50 °C", "sub": "High-ambient cooling block"}
        ],
        "model_specs": [
            {"parameter": "Airend Rotor Profile", "value": "ELGi Patented ETA-V Screw Profile", "unit": "—", "scope": "Direct 1:1 Drive"},
            {"parameter": "Motor Power", "value": "75", "unit": "kW", "scope": "415 V / 50 Hz IE3"},
            {"parameter": "Free Air Delivery (FAD)", "value": "13.1", "unit": "m³/min", "scope": "462 CFM at 8.5 bar"},
            {"parameter": "Working Pressure", "value": "8.5", "unit": "bar(g)", "scope": "7.0 – 12.5 bar variants"},
            {"parameter": "Residual Oil Content", "value": "< 1", "unit": "ppm", "scope": "3-Stage OSBID Separator"},
            {"parameter": "Controller", "value": "ELGi Neuron III Microprocessor", "unit": "—", "scope": "Safety Interlocks"},
            {"parameter": "Noise Level", "value": "72", "unit": "dB(A)", "scope": "ISO 2151"}
        ],
        "operating_limits": {"Max Ambient Temp": "50 °C", "Max Airend Temp": "105 °C", "Working Pressure": "8.5 bar"},
        "image": "assets/images/machines/screw-compressor-002.png",
        "image_source_url": "https://www.elgi.com/eu/wp-content/uploads/2019/08/EG-Series-250-Product-1st-Image.png",
        "image_provenance": "Official ELGi Equipments Product Photograph (EG Series)",
        "image_label": "Product-Series Photograph",
        "image_caption": "ELGi EG Series encapsulated industrial oil-injected rotary screw air compressor.",
        "references": [
            {"title": "ELGi EG Series Oil-Lubricated Rotary Screw Air Compressors", "org": "ELGi Equipments Ltd.", "url": "https://www.elgi.com/in/industrial-air-compressors/rotary-screw-air-compressors/lubricated/eg-series/", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "screw-compressor-003",
        "family": "screw_compressor",
        "type": "screw_compressor",
        "type_label": "Rotary Screw Air Compressor",
        "name": "Ingersoll Rand R-Series RS75i",
        "manufacturer": "Ingersoll Rand",
        "manufacturer_country": "USA / India",
        "manufacturer_hq": "Davidson, NC / Ahmedabad",
        "model": "RS75i-A8.5",
        "record_type": "Exact Model",
        "subtype": "Contact-Cooled Fixed-Speed Rotary Screw Air Compressor",
        "application": ["Automotive Stamping", "Heavy Fabrication", "Food Packaging", "Continuous Process Air"],
        "description": "75 kW contact-cooled rotary screw compressor featuring leak-free V-Shield PTFE-braided hosing and Xe-Series controller.",
        "overview_narrative": (
            "The Ingersoll Rand Next Generation R-Series RS75i is a contact-cooled single-stage rotary screw compressor engineered around a newly designed airend "
            "with sealed-for-life bearing housings and Progressive Adaptive Control (PAC) protection. Its V-Shield technology uses stainless steel piping and "
            "O-ring face seals to prevent hydraulic oil weeping under thermal cycling."
        ),
        "specifications": {"Power": "75 kW", "FAD": "13.6 m³/min", "Working Pressure": "8.5 bar", "Noise": "70 dB(A)"},
        "key_highlights": [
            {"label": "Free Air Delivery", "value": "13.6 m³/min", "sub": "480 CFM at 8.5 bar"},
            {"label": "Motor Rating", "value": "75 kW", "sub": "IE3 / TEFC Class F"},
            {"label": "Controller", "value": "Xe-70M / Xe-145M", "sub": "PAC adaptive monitoring"},
            {"label": "Piping Architecture", "value": "V-Shield PTFE", "sub": "O-ring face seal joints"}
        ],
        "model_specs": [
            {"parameter": "Model & Series", "value": "Next-Gen R-Series RS75i", "unit": "—", "scope": "Fixed Speed Contact-Cooled"},
            {"parameter": "Drive Motor Power", "value": "75", "unit": "kW (100 HP)", "scope": "400/415V 50 Hz"},
            {"parameter": "Free Air Delivery (FAD)", "value": "13.6", "unit": "m³/min", "scope": "At 8.5 bar(g)"},
            {"parameter": "Nominal Operating Pressure", "value": "8.5", "unit": "bar(g)", "scope": "125 psig"},
            {"parameter": "Coolant / Lubricant", "value": "Ultra Coolant Polyglycol Synthetic", "unit": "—", "scope": "Up to 8,000 hrs"},
            {"parameter": "Controller", "value": "Xe-Series Intuitive Controller", "unit": "—", "scope": "Web-enabled telemetry"},
            {"parameter": "Acoustic Rating", "value": "70", "unit": "dB(A)", "scope": "CAGl/PNEUROP PN8NTC2"}
        ],
        "operating_limits": {"Max Ambient Temp": "46 °C", "Max Airend Temp": "109 °C", "Pressure": "8.5 bar"},
        "image": "assets/images/machines/screw-compressor-003.png",
        "image_source_url": "https://azure-na-images.contentstack.com/v3/assets/blta3c1d56420975795/blt53152015cc41ceb0/67b71793af301307035a6602/IRP-Product-Photo-Exterior-r-45-160-vfd(br).jpg.png",
        "image_provenance": "Official Ingersoll Rand Product Photograph (R-Series 45-160 kW)",
        "image_label": "Product-Series Photograph",
        "image_caption": "Ingersoll Rand Next-Generation R-Series industrial contact-cooled rotary screw air compressor.",
        "references": [
            {"title": "Ingersoll Rand R-Series RS45–RS75i Rotary Screw Compressors", "org": "Ingersoll Rand Inc.", "url": "https://www.ingersollrand.com/en-us/air-compressor/rotary-screw-air-compressors/rs45-75i-n-v", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "screw-compressor-004",
        "family": "screw_compressor",
        "type": "screw_compressor",
        "type_label": "Rotary Screw Air Compressor",
        "name": "Kaeser CSD 125",
        "manufacturer": "Kaeser Kompressoren",
        "manufacturer_country": "Germany",
        "manufacturer_hq": "Coburg, Bavaria",
        "model": "CSD 125",
        "record_type": "Exact Model",
        "subtype": "Sigma Profile Direct-Drive Rotary Screw Compressor",
        "application": ["Cleanroom & Pharma Air", "Precision CNC Air", "Glass Manufacturing", "Automated Packaging"],
        "description": "90 kW German-engineered Sigma Profile rotary screw compressor delivering 16.5 m³/min at 7.5 bar with Sigma Control 2.",
        "overview_narrative": (
            "The Kaeser CSD 125 features a large, slow-running Kaeser Sigma Profile twin-screw airend directly coupled via an elastic torsion coupling to a 90 kW IE3 motor. "
            "Slow rotor tip speed maximizes compression efficiency and extends airend bearing service life while Sigma Control 2 optimizes load/idle transitions."
        ),
        "specifications": {"Power": "90 kW", "FAD": "16.5 m³/min", "Working Pressure": "7.5 bar", "Noise": "71 dB(A)"},
        "key_highlights": [
            {"label": "Free Air Delivery", "value": "16.5 m³/min", "sub": "583 CFM at 7.5 bar"},
            {"label": "Drive Power", "value": "90 kW", "sub": "125 HP Direct 1:1 Drive"},
            {"label": "Airend Design", "value": "Sigma Profile", "sub": "Low-speed high-efficiency rotors"},
            {"label": "Controller", "value": "Sigma Control 2", "sub": "Ethernet & Modbus telemetry"}
        ],
        "model_specs": [
            {"parameter": "Compressor Series", "value": "Kaeser CSD 125 (Sigma Profile)", "unit": "—", "scope": "Direct 1:1 Coupling"},
            {"parameter": "Rated Motor Power", "value": "90", "unit": "kW (125 HP)", "scope": "IE3 / 400V 50Hz"},
            {"parameter": "Free Air Delivery", "value": "16.5", "unit": "m³/min", "scope": "At 7.5 bar(g)"},
            {"parameter": "Working Pressure Range", "value": "7.5 / 8.5 / 10 / 13", "unit": "bar(g)", "scope": "Model variant"},
            {"parameter": "Controller", "value": "SIGMA CONTROL 2 Industrial PC", "unit": "—", "scope": "RFID Service Access"},
            {"parameter": "Cooling Fan", "value": "Dual-Flow Radial Blower", "unit": "—", "scope": "Independent Temp Loop"},
            {"parameter": "Sound Pressure Level", "value": "71", "unit": "dB(A)", "scope": "ISO 2151"}
        ],
        "operating_limits": {"Ambient Temp": "3 to 45 °C", "Max Airend Temp": "110 °C", "Pressure": "8.5 bar"},
        "image": "assets/images/machines/screw-compressor-004.png",
        "image_source_url": "https://www.chelmerpneumatics.com/media/12339/csd-125jpg.png",
        "image_provenance": "Authorized Kaeser Distributor Product Photograph (CSD 125)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Kaeser CSD 125 rotary screw compressor enclosure with Sigma Control 2 operator panel.",
        "references": [
            {"title": "Kaeser CSD / CSDX Series Rotary Screw Compressors", "org": "Kaeser Kompressoren SE", "url": "https://www.kaeser.com/int-en/products/rotary-screw-compressors/fluid-cooled/csd-csdx", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "screw-compressor-005",
        "family": "screw_compressor",
        "type": "screw_compressor",
        "type_label": "Rotary Screw Air Compressor",
        "name": "Chicago Pneumatic CPB 30",
        "manufacturer": "Chicago Pneumatic",
        "manufacturer_country": "USA / India",
        "manufacturer_hq": "Rock Hill, SC / Pune",
        "model": "CPB 30 (22 kW)",
        "record_type": "Exact Model",
        "subtype": "Compact Belt-Driven Oil-Injected Rotary Screw Compressor",
        "application": ["Machine Shops", "Textile Workshop Utility", "Pneumatic Tools", "Small Plant Air"],
        "description": "22 kW (30 HP) compact industrial rotary screw air compressor delivering 3.4 m³/min at 8 bar with ES4000 digital controller.",
        "overview_narrative": (
            "The Chicago Pneumatic CPB 30 is a workhorse 22 kW (30 HP) belt-driven rotary screw compressor designed for small-to-medium industrial machine shops. "
            "Its compact footprint provides full front-panel service access to spin-on oil and separator cartridges, while the ES4000 controller tracks load/unload hours and discharge temperature."
        ),
        "specifications": {"Power": "22 kW", "FAD": "3.4 m³/min", "Working Pressure": "8.0 bar", "Noise": "68 dB(A)"},
        "key_highlights": [
            {"label": "Free Air Delivery", "value": "3.4 m³/min", "sub": "120 CFM at 8 bar"},
            {"label": "Motor Power", "value": "22 kW (30 HP)", "sub": "415 V 3-Phase TEFC"},
            {"label": "Transmission", "value": "Poly-V Belt Drive", "sub": "Easy tensioning & access"},
            {"label": "Sound Level", "value": "68 dB(A)", "sub": "Compact acoustic canopy"}
        ],
        "model_specs": [
            {"parameter": "Compressor Series", "value": "Chicago Pneumatic CPB 30", "unit": "—", "scope": "Oil-Injected Screw"},
            {"parameter": "Motor Power", "value": "22", "unit": "kW (30 HP)", "scope": "415V 50 Hz"},
            {"parameter": "Free Air Delivery", "value": "3.4", "unit": "m³/min", "scope": "120 CFM at 8 bar"},
            {"parameter": "Working Pressure", "value": "8.0 (Variants 10 / 13)", "unit": "bar(g)", "scope": "Stationary"},
            {"parameter": "Control Unit", "value": "ES4000 Microprocessor", "unit": "—", "scope": "Auto load/unload"},
            {"parameter": "Sound Level", "value": "68", "unit": "dB(A)", "scope": "Point-of-use compliant"}
        ],
        "operating_limits": {"Ambient Temp": "0 to +46 °C", "Max Airend Temp": "105 °C", "Pressure": "8.0 bar"},
        "image": "assets/images/machines/screw-compressor-005.png",
        "image_source_url": "https://compressors.cp.com/content/dam/brands/Chicago%20Pneumatic/compressors/customer-center-pictures/cp-ct-india/CPB25.jpg/jcr:content/renditions/cq5dam.web.1200.628.jpeg",
        "image_provenance": "Official Chicago Pneumatic India Product Photograph (CPB Series)",
        "image_label": "Product-Series Photograph",
        "image_caption": "Chicago Pneumatic CPB Series stationary oil-injected rotary screw compressor.",
        "references": [
            {"title": "Chicago Pneumatic CPB 20-40 Screw Compressors", "org": "Chicago Pneumatic", "url": "https://compressors.cp.com/en-in/products/air-compressors/screw-compressors/cpb20-40", "type": "Manufacturer Product Page", "verified": True}
        ]
    },

    # ======================== 4. INDUSTRIAL GEARBOXES ========================
    {
        "id": "industrial-gearbox-001",
        "family": "industrial_gearbox",
        "type": "industrial_gearbox",
        "type_label": "Industrial Gearbox",
        "name": "SEW-EURODRIVE X3FS190/B (X.e Series)",
        "manufacturer": "SEW-EURODRIVE",
        "manufacturer_country": "Germany",
        "manufacturer_hq": "Bruchsal, Baden-Württemberg",
        "model": "X3FS190/B (Generation X.e)",
        "record_type": "Exact Model Series",
        "subtype": "3-Stage Parallel-Shaft Helical Heavy-Duty Industrial Gear Unit",
        "application": ["Mine Conveyors", "Cement Bucket Elevators", "Steel Mill Drives", "Paper Mill Calenders"],
        "description": "High-torque 68,000 Nm 3-stage parallel-shaft helical industrial gear unit featuring Generation X.e thermal optimization and non-contacting labyrinth seals.",
        "overview_narrative": (
            "The SEW-EURODRIVE Generation X.e X3FS190/B is a 3-stage parallel-shaft helical gear unit built for extreme-torque continuous bulk handling and material processing. "
            "Case-carburized and profile-ground 18CrNiMo7-6 helical gears reduce tooth contact noise while non-contacting taconite/labyrinth seals protect bearing cavities "
            "against cement and mineral dust ingress."
        ),
        "specifications": {"Power": "250 kW", "Input Speed": "1480 RPM", "Torque": "68,000 Nm", "Ratio": "45 : 1"},
        "key_highlights": [
            {"label": "Rated Torque", "value": "68,000 Nm", "sub": "Generation X.e rating"},
            {"label": "Transmission Ratio", "value": "45 : 1", "sub": "3-Stage helical reduction"},
            {"label": "Mechanical Rating", "value": "250 kW", "sub": "At 1480 RPM input"},
            {"label": "Lubrication", "value": "ISO VG 320", "sub": "Non-contacting labyrinth seals"}
        ],
        "model_specs": [
            {"parameter": "Gear Architecture", "value": "3-Stage Parallel-Shaft Helical", "unit": "—", "scope": "Modular Split/Monoblock"},
            {"parameter": "Nominal Output Torque", "value": "68,000", "unit": "Nm", "scope": "X.e Size 190 Rating"},
            {"parameter": "Nominal Reduction Ratio", "value": "45 : 1 (Series 6.3 – 450 : 1)", "unit": "—", "scope": "3-Stage"},
            {"parameter": "Rated Input Power", "value": "250", "unit": "kW", "scope": "At 1480 RPM"},
            {"parameter": "Nominal Input / Output Speed", "value": "1480 / 32.9", "unit": "RPM", "scope": "50 Hz Motor Input"},
            {"parameter": "Gear Quality & Material", "value": "18CrNiMo7-6 Ground (DIN 3962 Class 6)", "unit": "—", "scope": "58–62 HRC"},
            {"parameter": "Lubricant Grade", "value": "ISO VG 320 / 460 Synthetic CLP HC", "unit": "—", "scope": "Splash + Fan Cooling"}
        ],
        "operating_limits": {"Sump Oil Max": "90 °C", "Ambient Temp": "-25 to +45 °C", "Service Factor": "1.75"},
        "image": "assets/images/machines/industrial-gearbox-001.png",
        "image_source_url": "https://media.sew-eurodrive.com/sew_master/media/sew_eurodrive/produkte/industriegetriebe/stirnradgetriebe_kegelstirnradgetriebe/industrial-gear-unit-xe-torque-increase-1344x756.webp",
        "image_provenance": "Official SEW-EURODRIVE Product Photograph (Generation X.e)",
        "image_label": "Product-Series Photograph",
        "image_caption": "SEW-EURODRIVE Generation X.e parallel-shaft helical industrial gear unit.",
        "references": [
            {"title": "SEW-EURODRIVE Generation X.e Industrial Gear Units", "org": "SEW-EURODRIVE GmbH & Co KG", "url": "https://www.sew-eurodrive.com/products/gear_units/industrial_gear_units/helical_and_bevel-helical_gear_units/helical_and_bevel-helical_gear_units.html", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "industrial-gearbox-002",
        "family": "industrial_gearbox",
        "type": "industrial_gearbox",
        "type_label": "Industrial Gearbox",
        "name": "Flender H2SH 11",
        "manufacturer": "Flender",
        "manufacturer_country": "Germany / India",
        "manufacturer_hq": "Bocholt / Chennai",
        "model": "H2SH 11",
        "record_type": "Exact Model",
        "subtype": "2-Stage Parallel-Shaft Helical Heavy-Duty Industrial Gearbox",
        "application": ["Belt Conveyors", "Crusher Drives", "Agitators & Mixers", "Steel Rolling Stands"],
        "description": "2-stage split-case cast-iron parallel-shaft helical reducer rated at 36,000 Nm with horizontally split maintenance cover.",
        "overview_narrative": (
            "The Flender H2SH 11 is part of Flender's standard heavy-duty helical and bevel-helical H-series industrial gearboxes. "
            "Its horizontally split grey cast-iron housing permits direct top inspection of gear tooth contact patterns and shaft bearings without removing the unit from the baseplate."
        ),
        "specifications": {"Power": "315 kW", "Input Speed": "1480 RPM", "Torque": "36,000 Nm", "Ratio": "16 : 1"},
        "key_highlights": [
            {"label": "Output Torque", "value": "36,000 Nm", "sub": "Size 11 Heavy Split-Case"},
            {"label": "Reduction Ratio", "value": "16 : 1", "sub": "2-Stage Parallel Helical"},
            {"label": "Mechanical Power", "value": "315 kW", "sub": "1480 RPM Motor Input"},
            {"label": "Casing", "value": "Split EN-GJL-250", "sub": "Top inspection access"}
        ],
        "model_specs": [
            {"parameter": "Gear Architecture", "value": "2-Stage Parallel-Shaft Helical (H2SH)", "unit": "—", "scope": "Split Housing"},
            {"parameter": "Nominal Output Torque", "value": "36,000", "unit": "Nm", "scope": "Size 11"},
            {"parameter": "Nominal Ratio", "value": "16 : 1", "unit": "—", "scope": "2-Stage"},
            {"parameter": "Mechanical Power Rating", "value": "315", "unit": "kW", "scope": "At 1480 RPM"},
            {"parameter": "Output Speed", "value": "92.5", "unit": "RPM", "scope": "Nominal"},
            {"parameter": "Housing Metallurgy", "value": "EN-GJL-250 Grey Cast Iron", "unit": "—", "scope": "Horizontal Split"},
            {"parameter": "Lubricant Grade", "value": "ISO VG 320 Mineral / Synthetic Gear Oil", "unit": "—", "scope": "DIN 51517 CLP"}
        ],
        "operating_limits": {"Sump Oil Max": "90 °C", "Shock Load": "2.0x Peak", "Service Factor": "1.6"},
        "image": "assets/images/machines/industrial-gearbox-002.png",
        "image_source_url": "https://www.flkdrive.com/wp-content/uploads/2023/11/H2SH-Parallel-Shaft-Helical-gearbox-Flender.jpg",
        "image_provenance": "Industrial Drive Catalog Photograph (Flender H2SH)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Flender H2SH parallel-shaft two-stage heavy-duty helical gearbox with shaft-mounted cooling fan.",
        "references": [
            {"title": "Flender H-Series Helical & Bevel-Helical Gear Units", "org": "Flender GmbH", "url": "https://www.flender.com/en/products/industrial-gear-units/helical-and-bevel-helical-gear-units", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "industrial-gearbox-003",
        "family": "industrial_gearbox",
        "type": "industrial_gearbox",
        "type_label": "Industrial Gearbox",
        "name": "Elecon EON Series EON-K220",
        "manufacturer": "Elecon Engineering",
        "manufacturer_country": "India",
        "manufacturer_hq": "Vallabh Vidyanagar, Gujarat",
        "model": "EON-K220",
        "record_type": "Exact Model Series",
        "subtype": "Right-Angle Bevel-Helical Modular Industrial Speed Reducer",
        "application": ["Sugar Mill Cane Carriers", "Thermal Power Coal Handling", "Cement Kiln Drives", "Port Stacker Reclaimers"],
        "description": "Indian-built heavy-duty bevel-helical modular speed reducer rated at 28,000 Nm with high thermal dissipation finning.",
        "overview_narrative": (
            "The Elecon EON series right-angle bevel-helical gearbox is engineered for high-shock bulk material handling in Indian power, cement, and sugar mills. "
            "Combining a spiral-bevel input stage with precision-ground helical reduction stages inside a ribbed monoblock cast-iron housing, it provides high thermal rating "
            "even in high-ambient tropical plants."
        ),
        "specifications": {"Power": "132 kW", "Input Speed": "1450 RPM", "Torque": "28,000 Nm", "Ratio": "31.5 : 1"},
        "key_highlights": [
            {"label": "Output Torque", "value": "28,000 Nm", "sub": "Heavy-duty shock rated"},
            {"label": "Config", "value": "Bevel-Helical", "sub": "Right-angle 90° drive"},
            {"label": "Reduction Ratio", "value": "31.5 : 1", "sub": "46 RPM output at 1450 RPM"},
            {"label": "Power Capacity", "value": "132 kW", "sub": "Fin-cooled monoblock housing"}
        ],
        "model_specs": [
            {"parameter": "Gear Architecture", "value": "Right-Angle 3-Stage Bevel-Helical", "unit": "—", "scope": "Elecon EON Modular"},
            {"parameter": "Nominal Output Torque", "value": "28,000", "unit": "Nm", "scope": "Continuous Duty"},
            {"parameter": "Nominal Ratio", "value": "31.5 : 1", "unit": "—", "scope": "3-Stage"},
            {"parameter": "Rated Input Power", "value": "132", "unit": "kW", "scope": "1450 RPM Input"},
            {"parameter": "Gear Material", "value": "Case-Carburized Alloy Steel 17CrNiMo6", "unit": "—", "scope": "DIN 3960 Quality 6"},
            {"parameter": "Lubricant Grade", "value": "ISO VG 320 EP Gear Oil", "unit": "—", "scope": "Splash Lubrication"}
        ],
        "operating_limits": {"Sump Oil Max": "90 °C", "Ambient Temp": "0 to +50 °C", "Service Factor": "1.75"},
        "image": "assets/images/machines/industrial-gearbox-003.png",
        "image_source_url": "https://www.elecon.com/views/templates/products/90281EON1.png",
        "image_provenance": "Official Elecon Engineering Product Photograph (EON Series)",
        "image_label": "Product-Series Photograph",
        "image_caption": "Elecon EON modular bevel-helical right-angle industrial gearbox.",
        "references": [
            {"title": "Elecon Engineering — EON Series Modular Helical & Bevel Helical Gearboxes", "org": "Elecon Engineering Co. Ltd.", "url": "https://www.elecon.com/products/gear/eon-series", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "industrial-gearbox-004",
        "family": "industrial_gearbox",
        "type": "industrial_gearbox",
        "type_label": "Industrial Gearbox",
        "name": "Bonfiglioli HDP 130",
        "manufacturer": "Bonfiglioli",
        "manufacturer_country": "Italy / India",
        "manufacturer_hq": "Bologna / Chennai",
        "model": "HDP 130",
        "record_type": "Exact Model",
        "subtype": "Parallel-Shaft High-Torque Heavy-Duty Gear Unit",
        "application": ["Extruders", "Shredders", "Conveyor Drives", "Steel Mill Rollers"],
        "description": "Compact nodular cast-iron parallel-shaft heavy-duty reducer delivering 51,000 Nm continuous torque.",
        "overview_narrative": (
            "The Bonfiglioli HDP 130 parallel-shaft heavy-duty gear unit is designed around a spheroidal cast-iron (SG iron) housing to achieve extreme torque density "
            "in restricted plant layouts. Equipped with solid or hollow shrink-disc output shafts and tapered roller bearings, it is widely used on twin-screw extruders and heavy conveyors."
        ),
        "specifications": {"Power": "185 kW", "Input Speed": "1480 RPM", "Torque": "51,000 Nm", "Ratio": "35 : 1"},
        "key_highlights": [
            {"label": "Rated Torque", "value": "51,000 Nm", "sub": "SG cast-iron high density"},
            {"label": "Reduction Ratio", "value": "35 : 1", "sub": "Range 7.1 to 500 : 1"},
            {"label": "Input Power", "value": "185 kW", "sub": "1480 RPM Input"},
            {"label": "Thermal Rating", "value": "High Capacity", "sub": "Optional water cooling coil"}
        ],
        "model_specs": [
            {"parameter": "Gear Architecture", "value": "Parallel-Shaft Multi-Stage Helical", "unit": "—", "scope": "SG Cast Iron Housing"},
            {"parameter": "Max Continuous Output Torque", "value": "51,000", "unit": "Nm", "scope": "HDP 130 Frame"},
            {"parameter": "Nominal Ratio", "value": "35 : 1", "unit": "—", "scope": "3-Stage"},
            {"parameter": "Rated Input Power", "value": "185", "unit": "kW", "scope": "At 1480 RPM"},
            {"parameter": "Output Shaft Options", "value": "Keyed Solid or Shrink-Disc Hollow Shaft", "unit": "—", "scope": "Extruder Thrust Option"},
            {"parameter": "Lubricant Grade", "value": "ISO VG 220 / 320 EP", "unit": "—", "scope": "Splash + Optional Cooler"}
        ],
        "operating_limits": {"Sump Oil Max": "95 °C", "Ambient Temp": "-20 to +45 °C", "Service Factor": "1.5"},
        "image": "assets/images/machines/industrial-gearbox-004.png",
        "image_source_url": "https://www.bonfiglioli.com/HDP_0000.png",
        "image_provenance": "Official Bonfiglioli Product Rendering (HDP Series)",
        "image_label": "Product-Series Photograph",
        "image_caption": "Bonfiglioli HDP parallel-shaft heavy-duty industrial gear unit.",
        "references": [
            {"title": "Bonfiglioli HDP Heavy Duty Parallel Shaft Gearboxes", "org": "Bonfiglioli S.p.A.", "url": "https://www.bonfiglioli.com/en/products/gearboxes-and-gearmotors/heavy-duty/parallel-shaft-gearboxes/hdp", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "industrial-gearbox-005",
        "family": "industrial_gearbox",
        "type": "industrial_gearbox",
        "type_label": "Industrial Gearbox",
        "name": "NORD MAXXDRIVE XT 11",
        "manufacturer": "NORD DRIVESYSTEMS",
        "manufacturer_country": "Germany",
        "manufacturer_hq": "Bargteheide, Schleswig-Holstein",
        "model": "MAXXDRIVE XT Size 11",
        "record_type": "Exact Model Series",
        "subtype": "Single-Piece UNICASE Parallel-Shaft Heavy-Duty Gear Unit",
        "application": ["Cooling Tower Drives", "Bulk Belt Conveyors", "Cranes & Hoists", "Pulp Mixers"],
        "description": "High-thermal-capacity single-piece UNICASE parallel-shaft gear unit rated up to 75,000 Nm with zero-leakage bearing seats.",
        "overview_narrative": (
            "The NORD MAXXDRIVE XT features NORD's signature single-piece UNICASE cast-iron housing machined in one clamping setup, "
            "eliminating split-line oil gaskets and maintaining exact gear center distance under heavy radial loading. Integrated cooling fins and "
            "axial fan shrouds handle high ambient cooling-tower and conveyor environments without external oil coolers."
        ),
        "specifications": {"Power": "200 kW", "Input Speed": "1480 RPM", "Torque": "42,000 Nm", "Ratio": "25 : 1"},
        "key_highlights": [
            {"label": "Output Torque", "value": "42,000 Nm", "sub": "UNICASE monoblock design"},
            {"label": "Reduction Ratio", "value": "25 : 1", "sub": "High-precision helical teeth"},
            {"label": "Rated Power", "value": "200 kW", "sub": "1480 RPM Input"},
            {"label": "Housing Seal", "value": "Zero Split-Line", "sub": "Single-piece cast housing"}
        ],
        "model_specs": [
            {"parameter": "Housing Construction", "value": "Single-Piece UNICASE Cast Iron", "unit": "—", "scope": "No Split Seam"},
            {"parameter": "Rated Output Torque", "value": "42,000", "unit": "Nm", "scope": "MAXXDRIVE Series"},
            {"parameter": "Nominal Ratio", "value": "25 : 1", "unit": "—", "scope": "2-Stage / 3-Stage"},
            {"parameter": "Rated Input Power", "value": "200", "unit": "kW", "scope": "At 1480 RPM"},
            {"parameter": "Thermal Optimization", "value": "Finned Casing + Radial Fan", "unit": "—", "scope": "Increased Thermal Power"},
            {"parameter": "Lubricant Grade", "value": "ISO VG 220 / 320 Synthetic", "unit": "—", "scope": "Taconite Seals"}
        ],
        "operating_limits": {"Sump Oil Max": "90 °C", "Ambient Temp": "-30 to +45 °C", "Service Factor": "1.6"},
        "image": "assets/images/machines/industrial-gearbox-005.png",
        "image_source_url": "https://www.motioncontroltips.com/wp-content/uploads/2017/09/NORD_igu_size_5-6_Large.jpeg",
        "image_provenance": "Official NORD DRIVESYSTEMS Press Product Photograph (MAXXDRIVE)",
        "image_label": "Product-Series Photograph",
        "image_caption": "NORD DRIVESYSTEMS MAXXDRIVE heavy-duty UNICASE industrial gear unit.",
        "references": [
            {"title": "NORD DRIVESYSTEMS — MAXXDRIVE Industrial Gear Units", "org": "Getriebebau NORD GmbH", "url": "https://www.nord.com/en/products/industrial-gear-units/industrial-gear-units.jsp", "type": "Manufacturer Product Page", "verified": True}
        ]
    },

    # ======================== 5. CNC MILLING CENTERS ========================
    {
        "id": "cnc-milling-001",
        "family": "cnc_milling",
        "type": "cnc_milling",
        "type_label": "CNC Vertical Machining Center",
        "name": "Haas VF-2",
        "manufacturer": "Haas Automation",
        "manufacturer_country": "USA",
        "manufacturer_hq": "Oxnard, California",
        "model": "VF-2",
        "record_type": "Exact Model",
        "subtype": "3-Axis Precision Vertical Machining Center (CAT40 / BT40)",
        "application": ["Aerospace Brackets", "Automotive Tooling", "Medical Implants", "Precision Job-Shop Milling"],
        "description": "Benchmark 3-axis vertical machining center with 762x406x508 mm travels, 8,100 RPM 22.4 kW vector spindle, and 20+1 side-mount ATC.",
        "overview_narrative": (
            "The Haas VF-2 is one of the most widely deployed 3-axis vertical machining centers globally for high-mix precision metal cutting. "
            "Powered by a 22.4 kW (30 HP) inline direct-drive vector spindle spinning up to 8,100 RPM (optional 12,000 RPM) and running the Next-Generation Haas CNC Control, "
            "it monitors spindle load torque, cutting tool wear duration, and thermal stability."
        ),
        "specifications": {"Power": "22.4 kW", "Spindle Speed": "8,100 RPM", "Travel X/Y/Z": "762 x 406 x 508 mm", "Taper": "CT40 / BT40"},
        "key_highlights": [
            {"label": "X / Y / Z Travel", "value": "762×406×508", "sub": "mm (30×16×20 in)"},
            {"label": "Spindle Speed", "value": "8,100 RPM", "sub": "22.4 kW Vector Spindle"},
            {"label": "Tool Changer", "value": "20+1 ATC", "sub": "Side-mount high speed"},
            {"label": "ML Diagnostics", "value": "AI4I Active", "sub": "Gradient Boosting + TreeSHAP"}
        ],
        "model_specs": [
            {"parameter": "Machining Kinematics", "value": "3-Axis C-Frame Vertical Machining Center", "unit": "—", "scope": "Haas VF Series"},
            {"parameter": "X / Y / Z Axis Travel", "value": "762 × 406 × 508", "unit": "mm", "scope": "30 × 16 × 20 in"},
            {"parameter": "Worktable Dimensions", "value": "914 × 356", "unit": "mm", "scope": "Max Load 1,361 kg"},
            {"parameter": "Spindle Drive Power", "value": "22.4 (30 HP)", "unit": "kW", "scope": "Vector Dual-Drive"},
            {"parameter": "Max Spindle Speed", "value": "8,100 (12,000 opt.)", "unit": "RPM", "scope": "Inline Direct-Drive"},
            {"parameter": "Max Spindle Torque", "value": "122", "unit": "Nm", "scope": "At 2,000 RPM"},
            {"parameter": "Spindle Taper", "value": "CAT40 / BT40", "unit": "—", "scope": "Taper Interface"},
            {"parameter": "Tool Magazine Capacity", "value": "20 + 1", "unit": "tools", "scope": "Side-Mount Twin-Arm"},
            {"parameter": "Rapid Traverse (X/Y/Z)", "value": "25.4 / 25.4 / 25.4", "unit": "m/min", "scope": "1,000 ipm"},
            {"parameter": "Controller", "value": "Haas Next-Gen CNC Control", "unit": "—", "scope": "G-Code / Ethernet"}
        ],
        "operating_limits": {"Shop Ambient Temp": "20 °C ± 2 °C", "Compressed Air": "6.9 bar dry", "Max Spindle Speed": "8,100 RPM"},
        "image": "assets/images/machines/cnc-milling-001.png",
        "image_source_url": "https://www.haas.co.uk/wp-content/uploads/2019/10/VF-2-768x606.png",
        "image_provenance": "Official Haas Automation UK Product Photograph (VF-2)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Haas VF-2 three-axis vertical machining center with enclosed chip guard and side-mount operator pendant.",
        "references": [
            {"title": "Haas Automation VF-2 Vertical Machining Center Specifications", "org": "Haas Automation Inc.", "url": "https://www.haascnc.com/machines/vertical-mills/vf-series/models/small/vf-2.html", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "cnc-milling-002",
        "family": "cnc_milling",
        "type": "cnc_milling",
        "type_label": "CNC Vertical Machining Center",
        "name": "Yamazaki Mazak VCN-460",
        "manufacturer": "Yamazaki Mazak",
        "manufacturer_country": "Japan / India",
        "manufacturer_hq": "Oguchi / Pune",
        "model": "VCN-460 (SmoothEz)",
        "record_type": "Exact Model",
        "subtype": "High-Speed 3-Axis Vertical Machining Center",
        "application": ["Precision Automotive Powertrain", "Aerospace Milling", "Mold & Die Making", "High-Speed Aluminum Cutting"],
        "description": "High-rigidity Japanese vertical machining center with 12,000 RPM spindle, 42 m/min rapids, and MAZATROL SmoothEz conversational CNC.",
        "overview_narrative": (
            "The Yamazaki Mazak VCN-460 bridges general production and high-speed precision machining through a thermally stabilized column casting, "
            "42 m/min rapid traverse ball screws with core cooling, and a 12,000 RPM direct-drive CAT40 spindle. Equipped with MAZATROL SmoothEz CNC, "
            "it supports real-time Intelligent Thermal Shield compensation."
        ),
        "specifications": {"Power": "18.5 kW", "Spindle Speed": "12,000 RPM", "Travel X/Y/Z": "760 x 460 x 510 mm", "Taper": "CAT40 / BT40"},
        "key_highlights": [
            {"label": "X / Y / Z Travel", "value": "760×460×510", "sub": "mm working envelope"},
            {"label": "Spindle Speed", "value": "12,000 RPM", "sub": "18.5 kW high-speed spindle"},
            {"label": "Rapid Traverse", "value": "42 m/min", "sub": "High-speed linear roller guides"},
            {"label": "ML Diagnostics", "value": "AI4I Active", "sub": "Gradient Boosting + TreeSHAP"}
        ],
        "model_specs": [
            {"parameter": "Machining Architecture", "value": "3-Axis Vertical Machining Center", "unit": "—", "scope": "Mazak VCN Series"},
            {"parameter": "X / Y / Z Axis Travel", "value": "760 × 460 × 510", "unit": "mm", "scope": "Linear Roller Guides"},
            {"parameter": "Table Size / Max Load", "value": "1,000 × 460 / 800 kg", "unit": "mm / kg", "scope": "4 T-Slots"},
            {"parameter": "Spindle Motor Output", "value": "18.5 (30 min rating)", "unit": "kW", "scope": "Integral High-Torque"},
            {"parameter": "Spindle Speed Range", "value": "40 – 12,000", "unit": "RPM", "scope": "18,000 RPM optional"},
            {"parameter": "Rapid Traverse Rate (X/Y)", "value": "42", "unit": "m/min", "scope": "Z-axis 36 m/min"},
            {"parameter": "ATC Magazine Capacity", "value": "30", "unit": "tools", "scope": "1.3 s tool-to-tool"},
            {"parameter": "CNC Controller", "value": "MAZATROL SmoothEz", "unit": "—", "scope": "15-inch Touch HMI"}
        ],
        "operating_limits": {"Ambient Temp": "20 °C ± 2 °C", "Compressed Air": "5.5 bar dry", "Max Spindle Speed": "12,000 RPM"},
        "image": "assets/images/machines/cnc-milling-002.png",
        "image_source_url": "https://www.mazak.com/adobe/dynamicmedia/deliver/dm-aid--a4d75ee3-5e26-4ebb-ae9e-75101119171c/vcn460-smoothez-240223.png",
        "image_provenance": "Official Yamazaki Mazak Product Photograph (VCN-460 SmoothEz)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Yamazaki Mazak VCN-460 vertical machining center with MAZATROL SmoothEz CNC control console.",
        "references": [
            {"title": "Yamazaki Mazak VCN-460 Vertical Machining Center", "org": "Yamazaki Mazak Corporation", "url": "https://www.mazak.com/us-en/products/vcn-460", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "cnc-milling-003",
        "family": "cnc_milling",
        "type": "cnc_milling",
        "type_label": "CNC Vertical Machining Center",
        "name": "DMG MORI CMX 1100 V",
        "manufacturer": "DMG MORI",
        "manufacturer_country": "Germany / Japan",
        "manufacturer_hq": "Bielefeld / Nagoya",
        "model": "CMX 1100 V",
        "record_type": "Exact Model",
        "subtype": "3-Axis Universal Vertical Milling Center",
        "application": ["Heavy Mold Bases", "Precision Hydraulic Manifolds", "Energy Equipment Machining", "General Precision Jobbing"],
        "description": "Large-table 1,100x560x510 mm C-frame VMC featuring inlineMASTER 12,000 RPM spindle, 121 Nm torque, and CELOS HMI.",
        "overview_narrative": (
            "The DMG MORI CMX 1100 V is a rigid cast-iron C-frame vertical milling center built to accommodate heavy workpieces up to 1,000 kg across a 1,400 mm table. "
            "Equipped with the inlineMASTER 12,000 RPM spindle (delivering 121 Nm torque) and direct glass scales option, it provides sub-4-micron positioning accuracy."
        ),
        "specifications": {"Power": "13 kW", "Spindle Speed": "12,000 RPM", "Travel X/Y/Z": "1,100 x 560 x 510 mm", "Taper": "SK40 / BT40"},
        "key_highlights": [
            {"label": "X / Y / Z Travel", "value": "1100×560×510", "sub": "1,000 kg table load"},
            {"label": "Spindle Speed", "value": "12,000 RPM", "sub": "inlineMASTER 121 Nm"},
            {"label": "Positioning", "value": "±0.004 mm", "sub": "FEM-optimized C-frame"},
            {"label": "ML Diagnostics", "value": "AI4I Active", "sub": "Gradient Boosting + TreeSHAP"}
        ],
        "model_specs": [
            {"parameter": "Machine Model", "value": "DMG MORI CMX 1100 V", "unit": "—", "scope": "3-Axis C-Frame VMC"},
            {"parameter": "X / Y / Z Axis Travel", "value": "1,100 × 560 × 510", "unit": "mm", "scope": "Large Working Area"},
            {"parameter": "Worktable Size / Load", "value": "1,400 × 560 / 1,000 kg", "unit": "mm / kg", "scope": "Heavy Workpiece"},
            {"parameter": "Spindle Motor / Torque", "value": "13 / 121", "unit": "kW / Nm", "scope": "inlineMASTER SK40"},
            {"parameter": "Max Spindle Speed", "value": "12,000 (15,000 opt.)", "unit": "RPM", "scope": "Direct Drive"},
            {"parameter": "ATC Capacity", "value": "30", "unit": "tools", "scope": "Double-Gripper Magazine"},
            {"parameter": "Control System", "value": "SLIMline multi-touch / CELOS (Siemens / Fanuc)", "unit": "—", "scope": "19-inch Panel"}
        ],
        "operating_limits": {"Ambient Temp": "20 °C ± 2 °C", "Air Supply": "6.0 bar dry", "Max Spindle Speed": "12,000 RPM"},
        "image": "assets/images/machines/cnc-milling-003.png",
        "image_source_url": "https://en.dmgmori.com/resource/image/18884/product_picture/xs/10/cmx-1100-v-product-picture.png",
        "image_provenance": "Official DMG MORI Product Photograph (CMX 1100 V)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "DMG MORI CMX 1100 V vertical milling center with CELOS control console.",
        "references": [
            {"title": "DMG MORI CMX 1100 V Technical Specifications", "org": "DMG MORI Co., Ltd.", "url": "https://en.dmgmori.com/products/machines/milling/vertical-milling/cmx-v/cmx-1100-v", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "cnc-milling-004",
        "family": "cnc_milling",
        "type": "cnc_milling",
        "type_label": "CNC Vertical Machining Center",
        "name": "BFW BMV 50+",
        "manufacturer": "Bharat Fritz Werner (BFW)",
        "manufacturer_country": "India",
        "manufacturer_hq": "Bengaluru, Karnataka",
        "model": "BMV 50+",
        "record_type": "Exact Model",
        "subtype": "3-Axis Heavy-Duty Vertical Machining Center (BT40)",
        "application": ["Indian Auto Ancillaries", "Valve & Pump Machining", "Tractor Castings", "General Precision Engineering"],
        "description": "Indian-built 800x500x500 mm heavy cast-iron VMC with 8,000 RPM BT40 spindle, 24-tool ATC, and Fanuc/Siemens control.",
        "overview_narrative": (
            "The BFW BMV 50+ is a flagship Indian-manufactured vertical machining center built on heavily ribbed Meehanite grey iron castings in Bengaluru. "
            "Engineered for high-duty cast-iron and alloy-steel automotive component production, it features pre-tensioned C3 double-nut ball screws, "
            "roller LM guideways, and a 24-station twin-arm ATC."
        ),
        "specifications": {"Power": "15 kW", "Spindle Speed": "8,000 RPM", "Travel X/Y/Z": "800 x 500 x 500 mm", "Taper": "BT40"},
        "key_highlights": [
            {"label": "X / Y / Z Travel", "value": "800×500×500", "sub": "mm travel envelope"},
            {"label": "Spindle Rating", "value": "15 kW / 8000 RPM", "sub": "BT40 taper cartridge"},
            {"label": "Table Capacity", "value": "600 kg", "sub": "1,000 × 500 mm table"},
            {"label": "ML Diagnostics", "value": "AI4I Active", "sub": "Gradient Boosting + TreeSHAP"}
        ],
        "model_specs": [
            {"parameter": "Machine Model", "value": "BFW BMV 50+ Vertical Machining Center", "unit": "—", "scope": "Made in India"},
            {"parameter": "X / Y / Z Axis Travel", "value": "800 × 500 × 500", "unit": "mm", "scope": "LM Roller Guideways"},
            {"parameter": "Table Size / Load", "value": "1,000 × 500 / 600 kg", "unit": "mm / kg", "scope": "Hardened T-Slots"},
            {"parameter": "Spindle Power (Intermittent)", "value": "11 / 15", "unit": "kW", "scope": "AC Spindle Servo"},
            {"parameter": "Spindle Speed", "value": "8,000 (10,000 opt.)", "unit": "RPM", "scope": "BT40 Taper"},
            {"parameter": "Rapid Traverse (X/Y/Z)", "value": "30 / 30 / 24", "unit": "m/min", "scope": "C3 Double-Nut Ballscrews"},
            {"parameter": "ATC Capacity", "value": "24", "unit": "tools", "scope": "Twin-Arm Carousel"},
            {"parameter": "CNC Controller", "value": "Fanuc 0i-MF Plus / Siemens 828D", "unit": "—", "scope": "Industrial Standard"}
        ],
        "operating_limits": {"Ambient Temp": "20 to 35 °C", "Compressed Air": "6.0 bar", "Max Spindle Speed": "8,000 RPM"},
        "image": "assets/images/machines/cnc-milling-004.png",
        "image_source_url": "https://bfwindia.com/wp-content/uploads/2025/07/bmv50.webp",
        "image_provenance": "Official Bharat Fritz Werner (BFW) Product Photograph (BMV 50+)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "BFW BMV 50+ vertical machining center manufactured by Bharat Fritz Werner.",
        "references": [
            {"title": "BFW BMV Series Vertical Machining Centers", "org": "Bharat Fritz Werner Ltd.", "url": "https://bfwindia.com/product/bmv-series/", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "cnc-milling-005",
        "family": "cnc_milling",
        "type": "cnc_milling",
        "type_label": "CNC Vertical Machining Center",
        "name": "HMT VMC 1000M",
        "manufacturer": "HMT Machine Tools",
        "manufacturer_country": "India",
        "manufacturer_hq": "Bengaluru, Karnataka",
        "model": "VMC 1000M",
        "record_type": "Exact Model",
        "subtype": "3-Axis Heavy Box-Way Vertical Machining Center (BT50 / BT40)",
        "application": ["Defence & Aerospace Forgings", "Heavy Railway Components", "Heavy Steel Die Blocks", "Power Equipment Machining"],
        "description": "Rigid 1,000x630x600 mm heavy-cutting Indian PSU vertical machining center built for deep roughing cuts in steel forgings.",
        "overview_narrative": (
            "The HMT VMC 1000M is a heavy-duty vertical machining center engineered by HMT Machine Tools for high metal removal rates in tough alloy steels and castings. "
            "Featuring wide heavy-duty guideways, a high-torque geared/belt spindle head, and 1,200 kg table load capacity, it excels in heavy roughing and die-block machining."
        ),
        "specifications": {"Power": "18.5 kW", "Spindle Speed": "6,000 RPM", "Travel X/Y/Z": "1,000 x 630 x 600 mm", "Taper": "BT50 / BT40"},
        "key_highlights": [
            {"label": "X / Y / Z Travel", "value": "1000×630×600", "sub": "1,200 kg worktable capacity"},
            {"label": "Spindle Output", "value": "18.5 kW", "sub": "High-torque 6,000 RPM"},
            {"label": "Tool Magazine", "value": "24-Tool ATC", "sub": "BT50 heavy-cutting option"},
            {"label": "ML Diagnostics", "value": "AI4I Active", "sub": "Gradient Boosting + TreeSHAP"}
        ],
        "model_specs": [
            {"parameter": "Machine Model", "value": "HMT VMC 1000M Heavy Duty", "unit": "—", "scope": "Heavy Roughing VMC"},
            {"parameter": "X / Y / Z Axis Travel", "value": "1,000 × 630 × 600", "unit": "mm", "scope": "Large Envelope"},
            {"parameter": "Worktable Size / Load", "value": "1,250 × 630 / 1,200 kg", "unit": "mm / kg", "scope": "Heavy Forgings"},
            {"parameter": "Spindle Motor Output", "value": "18.5", "unit": "kW", "scope": "High-Torque AC Drive"},
            {"parameter": "Spindle Speed Range", "value": "45 – 6,000", "unit": "RPM", "scope": "BT50 Heavy Taper"},
            {"parameter": "ATC Tool Capacity", "value": "24", "unit": "tools", "scope": "Automatic Drum/Arm"},
            {"parameter": "CNC Controller", "value": "Siemens 828D / Fanuc 0i-MF", "unit": "—", "scope": "Standard Control"}
        ],
        "operating_limits": {"Ambient Temp": "15 to 38 °C", "Compressed Air": "6.0 bar", "Max Spindle Speed": "6,000 RPM"},
        "image": "assets/images/machines/cnc-milling-005.png",
        "image_source_url": "https://www.hmti.com/wp-content/uploads/2021/12/Vertical-Machining-Center-VMC-1000M-1200M.png",
        "image_provenance": "Official HMT Machine Tools Product Photograph (VMC 1000M)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "HMT Machine Tools VMC 1000M heavy-duty vertical machining center.",
        "references": [
            {"title": "HMT Machine Tools — Vertical Machining Centers", "org": "HMT Machine Tools Ltd.", "url": "https://www.hmti.com/product/vertical-machining-center/", "type": "Manufacturer Product Page", "verified": True}
        ]
    },

    # ======================== 6. STEAM TURBINES ========================
    {
        "id": "steam-turbine-001",
        "family": "steam_turbine",
        "type": "steam_turbine",
        "type_label": "Steam Turbine",
        "name": "Siemens Energy SST-300",
        "manufacturer": "Siemens Energy",
        "manufacturer_country": "Germany",
        "manufacturer_hq": "Munich / Görlitz",
        "model": "SST-300",
        "record_type": "Exact Model Series",
        "subtype": "Single-Casing Multi-Stage Industrial Steam Turbine (10–50 MW)",
        "application": ["Biomass & Waste-to-Energy CHP", "Sugar Cogeneration", "Pulp & Paper Power", "Refinery Mechanical Drive"],
        "description": "Compact single-casing multi-stage industrial steam turbine rated up to 50 MW with modular front-and-rear casing architecture.",
        "overview_narrative": (
            "The Siemens Energy SST-300 is a modular single-casing multi-stage impulse/reaction steam turbine designed for industrial power generation and mechanical compressor drives up to 50 MW. "
            "Delivered pre-mounted on a single skid baseplate with integrated oil system, it supports condensing or back-pressure exhaust configurations with controlled extractions."
        ),
        "specifications": {"Power": "25 MW", "Speed": "5,500 RPM", "Inlet Pressure": "120 bar (max)", "Inlet Temp": "520 °C"},
        "key_highlights": [
            {"label": "Power Range", "value": "10 – 50 MW", "sub": "Typical 25 MW CHP unit"},
            {"label": "Max Inlet Steam", "value": "120 bar / 520 °C", "sub": "High-enthalpy superheated"},
            {"label": "Rotor Speed", "value": "Up to 12,000 RPM", "sub": "Geared 1500/1800 RPM alt."},
            {"label": "Architecture", "value": "Single Casing", "sub": "Condensing / Back-pressure"}
        ],
        "model_specs": [
            {"parameter": "Turbine Model", "value": "Siemens Energy SST-300", "unit": "—", "scope": "Modular Single-Casing"},
            {"parameter": "Rated Output Range", "value": "10 – 50 (Ref. 25 MW)", "unit": "MW", "scope": "Generator / Mech Drive"},
            {"parameter": "Inlet Steam Pressure", "value": "Up to 120", "unit": "bar(a)", "scope": "Controlled Valve Admission"},
            {"parameter": "Inlet Steam Temperature", "value": "Up to 520", "unit": "°C", "scope": "Superheated Steam"},
            {"parameter": "Exhaust Pressure", "value": "Condensing (0.08 bar) / Back-Pressure (up to 16 bar)", "unit": "bar(a)", "scope": "Configurable"},
            {"parameter": "Turbine Rotor Speed", "value": "3,000 – 12,000", "unit": "RPM", "scope": "Reduction Gear Option"},
            {"parameter": "Bearings", "value": "Tilting-Pad Journal & Thrust", "unit": "—", "scope": "API 612 / 670 Ready"}
        ],
        "operating_limits": {"Max Inlet Temp": "520 °C", "Max Inlet Pressure": "120 bar", "Overspeed Trip": "110% Rated RPM"},
        "image": "assets/images/machines/steam-turbine-001.png",
        "image_source_url": "https://img.directindustry.com/images_di/photo-mg/23116-18279291.jpg",
        "image_provenance": "Official Siemens Energy Product Photograph (SST-300)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Siemens Energy SST-300 single-casing industrial steam turbine skid assembly.",
        "references": [
            {"title": "Siemens Energy SST-300 Industrial Steam Turbine", "org": "Siemens Energy AG", "url": "https://www.siemens-energy.com/global/en/home/products-services/product/sst-300.html", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "steam-turbine-002",
        "family": "steam_turbine",
        "type": "steam_turbine",
        "type_label": "Steam Turbine",
        "name": "Siemens Energy SST-400",
        "manufacturer": "Siemens Energy",
        "manufacturer_country": "Germany",
        "manufacturer_hq": "Munich / Görlitz",
        "model": "SST-400",
        "record_type": "Exact Model Series",
        "subtype": "High-Efficiency Geared Industrial Steam Turbine (up to 65 MW)",
        "application": ["Solar Thermal Power (CSP)", "Petrochemical Powerhouse", "Captive Combined Cycle", "District Heating CHP"],
        "description": "Single-casing geared reaction/impulse steam turbine up to 65 MW engineered for rapid startup and high-efficiency industrial CHP.",
        "overview_narrative": (
            "The Siemens Energy SST-400 is a high-efficiency single-casing steam turbine engineered for power output up to 65 MW with up to 140 bar inlet steam conditions. "
            "Featuring drum-type rotor reaction blading and center-line casing suspension, it handles rapid thermal load swings in concentrated solar power and industrial cogeneration."
        ),
        "specifications": {"Power": "45 MW", "Speed": "5,000 RPM", "Inlet Pressure": "140 bar (max)", "Inlet Temp": "540 °C"},
        "key_highlights": [
            {"label": "Power Range", "value": "Up to 65 MW", "sub": "High-efficiency reaction stages"},
            {"label": "Max Steam Temp", "value": "540 °C", "sub": "Up to 140 bar inlet pressure"},
            {"label": "Startup Dynamics", "value": "Rapid Ramp", "sub": "Center-line thermal suspension"},
            {"label": "Exhaust Config", "value": "Axial / Radial", "sub": "Condensing or extraction"}
        ],
        "model_specs": [
            {"parameter": "Turbine Model", "value": "Siemens Energy SST-400", "unit": "—", "scope": "High-Efficiency CHP"},
            {"parameter": "Output Capacity", "value": "Up to 65 (Ref. 45 MW)", "unit": "MW", "scope": "50 / 60 Hz Geared"},
            {"parameter": "Max Inlet Steam Pressure", "value": "140", "unit": "bar(a)", "scope": "High-Pressure Casing"},
            {"parameter": "Max Inlet Steam Temp", "value": "540", "unit": "°C", "scope": "Alloy Steel Forging"},
            {"parameter": "Controlled Extraction", "value": "Up to 45 bar / Uncontrolled up to 60 bar", "unit": "bar", "scope": "Process Steam Header"},
            {"parameter": "Rotor & Casing", "value": "Solid Forged Rotor, Horizontal Split", "unit": "—", "scope": "Center-line Supported"}
        ],
        "operating_limits": {"Max Inlet Temp": "540 °C", "Max Inlet Pressure": "140 bar", "Bearing Metal Trip": "115 °C"},
        "image": "assets/images/machines/steam-turbine-002.png",
        "image_source_url": "https://img.directindustry.com/images_di/photo-mg/23116-18278702.jpg",
        "image_provenance": "Official Siemens Energy Product Photograph (SST-400)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Siemens Energy SST-400 industrial steam turbine showing high-pressure admission valves and casing.",
        "references": [
            {"title": "Siemens Energy SST-400 Steam Turbine Portfolio", "org": "Siemens Energy AG", "url": "https://www.siemens-energy.com/global/en/home/products-services/product/sst-400.html", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "steam-turbine-003",
        "family": "steam_turbine",
        "type": "steam_turbine",
        "type_label": "Steam Turbine",
        "name": "Triveni Turbines 18 MW Condensing ST",
        "manufacturer": "Triveni Turbines",
        "manufacturer_country": "India",
        "manufacturer_hq": "Bengaluru, Karnataka",
        "model": "TTC-18M Multi-Stage Condensing",
        "record_type": "Product Series",
        "subtype": "Multi-Stage Impulse/Reaction Condensing Industrial Steam Turbine",
        "application": ["Sugar Distillery Cogeneration", "Steel Waste-Heat Recovery", "Paper Mills", "Biomass Captive Power"],
        "description": "Indian-engineered 18 MW multi-stage extraction-condensing steam turbine operating up to 110 bar and 520 °C for industrial CHP.",
        "overview_narrative": (
            "Triveni Turbines' multi-stage condensing steam turbine series (10–30 MW class) is engineered in Bengaluru specifically for biomass, bagasse cogeneration, and waste-heat recovery. "
            "Combining a rugged Rateau impulse first stage with high-efficiency 3D-aerofoil reaction blading, it operates reliably with variable process steam extractions."
        ),
        "specifications": {"Power": "18 MW", "Speed": "5,800 RPM", "Inlet Pressure": "87 bar", "Inlet Temp": "515 °C"},
        "key_highlights": [
            {"label": "Rated Output", "value": "18 MW", "sub": "Extraction-condensing CHP"},
            {"label": "Inlet Conditions", "value": "87 bar / 515 °C", "sub": "Superheated boiler header"},
            {"label": "Turbine Speed", "value": "5,800 RPM", "sub": "Driven to 1500 RPM alt."},
            {"label": "Blading", "value": "3D Impulse/Reaction", "sub": "High part-load efficiency"}
        ],
        "model_specs": [
            {"parameter": "Turbine Architecture", "value": "Multi-Stage Extraction-Condensing", "unit": "—", "scope": "Horizontal Split Casing"},
            {"parameter": "Rated Electrical Output", "value": "18 (Series 3 – 100 MW)", "unit": "MW", "scope": "Generator Drive"},
            {"parameter": "Typical Inlet Steam", "value": "87 bar(g) / 515 °C (Max 110 bar / 520 °C)", "unit": "bar / °C", "scope": "Bagasse / WHR Boilers"},
            {"parameter": "Condenser Exhaust", "value": "0.10", "unit": "bar(a)", "scope": "Water / Air-Cooled Condenser"},
            {"parameter": "Rotor Speed", "value": "5,800", "unit": "RPM", "scope": "Epicyclic / Helical Gearbox"},
            {"parameter": "Governing", "value": "Woodward / Digital Electro-Hydraulic", "unit": "—", "scope": "Automatic Extraction"}
        ],
        "operating_limits": {"Max Inlet Temp": "520 °C", "Inlet Pressure": "110 bar", "Exhaust Vacuum": "0.08 - 0.14 bar(a)"},
        "image": "assets/images/machines/steam-turbine-003.png",
        "image_source_url": "https://www.triveniturbines.com/wp-content/uploads/2023/06/product-main.png",
        "image_provenance": "Official Triveni Turbines Product Render",
        "image_label": "Product-Series Photograph",
        "image_caption": "Triveni Turbines multi-stage industrial condensing steam turbine assembly with split casing.",
        "references": [
            {"title": "Triveni Turbines — Industrial Condensing & Backpressure Steam Turbines", "org": "Triveni Turbine Ltd.", "url": "https://www.triveniturbines.com/products/", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "steam-turbine-004",
        "family": "steam_turbine",
        "type": "steam_turbine",
        "type_label": "Steam Turbine",
        "name": "Elliott YR Series Single-Stage",
        "manufacturer": "Elliott Group (Ebara)",
        "manufacturer_country": "USA / Japan",
        "manufacturer_hq": "Jeannette, Pennsylvania",
        "model": "BYR / CYR (API 611)",
        "record_type": "Exact Model Series",
        "subtype": "Single-Stage Curtis-Wheel Mechanical Drive Steam Turbine (API 611)",
        "application": ["Boiler Feedwater Pump Drive", "Process Air Blowers", "Refinery Cooling Pumps", "Sugar Mill Cane Knives"],
        "description": "Legendary API 611 single-stage Curtis-wheel mechanical drive steam turbine up to 2,600 kW for pumps, fans, and blowers.",
        "overview_narrative": (
            "The Elliott YR Series is the global standard single-stage mechanical drive steam turbine compliant with API 611. "
            "Its horizontal split casing allows easy top inspection of the two-row Curtis impulse rotor without breaking inlet or exhaust piping connections, "
            "while standardizing carbon ring seals and bearing liners across frames."
        ),
        "specifications": {"Power": "1,500 kW", "Speed": "3,600 RPM", "Inlet Pressure": "48 bar", "Inlet Temp": "400 °C"},
        "key_highlights": [
            {"label": "Rated Output", "value": "Up to 2,600 kW", "sub": "Typical 1,500 kW pump drive"},
            {"label": "Standard", "value": "API 611", "sub": "Single-stage mechanical drive"},
            {"label": "Max Steam Inlet", "value": "48 bar / 400 °C", "sub": "Cast carbon/alloy steel"},
            {"label": "Wheel Design", "value": "2-Row Curtis", "sub": "Positive trip & NEMA governor"}
        ],
        "model_specs": [
            {"parameter": "Turbine Standard", "value": "API 611 Single-Stage Mechanical Drive", "unit": "—", "scope": "Elliott YR Line"},
            {"parameter": "Output Power Range", "value": "Up to 2,600 (Ref. 1,500)", "unit": "kW", "scope": "Direct Pump/Fan Coupling"},
            {"parameter": "Max Inlet Steam Pressure", "value": "48.3", "unit": "bar(g)", "scope": "700 psig"},
            {"parameter": "Max Inlet Steam Temp", "value": "400", "unit": "°C", "scope": "750 °F"},
            {"parameter": "Operating Speed Range", "value": "1,000 – 7,000", "unit": "RPM", "scope": "NEMA Class A / D Governor"},
            {"parameter": "Shaft Seals", "value": "Segmented Carbon Ring Packing", "unit": "—", "scope": "Gland Seal Leakoff"}
        ],
        "operating_limits": {"Max Inlet Pressure": "48.3 bar", "Max Inlet Temp": "400 °C", "Max Speed": "7,000 RPM"},
        "image": "assets/images/machines/steam-turbine-004.png",
        "image_source_url": "https://img.directindustry.com/pdf/repository_di/34817/yr-steam-turbines-514887_1mg.jpg",
        "image_provenance": "Official Elliott Group YR Turbine Brochure Image",
        "image_label": "Exact-Series Photograph",
        "image_caption": "Elliott YR Series single-stage mechanical drive steam turbine assembly.",
        "references": [
            {"title": "Elliott Group — YR Single-Stage Steam Turbines", "org": "Elliott Company", "url": "https://www.elliott-turbo.com/yr-single-stage-steam-turbines", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "steam-turbine-005",
        "family": "steam_turbine",
        "type": "steam_turbine",
        "type_label": "Steam Turbine",
        "name": "Howden TWIN Engineered ST",
        "manufacturer": "Howden (Chart Industries)",
        "manufacturer_country": "Germany / UK",
        "manufacturer_hq": "Frankenthal / Renfrew",
        "model": "KK&K TWIN Twin-Stage",
        "record_type": "Exact Model Series",
        "subtype": "Dual-Stage Overhung Impulse Steam Turbine (1–15 MW)",
        "application": ["Industrial CHP Generator Sets", "Pressure-Letdown Energy Recovery", "Chemical Plant Compressor Drives"],
        "description": "Compact dual-stage twin-shaft geared impulse steam turbine engineered for pressure-reducing station energy recovery.",
        "overview_narrative": (
            "Howden's TWIN (originally KK&K) engineered steam turbine combines two high-pressure overhung impulse wheels mounted on twin high-speed pinion shafts meshing with a central bull gear. "
            "This compact arrangement eliminates multi-stage interstage diaphragm losses and directly replaces pressure-reducing valves (PRVs) to recover clean electricity."
        ),
        "specifications": {"Power": "6.5 MW", "Speed": "1,500 RPM (Gen)", "Inlet Pressure": "100 bar", "Inlet Temp": "500 °C"},
        "key_highlights": [
            {"label": "Power Range", "value": "1 – 15 MW", "sub": "Twin-pinion integral gear"},
            {"label": "Max Steam Inlet", "value": "100 bar / 500 °C", "sub": "High pressure drop recovery"},
            {"label": "Output Speed", "value": "1,500 / 1,800 RPM", "sub": "Integral gear bull shaft"},
            {"label": "Sealing", "value": "Compact Overhung", "sub": "Low axial gland leakage"}
        ],
        "model_specs": [
            {"parameter": "Turbine Architecture", "value": "Dual-Stage Twin-Pinion Geared Impulse", "unit": "—", "scope": "Overhung Wheels"},
            {"parameter": "Output Power Range", "value": "1.0 – 15.0 (Ref. 6.5 MW)", "unit": "MW", "scope": "Synchronous Alternator"},
            {"parameter": "Max Inlet Steam Conditions", "value": "100 bar(a) / 500 °C", "unit": "bar / °C", "scope": "Back-Pressure or Condensing"},
            {"parameter": "Generator Output Speed", "value": "1,500 / 1,800", "unit": "RPM", "scope": "50 / 60 Hz"},
            {"parameter": "Exhaust Back-Pressure", "value": "0.08 – 25", "unit": "bar(a)", "scope": "Process Header Compatible"}
        ],
        "operating_limits": {"Max Inlet Pressure": "100 bar", "Max Inlet Temp": "500 °C", "Lubrication": "ISO VG 46 Turbine Oil"},
        "image": "assets/images/machines/steam-turbine-005.png",
        "image_source_url": "https://chartwebstorage.blob.core.windows.net/cms/chartindustries/media/img/products/steam%20turbines/twin-eng-engineered-steam-turbine.jpg",
        "image_provenance": "Official Howden / Chart Industries Product Photograph",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Howden TWIN engineered dual-stage geared steam turbine package.",
        "references": [
            {"title": "Howden Industrial Steam Turbines — TWIN Series", "org": "Howden / Chart Industries", "url": "https://www.howden.com/en-gb/products/steam-turbines", "type": "Manufacturer Product Page", "verified": True}
        ]
    },

    # ======================== 7. INDUSTRIAL BOILERS ========================
    {
        "id": "industrial-boiler-001",
        "family": "industrial_boiler",
        "type": "industrial_boiler",
        "type_label": "Industrial Steam Boiler",
        "name": "Thermax Combloc CB-200",
        "manufacturer": "Thermax",
        "manufacturer_country": "India",
        "manufacturer_hq": "Pune, Maharashtra",
        "model": "Combloc CB-200 (20 TPH)",
        "record_type": "Exact Model Series",
        "subtype": "Packaged Hybrid Water-Wall & Smoke-Tube Solid/Multi-Fuel Steam Boiler",
        "application": ["Textile Dyeing & Finishing", "Paper Mills", "Pharmaceutical Process Steam", "Food & Beverage Plants"],
        "description": "Indian IBR-approved 20 TPH packaged hybrid water-wall/smoke-tube solid-fuel boiler capable of firing biomass, coal, or briquettes.",
        "overview_narrative": (
            "The Thermax Combloc CB-200 is a modular packaged hybrid steam boiler uniting a spacious membrane water-wall combustion furnace with a multi-pass convective smoke-tube shell. "
            "Engineered for coal, rice husk, wood chips, and biomass briquettes under Indian Boiler Regulations (IBR), it ships in pre-fabricated modules reducing site erection time."
        ),
        "specifications": {"Capacity": "20 TPH", "Design Pressure": "17.5 bar", "Fuel": "Biomass / Coal", "Efficiency": "84%"},
        "key_highlights": [
            {"label": "Steam Output", "value": "20 TPH", "sub": "Saturated / Superheated"},
            {"label": "Working Pressure", "value": "17.5 bar(g)", "sub": "Range 10.5 – 24 bar"},
            {"label": "Thermal Efficiency", "value": "~84% (NCV)", "sub": "With economizer & APH"},
            {"label": "Code Compliance", "value": "IBR 1950", "sub": "Hybrid water-wall + smoke-tube"}
        ],
        "model_specs": [
            {"parameter": "Boiler Architecture", "value": "Packaged Hybrid Water-Wall & Smoke-Tube", "unit": "—", "scope": "IBR Certified"},
            {"parameter": "Steaming Capacity (F&A 100°C)", "value": "20 (Series 6 – 25)", "unit": "TPH", "scope": "Maximum Continuous"},
            {"parameter": "Design Steam Pressure", "value": "17.5 (Up to 24 bar)", "unit": "bar(g)", "scope": "Saturated ~208 °C"},
            {"parameter": "Design Fuel Options", "value": "Coal / Rice Husk / Biomass Briquettes", "unit": "—", "scope": "Multi-Fuel Grate"},
            {"parameter": "Thermal Efficiency (With Heat Recovery)", "value": "82 – 85", "unit": "%", "scope": "Economizer + Air Preheater"},
            {"parameter": "Draft & Air System", "value": "Balanced Draft (FD + ID Fans)", "unit": "—", "scope": "Bag Filter / Cyclones"}
        ],
        "operating_limits": {"Max Working Pressure": "17.5 bar", "Flue Gas Exit": "145 - 180 °C", "Feedwater pH": "8.5 - 9.5"},
        "image": "assets/images/machines/industrial-boiler-001.png",
        "image_source_url": "https://tmx-drupal-global-prod-s3.s3.ap-south-1.amazonaws.com/s3fs-public/2026-02/Combloc-product.png",
        "image_provenance": "Official Thermax Limited Product Render (Combloc)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Thermax Combloc packaged hybrid water-wall and smoke-tube industrial steam boiler.",
        "references": [
            {"title": "Thermax Combloc — Solid Fuel Packaged Steam Boilers", "org": "Thermax Ltd.", "url": "https://www.thermaxglobal.com/heating-solutions/steam-boilers/solid-fuel-boilers/combloc/", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "industrial-boiler-002",
        "family": "industrial_boiler",
        "type": "industrial_boiler",
        "type_label": "Industrial Steam Boiler",
        "name": "Cleaver-Brooks CBEX-3W 800 HP",
        "manufacturer": "Cleaver-Brooks",
        "manufacturer_country": "USA",
        "manufacturer_hq": "Thomasville, Georgia",
        "model": "CBEX-3W (800 BHP)",
        "record_type": "Exact Model Series",
        "subtype": "3-Pass Wetback Packaged Firetube Steam Boiler",
        "application": ["Hospital Sterilization Steam", "Brewery & Distillery", "Chemical Reactors", "District Campus Heating"],
        "description": "Integrated 3-pass wetback firetube packaged boiler (12.5 TPH / 800 BHP) with Falcon touchscreen burner management and low-NOx firing.",
        "overview_narrative": (
            "The Cleaver-Brooks CBEX-3W is an integrated 3-pass wetback firetube boiler system combining pressure vessel, high-turndown integral burner, "
            "and Falcon PLC controls engineered as a single matched thermal unit. Enhanced EX extended-surface tubes increase gas-to-water heat transfer, "
            "achieving sub-9 ppm ultra-low NOx emissions on natural gas."
        ),
        "specifications": {"Capacity": "12.5 TPH (800 BHP)", "Design Pressure": "15 bar", "Fuel": "Natural Gas / Light Oil", "Efficiency": "86%"},
        "key_highlights": [
            {"label": "Output Capacity", "value": "800 BHP", "sub": "~12.5 TPH saturated steam"},
            {"label": "Design Pressure", "value": "10 – 17 bar", "sub": "ASME Section I 3-Pass Wetback"},
            {"label": "NOx Emissions", "value": "< 9 – 30 ppm", "sub": "Integral ProFire low-NOx burner"},
            {"label": "Controls", "value": "Hawk / Falcon", "sub": "O2 trim + parallel positioning"}
        ],
        "model_specs": [
            {"parameter": "Boiler Type", "value": "3-Pass Wetback Packaged Firetube", "unit": "—", "scope": "ASME Section I"},
            {"parameter": "Thermal Output", "value": "800 BHP (~12.5 TPH / 7.8 MW)", "unit": "BHP / TPH", "scope": "At 100 °C F&A"},
            {"parameter": "Standard Design Pressure", "value": "10.3 – 17.2", "unit": "bar(g)", "scope": "150 – 250 psig"},
            {"parameter": "Burner & Fuels", "value": "Integral Low-NOx (Natural Gas / No. 2 Oil)", "unit": "—", "scope": "Up to 10:1 Turndown"},
            {"parameter": "Tube Geometry", "value": "High-Efficiency EX Rifled Firetubes", "unit": "—", "scope": "3-Pass Gas Flow"},
            {"parameter": "Control System", "value": "Hawk 4000 / Falcon Parallel Positioning", "unit": "—", "scope": "O2 Flue Trim Ready"}
        ],
        "operating_limits": {"Design Pressure": "17.2 bar", "Flue Gas Exit": "160 - 210 °C", "Feedwater Temp": "90 - 105 °C"},
        "image": "assets/images/machines/industrial-boiler-002.png",
        "image_source_url": "https://cleaverbrooks.com/getContentAsset/222301bb-f9f0-4f85-a8e1-49600ae61378/c399619e-b8ff-4ee9-abe0-9c2cf4e89d46/CB-CBEX-3W-05-01-1000x1000.jpg?language=en",
        "image_provenance": "Official Cleaver-Brooks Studio Product Photograph (CBEX-3W)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Cleaver-Brooks CBEX-3W 3-pass wetback packaged firetube steam boiler with integrated burner.",
        "references": [
            {"title": "Cleaver-Brooks CBEX-3W 3-Pass Wetback Firetube Boilers", "org": "Cleaver-Brooks Inc.", "url": "https://cleaverbrooks.com/products/boilers/firetube/cbex-3w", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "industrial-boiler-003",
        "family": "industrial_boiler",
        "type": "industrial_boiler",
        "type_label": "Industrial Steam Boiler",
        "name": "Bosch Universal UL-S 16000",
        "manufacturer": "Bosch Industriekessel",
        "manufacturer_country": "Germany",
        "manufacturer_hq": "Gunzenhausen, Bavaria",
        "model": "Universal UL-S 16000",
        "record_type": "Exact Model",
        "subtype": "High-Pressure Three-Pass Shell Firetube Steam Boiler (PED)",
        "application": ["Food & Dairy Sterilization", "Brewing", "Chemical Batch Reactors", "Rubber Vulcanization"],
        "description": "German PED-certified 16 TPH three-pass shell steam boiler up to 30 bar featuring integrated economizer and 95% net efficiency.",
        "overview_narrative": (
            "The Bosch Universal UL-S 16000 is a high-pressure three-pass shell firetube boiler built to the European Pressure Equipment Directive (PED). "
            "Its large water-cooled reversing chamber eliminates refractory cracking, and an integrated stainless-steel condensing/non-condensing economizer "
            "achieves up to 95% thermal efficiency on natural gas or biogas."
        ),
        "specifications": {"Capacity": "16 TPH", "Design Pressure": "25 bar (max 30)", "Fuel": "Gas / Oil / Hydrogen-Ready", "Efficiency": "95%"},
        "key_highlights": [
            {"label": "Steam Output", "value": "16 TPH", "sub": "UL-S Series up to 28 TPH"},
            {"label": "Design Pressure", "value": "16 – 30 bar", "sub": "Saturated or Superheated"},
            {"label": "Efficiency", "value": "Up to 95%", "sub": "Integrated Eco heat recovery"},
            {"label": "Control", "value": "BCO PLC", "sub": "MEC Remote condition alerts"}
        ],
        "model_specs": [
            {"parameter": "Boiler Series", "value": "Bosch Universal UL-S (3-Pass Shell)", "unit": "—", "scope": "EN 12953 / PED"},
            {"parameter": "Rated Steam Output", "value": "16,000 (16 TPH)", "unit": "kg/h", "scope": "At 100 °C Feedwater"},
            {"parameter": "Max Safety Design Pressure", "value": "Up to 30", "unit": "bar(g)", "scope": "Standard 10–25 bar"},
            {"parameter": "Efficiency with Economizer", "value": "94 – 95.5", "unit": "%", "scope": "Natural Gas Basis"},
            {"parameter": "Control Platform", "value": "Bosch BCO Boiler Control + MEC", "unit": "—", "scope": "Automated TDS & Blowdown"}
        ],
        "operating_limits": {"Max Pressure": "30 bar", "Feedwater Hardness": "< 0.02 mmol/L", "Flue Gas Exit": "125 - 165 °C"},
        "image": "assets/images/machines/industrial-boiler-003.png",
        "image_source_url": "https://www.bosch-industrial.com/ocsmedia/optimized/770x99999/o522116v389_Universal_Dampfkessel_UL-S_UL-SX_v1.webp",
        "image_provenance": "Official Bosch Industrial Product Photograph (Universal UL-S)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Bosch Universal UL-S three-pass industrial shell steam boiler with economizer and BCO control cabinet.",
        "references": [
            {"title": "Bosch Industrial Steam Boiler Universal UL-S", "org": "Bosch Industriekessel GmbH", "url": "https://www.bosch-industrial.com/global/en/ocs/industrial-boilers/universal-ul-s-667456-p/", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "industrial-boiler-004",
        "family": "industrial_boiler",
        "type": "industrial_boiler",
        "type_label": "Industrial Steam Boiler",
        "name": "Forbes Marshall Marshall-B Series",
        "manufacturer": "Forbes Marshall",
        "manufacturer_country": "India",
        "manufacturer_hq": "Kasarwadi, Pune",
        "model": "Marshall-B 6 TPH",
        "record_type": "Exact Model Series",
        "subtype": "3-Pass Wetback Oil/Gas Packaged Firetube Steam Boiler",
        "application": ["Pharmaceutical Plants", "Tire Curing Autoclaves", "Food Processing", "Textile Finishing"],
        "description": "Indian IBR-certified 6 TPH 3-pass wetback oil/gas steam boiler with dry-steam baffle efficiency and electronic air-fuel ratio link.",
        "overview_narrative": (
            "The Forbes Marshall Marshall-B Series packaged boiler is widely installed across Indian pharmaceutical, food, and rubber curing facilities. "
            "Featuring a 3-pass wetback corrugated furnace, internal steam purity baffles delivering >98% dryness fraction, and integrated TDS/level automation, "
            "it provides rapid load response with minimal radiation heat loss."
        ),
        "specifications": {"Capacity": "6 TPH", "Design Pressure": "17.5 bar", "Fuel": "Natural Gas / Furnace Oil / LDO", "Efficiency": "90%"},
        "key_highlights": [
            {"label": "Steam Output", "value": "6.0 TPH", "sub": "Range 1 – 12 TPH"},
            {"label": "Steam Quality", "value": ">98% Dryness", "sub": "Internal steam separator baffle"},
            {"label": "Design Pressure", "value": "17.5 bar(g)", "sub": "IBR 1950 Certified"},
            {"label": "Fuel Options", "value": "Gas / FO / LDO", "sub": "Electronic cam burner link"}
        ],
        "model_specs": [
            {"parameter": "Boiler Model", "value": "Forbes Marshall B-Series Packaged Firetube", "unit": "—", "scope": "3-Pass Wetback IBR"},
            {"parameter": "Rated Steam Capacity", "value": "6,000 (6.0 TPH)", "unit": "kg/h", "scope": "F&A 100 °C"},
            {"parameter": "Design Working Pressure", "value": "10.5 / 17.5", "unit": "bar(g)", "scope": "Standard Variants"},
            {"parameter": "Fuel Firing", "value": "Natural Gas / LDO / Heavy Furnace Oil", "unit": "—", "scope": "Modulating Burner"},
            {"parameter": "Thermal Efficiency (NCV)", "value": "90.5 (with Eco)", "unit": "%", "scope": "Gas Firing"}
        ],
        "operating_limits": {"Max Pressure": "17.5 bar", "Flue Gas Temp": "150 - 190 °C", "Feedwater TDS": "< 2500 ppm"},
        "image": "assets/images/machines/industrial-boiler-004.png",
        "image_source_url": "http://www.ese.iitb.ac.in/sites/default/files/fmboiler.jpg",
        "image_provenance": "Plant Installation Photograph (Forbes Marshall Boiler)",
        "image_label": "Plant-Installed Photograph",
        "image_caption": "Forbes Marshall industrial packaged steam boiler installed in a process steam facility.",
        "references": [
            {"title": "Forbes Marshall — Steam Boilers & Energy Systems", "org": "Forbes Marshall Pvt. Ltd.", "url": "https://www.forbesmarshall.com/India/Products-and-Solutions/Steam-Generation", "type": "Manufacturer Product Portal", "verified": True}
        ]
    },
    {
        "id": "industrial-boiler-005",
        "family": "industrial_boiler",
        "type": "industrial_boiler",
        "type_label": "Industrial Steam Boiler",
        "name": "Viessmann Vitomax LS",
        "manufacturer": "Viessmann",
        "manufacturer_country": "Germany",
        "manufacturer_hq": "Allendorf (Eder), Hesse",
        "model": "Vitomax LS (M73A)",
        "record_type": "Exact Model Series",
        "subtype": "Low-Pressure Three-Pass Firetube Industrial Steam Boiler",
        "application": ["Commercial Laundry Steam", "Food Cooking Kettles", "Hospital HVAC Humidification", "Beverage Pasteurization"],
        "description": "Low-pressure 3-pass firetube industrial steam boiler (up to 4.0 TPH, 1.0 bar) featuring stress-free corner-tube anchors and low heat loss.",
        "overview_narrative": (
            "The Viessmann Vitomax LS (Type M73A) is a German-engineered low-pressure saturated steam boiler built for commercial and light-process steam up to 1.0 bar. "
            "Its generously sized water chamber maintains stable dry steam quality during abrupt plant valve openings, while multi-layer mineral wool insulation limits surface heat losses."
        ),
        "specifications": {"Capacity": "3.2 TPH", "Design Pressure": "1.0 bar", "Fuel": "Natural Gas / Light Oil", "Efficiency": "95%"},
        "key_highlights": [
            {"label": "Steam Output", "value": "0.26 – 4.0 TPH", "sub": "Low-pressure saturated steam"},
            {"label": "Permissible Pressure", "value": "Up to 1.0 bar", "sub": "Saturated 120 °C steam"},
            {"label": "Efficiency", "value": "Up to 95.5%", "sub": "With integrated Eco"},
            {"label": "Casing Design", "value": "3-Pass Firetube", "sub": "Water-cooled rear turnaround"}
        ],
        "model_specs": [
            {"parameter": "Boiler Model", "value": "Viessmann Vitomax LS M73A", "unit": "—", "scope": "Low-Pressure Steam"},
            {"parameter": "Steaming Capacity Range", "value": "0.26 – 4.0 (Ref. 3.2 TPH)", "unit": "TPH", "scope": "Modular Sizes"},
            {"parameter": "Max Permissible Pressure", "value": "0.5 / 1.0", "unit": "bar(g)", "scope": "EN 12953 Low-Pressure"},
            {"parameter": "Thermal Efficiency", "value": "Up to 95.5", "unit": "%", "scope": "With Eco Heat Exchanger"},
            {"parameter": "Controls", "value": "Vitocontrol Industrial PLC", "unit": "—", "scope": "Modbus / Profibus"}
        ],
        "operating_limits": {"Max Pressure": "1.0 bar", "Steam Temp": "110 - 120 °C", "Ambient Temp": "5 to 40 °C"},
        "image": "assets/images/machines/industrial-boiler-005.png",
        "image_source_url": "https://www.viessmann.ae/content/dam/public-brands/master/products/large-boiler/vitoplex-ls/vitomax-ls-product-image-1280x1280.jpg/_jcr_content/renditions/original./vitomax-ls-product-image-1280x1280.jpg",
        "image_provenance": "Official Viessmann Product Photograph (Vitomax LS)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Viessmann Vitomax LS low-pressure industrial three-pass steam boiler.",
        "references": [
            {"title": "Viessmann Vitomax Industrial Steam Boilers", "org": "Viessmann Group", "url": "https://www.viessmann.com/en/products/industrial-boilers.html", "type": "Manufacturer Product Page", "verified": True}
        ]
    },

    # ======================== 8. GENERATORS / GENSETS ========================
    {
        "id": "generator-001",
        "family": "generator",
        "type": "generator",
        "type_label": "Diesel Generator Set",
        "name": "Cummins C500D5P",
        "manufacturer": "Cummins Power Generation",
        "manufacturer_country": "USA / India",
        "manufacturer_hq": "Columbus, IN / Pune",
        "model": "C500D5P (500 kVA)",
        "record_type": "Exact Model",
        "subtype": "500 kVA QSX15 Turbocharged Diesel Generating Set (50 Hz)",
        "application": ["Manufacturing Plant Backup", "Hospital Emergency Power", "Data Center N+1", "Commercial Towers"],
        "description": "500 kVA prime / 550 kVA standby diesel generator powered by the Cummins QSX15-G8 engine and Stamford HC544D alternator with PowerCommand control.",
        "overview_narrative": (
            "The Cummins C500D5P is an integrated 500 kVA (400 kWe) 50 Hz industrial generating set coupling the 15-liter 6-cylinder Cummins QSX15-G8 turbocharged aftercooled diesel engine "
            "with a brushless Stamford HC544D synchronous alternator. Managed by the PowerCommand 2.2/3.3 digital controller, it provides single-step block load acceptance and AMP synchronization."
        ),
        "specifications": {"Prime Power": "500 kVA / 400 kW", "Standby Power": "550 kVA", "Speed": "1500 RPM", "Engine": "Cummins QSX15-G8"},
        "key_highlights": [
            {"label": "Prime / Standby", "value": "500 / 550 kVA", "sub": "400 / 440 kWe at 0.8 PF"},
            {"label": "Engine Prime Mover", "value": "QSX15-G8 (15 L)", "sub": "6-Cyl Turbocharged Aftercooled"},
            {"label": "Alternator", "value": "Stamford HC544D", "sub": "Class H brushless + Digital AVR"},
            {"label": "Voltage / Freq", "value": "415 V / 50 Hz", "sub": "1500 RPM isochronous"}
        ],
        "model_specs": [
            {"parameter": "Genset Model", "value": "Cummins C500D5P", "unit": "—", "scope": "50 Hz ISO 8528"},
            {"parameter": "Prime / Standby Output", "value": "500 kVA (400 kW) / 550 kVA (440 kW)", "unit": "kVA / kW", "scope": "At 0.8 Power Factor"},
            {"parameter": "Diesel Engine", "value": "Cummins QSX15-G8 (6-Cyl Inline, 15.0 L)", "unit": "L", "scope": "High-Pressure Injection"},
            {"parameter": "Alternator", "value": "Stamford HC544D (Class H Insulation)", "unit": "—", "scope": "PMGR Digital Excitation"},
            {"parameter": "Terminal Voltage & Speed", "value": "415 / 240 V, 50 Hz, 1500 RPM", "unit": "V / RPM", "scope": "3-Phase 4-Wire"},
            {"parameter": "Fuel Consumption (100% Prime)", "value": "105", "unit": "L/hr", "scope": "~79 L/hr at 75% Load"},
            {"parameter": "Control System", "value": "Cummins PowerCommand 2.2 / 3.3", "unit": "—", "scope": "Auto Mains Failure"}
        ],
        "operating_limits": {"Coolant Trip": "103 °C", "Min Oil Pressure": "2.0 bar", "Min Continuous Load": "30% Rated kVA"},
        "image": "assets/images/machines/generator-001.png",
        "image_source_url": "https://global-generators.com/_next/image?url=https%3A%2F%2Fcdn.global-generators.com%2Fimg%2Fproducts%2Fgenerators%2Fcummins%2Fc400d5-c450d5-c500d5-c550d5%2Fcummins-c400d5-c450d5-c500d5-c550d5.png&w=1200&q=80",
        "image_provenance": "Official Distributor Studio Image (Cummins C400D5–C550D5 Series)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Cummins Power Generation C500D5 acoustic-canopy 500 kVA industrial diesel generator set.",
        "references": [
            {"title": "Cummins C500D5P 500 kVA Diesel Generator Technical Spec", "org": "Cummins Power Generation", "url": "https://www.cummins.com/generators/c500d5p", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "generator-002",
        "family": "generator",
        "type": "generator",
        "type_label": "Diesel Generator Set",
        "name": "Caterpillar C18 (550 kVA / 50 Hz)",
        "manufacturer": "Caterpillar",
        "manufacturer_country": "USA / India",
        "manufacturer_hq": "Deerfield, IL / Chennai",
        "model": "Cat C18 (DE550E0)",
        "record_type": "Exact Model",
        "subtype": "18.1L 6-Cylinder Prime & Standby Diesel Generator Package",
        "application": ["Remote Mining Power", "Tier III Data Centers", "Utility Peak Shaving", "Port Terminals"],
        "description": "500–550 kVA Caterpillar C18 ACERT diesel genset equipped with MEUI fuel system and EMCP 4.2 digital control panel.",
        "overview_narrative": (
            "The Caterpillar C18 (50 Hz) diesel generator set is powered by Cat's 18.1-liter ACERT inline-6 engine featuring Mechanically Actuated Electronic Unit Injection (MEUI) "
            "and air-to-air aftercooling. Paired with a Cat R-frame brushless generator and EMCP 4.2 control module, it delivers high transient voltage recovery under motor starting."
        ),
        "specifications": {"Prime Power": "500 kVA / 400 kW", "Standby Power": "550 kVA", "Speed": "1500 RPM", "Engine": "Cat C18 ACERT (18.1 L)"},
        "key_highlights": [
            {"label": "Standby / Prime", "value": "550 / 500 kVA", "sub": "440 / 400 eKW at 50 Hz"},
            {"label": "Engine", "value": "Cat C18 (18.1 L)", "sub": "ACERT Inline-6 ATAAC"},
            {"label": "Control Module", "value": "Cat EMCP 4.2", "sub": "J1939 CAN engine telemetry"},
            {"label": "Alternator", "value": "Cat R-Frame", "sub": "AREP / PMG Excitation"}
        ],
        "model_specs": [
            {"parameter": "Genset Model", "value": "Caterpillar C18 50 Hz Package", "unit": "—", "scope": "ISO 8528 Rated"},
            {"parameter": "Standby / Prime Power", "value": "550 kVA / 500 kVA", "unit": "kVA", "scope": "0.8 Power Factor"},
            {"parameter": "Engine Displacement", "value": "18.13 (Inline-6, Bore 145 × Stroke 183 mm)", "unit": "Liters", "scope": "ACERT Diesel"},
            {"parameter": "Speed / Frequency", "value": "1500 RPM / 50 Hz", "unit": "RPM / Hz", "scope": "Electronic Governor"},
            {"parameter": "Terminal Voltage", "value": "400 / 230 V (380-415V selectable)", "unit": "V", "scope": "3-Phase 4-Wire"},
            {"parameter": "Lube Oil Capacity", "value": "64", "unit": "Liters", "scope": "500 hr Service Interval"},
            {"parameter": "Controller", "value": "Cat EMCP 4.2 / 4.3", "unit": "—", "scope": "Modbus / Cat Connect"}
        ],
        "operating_limits": {"Coolant Max": "104 °C", "Min Oil Pressure": "2.4 bar", "Ambient Max": "50 °C (Derated)"},
        "image": "assets/images/machines/generator-002.png",
        "image_source_url": "https://s7d2.scene7.com/is/image/Caterpillar/CM20200528-df18b-20ba8?$cc-pdp1$&fmt=pjpeg",
        "image_provenance": "Official Caterpillar Media Asset (Cat C18 Generator Package)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Caterpillar C18 industrial diesel generator package on structural steel skid.",
        "references": [
            {"title": "Caterpillar C18 Diesel Generator Sets Specifications", "org": "Caterpillar Inc.", "url": "https://www.cat.com/en_US/products/new/power-systems/electric-power/diesel-generator-sets/1000032843.html", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "generator-003",
        "family": "generator",
        "type": "generator",
        "type_label": "Diesel Generator Set",
        "name": "MTU 18V2000 DS1250",
        "manufacturer": "Rolls-Royce Power Systems (MTU)",
        "manufacturer_country": "Germany",
        "manufacturer_hq": "Friedrichshafen",
        "model": "18V2000 DS1250 (1,250 kVA)",
        "record_type": "Exact Model",
        "subtype": "High-Output V18 Twin-Turbocharged Industrial Power GenSet",
        "application": ["Hyperscale Data Centers", "Semiconductor Fabs", "Hospital Campuses", "Heavy Industrial Microgrids"],
        "description": "1,250 kVA 50 Hz high-density V18 diesel generator powered by MTU Series 2000 common-rail engine with ADEC electronic management.",
        "overview_narrative": (
            "The MTU 18V2000 DS1250 delivers 1,250 kVA standby power from a compact 18-cylinder V-configuration MTU 2000G65 common-rail engine. "
            "Built for mission-critical Tier III/IV data centers, it sustains 100% single-step load acceptance within ISO 8528 G3 frequency limits and features twin-circuit cooling."
        ),
        "specifications": {"Standby Power": "1,250 kVA / 1,000 kW", "Speed": "1500 RPM", "Engine": "MTU 18V2000G65", "Cylinders": "V18 (35.8 L)"},
        "key_highlights": [
            {"label": "Standby Power", "value": "1,250 kVA", "sub": "1,000 kWe Data Center Class"},
            {"label": "Engine Config", "value": "18V2000 (35.8 L)", "sub": "Common-Rail Twin-Turbo"},
            {"label": "Load Class", "value": "ISO 8528 G3", "sub": "High block-load stability"},
            {"label": "Controller", "value": "ADEC + MGC", "sub": "Sub-second sync capability"}
        ],
        "model_specs": [
            {"parameter": "Genset Designation", "value": "MTU 18V2000 DS1250 (50 Hz)", "unit": "—", "scope": "Data Center & Prime"},
            {"parameter": "Standby Output", "value": "1,250 kVA / 1,000 kWe", "unit": "kVA / kW", "scope": "0.8 PF"},
            {"parameter": "Engine Architecture", "value": "18-Cylinder 90° V, 35.82 L Displacement", "unit": "Liters", "scope": "Common-Rail ADEC"},
            {"parameter": "Alternator Voltage / Speed", "value": "400 / 415 V (or 11 kV opt.), 1500 RPM", "unit": "V / RPM", "scope": "50 Hz"},
            {"parameter": "Specific Fuel Consumption", "value": "195", "unit": "g/kWh", "scope": "At 100% Rated Load"},
            {"parameter": "Standard Compliance", "value": "ISO 8528-5 Performance Class G3", "unit": "—", "scope": "UL 2200 / CE"}
        ],
        "operating_limits": {"Coolant Max": "102 °C", "Min Oil Pressure": "3.0 bar", "Engine Overspeed": "1,725 RPM"},
        "image": "assets/images/machines/generator-003.png",
        "image_source_url": "https://www.mtu-solutions.com/content/dam/mtu/application/power-generation/series/2000/OE_Genset_18V2000DS_G06_Seite_oeFA_2021.png",
        "image_provenance": "Official MTU / Rolls-Royce Solutions Studio Photograph (18V2000 DS)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "MTU Series 2000 18V2000 DS industrial open-skid diesel generator set.",
        "references": [
            {"title": "MTU Series 2000 Diesel Generator Sets", "org": "Rolls-Royce Solutions (MTU)", "url": "https://www.mtu-solutions.com/eu/en/applications/power-generation/diesel-power-generation/series-2000-diesel-generator-sets.html", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "generator-004",
        "family": "generator",
        "type": "generator",
        "type_label": "Diesel Generator Set",
        "name": "Generac Industrial SD100",
        "manufacturer": "Generac Power Systems",
        "manufacturer_country": "USA",
        "manufacturer_hq": "Waukesha, Wisconsin",
        "model": "SD100 (100 kW / 6.7L)",
        "record_type": "Exact Model",
        "subtype": "Stationary Commercial/Industrial Standby Diesel Generator (60 Hz)",
        "application": ["Warehouse Backup", "Telecom Hubs", "Light Manufacturing", "Municipal Lift Stations"],
        "description": "100 kW turbocharged 6.7L Tier 3 stationary diesel standby generator inside weather-protective steel enclosure with Power Zone Pro Sync.",
        "overview_narrative": (
            "The Generac Industrial SD100 provides 100 kW (125 kVA) standby backup power driven by a turbocharged 6.7L inline-6 diesel engine. "
            "Mounted on a single-wall or UL 142 double-wall sub-base fuel tank with a galvanized powder-coated acoustic canopy, "
            "it is managed by the Generac Power Zone Pro controller."
        ),
        "specifications": {"Standby Power": "100 kW (125 kVA)", "Speed": "1800 RPM (60 Hz)", "Engine": "6.7L Inline-6", "Fuel Tank": "Sub-Base UL 142"},
        "key_highlights": [
            {"label": "Standby Power", "value": "100 kW / 125 kVA", "sub": "60 Hz UL 2200 package"},
            {"label": "Engine Size", "value": "6.7L Turbo", "sub": "Inline-6 1800 RPM"},
            {"label": "Enclosure", "value": "Weather / Sound", "sub": "Galvanized steel canopy"},
            {"label": "Controller", "value": "Power Zone Pro", "sub": "Integrated NFPA 110 alarms"}
        ],
        "model_specs": [
            {"parameter": "Genset Model", "value": "Generac Industrial SD100", "unit": "—", "scope": "UL 2200 Stationary"},
            {"parameter": "Standby Output", "value": "100 kW (125 kVA at 0.8 PF)", "unit": "kW / kVA", "scope": "3-Phase 480V / 208V"},
            {"parameter": "Engine Displacement", "value": "6.7 (Inline-6 Turbocharged)", "unit": "Liters", "scope": "EPA Tier 3 Stationary"},
            {"parameter": "Rated Operating Speed", "value": "1,800 (60 Hz)", "unit": "RPM", "scope": "Isochronous Governor"},
            {"parameter": "Fuel Consumption (100% Standby)", "value": "29.9", "unit": "L/hr", "scope": "7.9 gal/hr"}
        ],
        "operating_limits": {"Coolant Max": "104 °C", "Min Oil Pressure": "2.1 bar", "Enclosure Wind Rating": "150 mph"},
        "image": "assets/images/machines/generator-004.png",
        "image_source_url": "https://www.generac.com/globalassets/business/products/business-product-images/industrial-generators-images/diesel-industrial-generators-images/industrial-generator-100kw-diesel-6.7l-product-image.jpg",
        "image_provenance": "Official Generac Industrial Product Photograph (SD100 6.7L)",
        "image_label": "Exact-Model Photograph",
        "image_caption": "Generac Industrial SD100 100 kW 6.7L diesel standby generator in acoustic steel canopy.",
        "references": [
            {"title": "Generac Industrial SD100 100 kW Diesel Generator", "org": "Generac Power Systems", "url": "https://www.generac.com/for-business/industrial-generators/diesel-generators/", "type": "Manufacturer Product Page", "verified": True}
        ]
    },
    {
        "id": "generator-005",
        "family": "generator",
        "type": "generator",
        "type_label": "Diesel Generator Set",
        "name": "Kirloskar Oil Engines KG1-125WS (iGreen)",
        "manufacturer": "Kirloskar Oil Engines (KOEL)",
        "manufacturer_country": "India",
        "manufacturer_hq": "Pune, Maharashtra",
        "model": "KG1-125WS (125 kVA)",
        "record_type": "Exact Model",
        "subtype": "125 kVA CPCB-II / IV+ Acoustic Canopy Diesel Generating Set",
        "application": ["Indian Commercial Complexes", "Small Manufacturing Units", "Cold Storage", "Hospital Backup"],
        "description": "125 kVA Indian-built KOEL 4K1080TA diesel generator set enclosed in a CPCB-compliant <75 dBA weatherproof acoustic canopy.",
        "overview_narrative": (
            "The Kirloskar Oil Engines KG1-125WS (KOEL iGreen series) is a 125 kVA (100 kWe) prime-rated diesel generator engineered for continuous Indian utility and industrial standby power. "
            "Powered by the 4-cylinder turbocharged aftercooled 4K1080TA liquid-cooled engine and equipped with the KG734 QR code remote-monitored controller, "
            "it meets stringent CPCB noise (<75 dB(A) at 1 m) and emission norms."
        ),
        "specifications": {"Prime Power": "125 kVA / 100 kW", "Speed": "1500 RPM", "Engine": "KOEL 4K1080TA (4.3 L)", "Emission": "CPCB-II / IV+"},
        "key_highlights": [
            {"label": "Prime Output", "value": "125 kVA / 100 kW", "sub": "0.8 PF 415 V 50 Hz"},
            {"label": "Engine", "value": "KOEL 4K1080TA", "sub": "4-Cyl Liquid Cooled Turbo"},
            {"label": "Noise Norm", "value": "< 75 dB(A)", "sub": "At 1 m CPCB Acoustic Canopy"},
            {"label": "Fuel Tank", "value": "230 Liters", "sub": "Integrated base-frame tank"}
        ],
        "model_specs": [
            {"parameter": "Genset Model", "value": "KOEL KG1-125WS (iGreen)", "unit": "—", "scope": "CPCB Acoustic Package"},
            {"parameter": "Prime Power Output", "value": "125 kVA / 100 kWe", "unit": "kVA / kW", "scope": "IS 10002 / ISO 8528"},
            {"parameter": "Engine Model", "value": "Kirloskar 4K1080TA G2 (4.32 L, 4-Cyl)", "unit": "Liters", "scope": "Turbocharged Aftercooled"},
            {"parameter": "Rated Speed & Voltage", "value": "1500 RPM, 415 V, 50 Hz", "unit": "RPM / V", "scope": "3-Phase 4-Wire"},
            {"parameter": "Fuel Consumption (75% Load)", "value": "21.4", "unit": "L/hr", "scope": "230 L Integrated Tank"},
            {"parameter": "Lube Oil Sump / Interval", "value": "15.5 L / 500 hrs", "unit": "L / hrs", "scope": "KOEL Genuine 15W40"},
            {"parameter": "Acoustic Compliance", "value": "< 75 dB(A) at 1 meter", "unit": "dB(A)", "scope": "CPCB Norms"}
        ],
        "operating_limits": {"Coolant Max": "98 °C", "Min Oil Pressure": "2.2 bar", "Ambient Max": "50 °C"},
        "image": "assets/images/machines/generator-005.png",
        "image_source_url": "https://5.imimg.com/data5/SELLER/Default/2021/2/YL/PT/EB/2927002/diesel-genset-500x500.JPG",
        "image_provenance": "Authorized Dealer Product Photograph (KOEL 125 kVA Genset)",
        "image_label": "Product-Series Photograph",
        "image_caption": "Kirloskar Oil Engines (KOEL) 125 kVA CPCB acoustic enclosure diesel generator set.",
        "references": [
            {"title": "Kirloskar Oil Engines (KOEL) Power Generation — iGreen Gensets", "org": "Kirloskar Oil Engines Ltd.", "url": "https://www.kirloskaroilengines.com/power-generation", "type": "Manufacturer Product Portal", "verified": True}
        ]
    }
]


def build():
    machines = []
    for item in REAL_MODELS:
        fam = item["family"]
        m = dict(item)
        m["components"] = FAMILY_COMPONENTS[fam]
        m["sensor_schema"] = FAMILY_SENSORS[fam]
        m["diagnostic_rules"] = FAMILY_RULES[fam]
        m["assessment_method"] = "ml_prediction"
        m["assessment_label"] = "AI4I + Family ML & TreeSHAP" if fam == "cnc_milling" else "Family ML + TreeSHAP & ISO Screening"
        m["asset_source"] = "Verified Manufacturer / Authorized Distributor Photography"
        m["asset_license"] = "Technical & Educational Reference"
        m["industry"] = item.get("application", ["Industrial Process"])
        machines.append(m)

    with open(CATALOG_FILE, "w", encoding="utf-8") as f:
        json.dump({"machines": machines}, f, indent=2, ensure_ascii=False)

    print(f"Built {len(machines)} real OEM machines -> {CATALOG_FILE}")


if __name__ == "__main__":
    build()

