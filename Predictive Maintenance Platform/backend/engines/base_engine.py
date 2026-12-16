import math
import os
import joblib
import numpy as np
import pandas as pd
import shap

_ENGINES_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT_DIR = os.path.dirname(os.path.dirname(_ENGINES_DIR))
_ML_DIR = os.path.join(_ROOT_DIR, "ml_pipeline", "artifacts")
_FAMILY_ML_CACHE = {}


def _get_family_ml(family):
    if family in _FAMILY_ML_CACHE:
        return _FAMILY_ML_CACHE[family]
    clf, rul = None, None
    try:
        clf_path = os.path.join(_ML_DIR, f"family_{family}_clf.joblib")
        rul_path = os.path.join(_ML_DIR, f"family_{family}_rul.joblib")
        if os.path.isfile(clf_path):
            clf = joblib.load(clf_path)
        if os.path.isfile(rul_path):
            rul = joblib.load(rul_path)
    except Exception as e:
        print(f"Warning: could not load ML artifacts for family {family}: {e}")
    _FAMILY_ML_CACHE[family] = (clf, rul)
    return clf, rul


def get_risk_level(score):
    if score < 20:
        return "low"
    if score < 45:
        return "medium"
    if score < 75:
        return "high"
    return "critical"


FAMILY_OVERHAUL_HOURS = {
    "centrifugal_pump": 24000,
    "induction_motor": 30000,
    "screw_compressor": 8000,
    "industrial_gearbox": 14000,
    "cnc_milling": 16000,
    "steam_turbine": 35000,
    "industrial_boiler": 8000,
    "generator": 12000,
}


# Per-sensor engineering guidance: (component_id, why_risky, machine_causes, how_to_overcome)
SENSOR_GUIDANCE_MAP = {
    "suction_pressure": {
        "component_id": "impeller",
        "low": {
            "why_risky": "Suction pressure dropped below required Net Positive Suction Head (NPSHa), allowing liquid vapor bubbles to form at the pump eye.",
            "machine_causes": "Cavitation vapor bubble implosion pits impeller vane surfaces, destabilizes shaft radial load, induces high vibration, and can collapse mechanical seal faces.",
            "how_to_overcome": [
                "Inspect and clean suction strainer/foot valve for partial clogging.",
                "Verify suction isolation valve is 100% open and raise suction tank liquid level.",
                "Check for air ingress across suction flange gaskets and reduce pump throttle flow slightly to restore NPSH margin."
            ],
        },
        "high": {
            "why_risky": "Excessive suction head pushes axial hydraulic thrust beyond balance-hole capacity and stresses seal chambers.",
            "machine_causes": "Accelerated thrust bearing wear, mechanical seal face blowout, and casing gasket weeping.",
            "how_to_overcome": [
                "Verify upstream booster pump pressure and pressure-reducing valve calibration.",
                "Check suction piping bypass/relief valve operation.",
                "Monitor non-drive-end thrust bearing temperature closely."
            ],
        },
    },
    "discharge_pressure": {
        "component_id": "casing",
        "high": {
            "why_risky": "High discharge pressure indicates downstream blockage or near-deadhead pumping against a throttled valve.",
            "machine_causes": "Fluid recirculation heats liquid inside the casing, overloads shaft radial deflection, causes mechanical seal thermal distortion, and spikes motor current.",
            "how_to_overcome": [
                "Inspect discharge check valve, control valves, and downstream manifold for blockage or closed bypass.",
                "Verify minimum-flow recirculation line is open so flow stays above minimum continuous stable flow.",
                "Check relief valve setpoint and inspect impeller clearance rings if head instability persists."
            ],
        },
        "low": {
            "why_risky": "Low discharge pressure alongside normal speed suggests severe internal recirculation, worn wear rings, or runout flow.",
            "machine_causes": "Loss of system process delivery pressure, motor overload at runout flow, and excessive impeller cavitation.",
            "how_to_overcome": [
                "Throttle discharge valve slightly back toward Best Efficiency Point (BEP) to stabilize head.",
                "Check impeller wear-ring clearances and inspect piping for downstream rupture or bypass leak.",
                "Confirm pump rotational direction matches casing arrow."
            ],
        },
    },
    "flow_rate": {
        "component_id": "impeller",
        "high": {
            "why_risky": "Operating far to the right of Best Efficiency Point (runout flow) creates steep NPSHr demand and high hydraulic turbulence.",
            "machine_causes": "Drive motor current overstrain, severe eye cavitation, and rapid bearing fatigue.",
            "how_to_overcome": [
                "Gradually adjust discharge control valve or VFD speed to bring flow back near rated BEP.",
                "Inspect downstream system resistance and check flowmeter zero/span calibration."
            ],
        },
        "low": {
            "why_risky": "Low-flow operation below minimum continuous stable flow traps heat inside the casing and induces suction/discharge recirculation.",
            "machine_causes": "Fluid flashing into vapor, thermal seal failure, and shaft deflection fatigue.",
            "how_to_overcome": [
                "Open minimum-flow bypass line immediately if operating near shutoff.",
                "Inspect strainer, check valve flapper, and impeller passages for fouling or debris."
            ],
        },
    },
    "vibration": {
        "component_id": "bearing_de",
        "why_risky": "Overall RMS vibration above ISO 10816 / 20816 zone limits reflects abnormal cyclic impact or shaft dynamic imbalance.",
        "machine_causes": "Rolling-element spalling, shaft-to-coupling misalignment, loose foundation anchor bolts, rotor bar defect, or gear tooth distress.",
        "how_to_overcome": [
            "Perform laser shaft alignment and coupling insert inspection at the next planned stop.",
            "Check foundation hold-down bolt torque and baseplate grouting for soft-foot looseness.",
            "Inspect bearing grease quality and run FFT spectrum analysis to separate 1x unbalance, 2x misalignment, and BPFO/BPFI bearing peaks."
        ],
    },
    "vibration_nde": {
        "component_id": "bearing_nde",
        "why_risky": "Non-drive-end vibration elevation points to outboard rotor unbalance, cooling-fan fouling, or NDE bearing race defect.",
        "machine_causes": "Outboard bearing cage fracture, axial shuttling, or fan blade imbalance propagating into frame fatigue.",
        "how_to_overcome": [
            "Clean cooling fan shroud and verify fan impeller has no cracked or dust-loaded blades.",
            "Inspect NDE bearing housing fit, retaining snap-ring, and lubrication condition."
        ],
    },
    "vibration_output": {
        "component_id": "bearing_de",
        "why_risky": "Elevated output-stage gearbox vibration shows excessive gear mesh impact energy or coupled driven-load misalignment.",
        "machine_causes": "Tooth pitting/spalling, fractured gear teeth, or output shaft bearing fretting and seizure.",
        "how_to_overcome": [
            "Inspect output coupling alignment and driven machine mountings.",
            "Collect gearbox oil sample for ferrous wear debris and inspect gear teeth via inspection port."
        ],
    },
    "acceleration_g": {
        "component_id": "bearing_de",
        "why_risky": "High-frequency RMS bearing acceleration (Kaggle smart sensor metric) rises sharply during early bearing raceway micro-spalling and cavitation impacts.",
        "machine_causes": "Subsurface bearing flaking, cage stress, and accelerated pump seal fretting.",
        "how_to_overcome": [
            "Perform bearing demodulation / envelope FFT check and inspect bearing grease condition.",
            "Verify pump suction NPSH margin to rule out high-frequency cavitation shocks."
        ],
    },
    "reservoirs_pressure": {
        "component_id": "separator",
        "low": {
            "why_risky": "Receiver tank pressure dropping below discharge pressure (MetroPT-3 Reservoirs divergence) proves air-line leakage, plugged dryer tower, or failed unloader valve.",
            "machine_causes": "Continuous 100%-duty compressor overwork, motor overheating, and pneumatic plant pressure starve.",
            "how_to_overcome": [
                "Inspect air dryer towers (DV_pressure differential) and downstream plant header hoses for air leaks.",
                "Verify minimum-pressure check valve and separator outlet line are unobstructed."
            ],
        },
        "high": {
            "why_risky": "Excess downstream receiver tank pressure risks lifting tank safety relief valves and over-pressurizing plant air lines.",
            "machine_causes": "Safety valve chatter/blowoff and pressure switch failure.",
            "how_to_overcome": [
                "Verify load/unload pressure switch band and test proportional intake modulation valve."
            ],
        },
    },
    "gear_hf_g": {
        "component_id": "rotor",
        "why_risky": "Peak high-frequency gear mesh acceleration signals tooth flank micro-pitting, cracked tooth root, or lubrication film breakdown.",
        "machine_causes": "Rapid gear tooth spalling propagation, metallic wear debris generation, and sudden tooth fracture.",
        "how_to_overcome": [
            "Inspect gear teeth flanks via borescope inspection cover.",
            "Verify sump oil viscosity/level and check magnetic drain plug for ferrous chips."
        ],
    },
    "fuel_pressure_bar": {
        "component_id": "rotor",
        "low": {
            "why_risky": "Low diesel fuel rail/supply pressure indicates plugged primary/secondary fuel filters, air-bound suction line, or failing transfer pump.",
            "machine_causes": "Engine hunting under block load, misfiring cylinders, and sudden prime-mover stall.",
            "how_to_overcome": [
                "Replace spin-on primary/water-separator and secondary diesel fuel filters.",
                "Bleed air from fuel priming pump and inspect fuel tank pick-up strainer."
            ],
        },
        "high": {
            "why_risky": "Excess fuel rail pressure points to a stuck fuel return pressure regulator.",
            "machine_causes": "Fuel injector over-fueling, high exhaust temp, and black exhaust smoke.",
            "how_to_overcome": [
                "Inspect fuel return line for kinks and test common-rail relief valve calibration."
            ],
        },
    },
    "bearing_temp": {
        "component_id": "bearing_de",
        "why_risky": "Bearing housing temperature exceeding warning/critical band signals loss of elastohydrodynamic lubricant film and elevated friction.",
        "machine_causes": "Grease oxidation/coking, cage melt, thermal preload lockup, and sudden rolling-element seizure that can shear the shaft.",
        "how_to_overcome": [
            "Check lubrication level, oil flow, or grease gun dosing (avoid over-greasing which also traps churn heat).",
            "Reduce axial/radial belt or coupling tension if misaligned.",
            "Verify cooling shroud/oil cooler cleanliness and replace degraded bearing if temperature stays elevated after re-lubrication."
        ],
    },
    "bearing_temp_de": {
        "component_id": "bearing_de",
        "why_risky": "Drive-end bearing thermal rise reflects excess radial coupling load or lubricant breakdown at the load side.",
        "machine_causes": "Bearing inner/outer ring spalling, grease carbonization, shaft journal scoring, and catastrophic lockup.",
        "how_to_overcome": [
            "Verify shaft alignment and V-belt / coupling radial tension.",
            "Replenish with OEM-specified NLGI grease or clean circulating oil and purge old oxidized grease.",
            "Schedule DE bearing ultrasonic/vibration check."
        ],
    },
    "bearing_temp_nde": {
        "component_id": "bearing_nde",
        "why_risky": "Non-drive-end bearing overheating indicates axial thrust overload or blocked outboard cooling airflow.",
        "machine_causes": "Thrust collar galling, oil film collapse, and rotor axial shift leading to internal rub.",
        "how_to_overcome": [
            "Clear cooling fan intake grill and fin channels of dust buildup.",
            "Check shaft end-play and thermal expansion clearance (floating vs locating bearing)."
        ],
    },
    "bearing_temp_out": {
        "component_id": "bearing_de",
        "why_risky": "Output shaft bearing heat shows high overhung radial load or starved splash/forced oil delivery.",
        "machine_causes": "Tapered roller bearing cone seizure and helical/bevel pinion mesh misalignment.",
        "how_to_overcome": [
            "Check oil sump level and oil distribution troughs feeding output bearings.",
            "Reduce external overhung belt/chain tension or realign output coupling."
        ],
    },
    "thrust_bearing_temp": {
        "component_id": "bearing_de",
        "why_risky": "Turbine thrust-pad metal temperature rise proves abnormal steam pressure differential or plugged thrust oil feed.",
        "machine_causes": "Babbitt white-metal wiping on tilting pads, allowing axial rotor rub against stationary diaphragms/seals.",
        "how_to_overcome": [
            "Immediately inspect lube oil header pressure, duplex oil filter differential, and oil cooler outlet temp.",
            "Verify steam balance-piston / labyrinth seal condition and check boiler steam pressure transients."
        ],
    },
    "seal_temp": {
        "component_id": "mechanical_seal",
        "why_risky": "Seal chamber temperature surge indicates dry running, loss of seal flush cooling, or warped carbon/SiC seal faces.",
        "machine_causes": "Thermal cracking of mechanical seal faces, elastomer O-ring hardening, and hazardous process fluid leakage.",
        "how_to_overcome": [
            "Confirm API Plan seal flush / quench flow line valve is open and strainer is clear.",
            "Vent trapped gas pockets from seal housing vent before restart.",
            "Inspect mechanical seal face flatness and spring compression during maintenance stop."
        ],
    },
    "casing_temp": {
        "component_id": "casing",
        "why_risky": "Elevated pump volute casing temperature shows deadhead recirculation or fluid vaporization inside the chamber.",
        "machine_causes": "Thermal casing distortion, rotor-to-wear-ring seizure, and mechanical seal boil-off.",
        "how_to_overcome": [
            "Open minimum-flow bypass or discharge valve immediately so fresh cool fluid circulates through the volute.",
            "Check discharge check valve for stuck-closed seat and inspect suction strainer."
        ],
    },
    "power_factor": {
        "component_id": "stator",
        "why_risky": "Power factor below 0.72 signals excessive reactive magnetizing current, severe under-loading, or poor winding magnetic coupling.",
        "machine_causes": "Wasted plant kVA demand, feeder I^2*R cable heating, and voltage sag across motor bus.",
        "how_to_overcome": [
            "Inspect plant capacitor bank / APFC switching contactors and check phase current symmetry.",
            "Verify driven mechanical coupling isn't sheared causing lightly-loaded magnetizing draw."
        ],
    },
    "oil_filter_dp": {
        "component_id": "lubrication",
        "why_risky": "High oil filter differential pressure means the filter element is choked with varnish or particulates and risking bypass.",
        "machine_causes": "Unfiltered contaminated oil bypassing into screw bearings and rapid rotor wear.",
        "how_to_overcome": [
            "Replace spin-on / cartridge oil filter immediately at next safe stop.",
            "Sample compressor oil for oxidation varnish and flush oil cooler circuit."
        ],
    },
    "load_pct": {
        "component_id": "rotor",
        "why_risky": "Operating continuously above 100% duty load eliminates thermal margin on airend, motor windings, and oil coolers.",
        "machine_causes": "Sustained motor overload trips, rapid oil coking, and high airend discharge temperature.",
        "how_to_overcome": [
            "Inspect plant compressed-air distribution piping for leaks or artificial demand spikes.",
            "Check inlet modulation / VFD load setpoint and bring backup trim compressor online."
        ],
    },
    "ferrous_debris_ppm": {
        "component_id": "rotor",
        "why_risky": "Rising ferrous wear particle concentration proves active sliding or fatigue metal shedding inside gear teeth or rolling bearings.",
        "machine_causes": "Gear tooth macro-pitting, spalled bearing raceways, and accelerated abrasive debris recirculation.",
        "how_to_overcome": [
            "Perform magnetic drain-plug inspection and send oil sample for analytical ferrography.",
            "Verify gear tooth contact pattern via inspection port and schedule kidney-loop fine filtration."
        ],
    },
    "differential_expansion_mm": {
        "component_id": "casing",
        "why_risky": "Rotor-to-casing differential expansion beyond OEM margin shows faster rotor thermal growth than heavy casing warm-up.",
        "machine_causes": "Axial rub between rotating turbine blades and stationary casing diaphragms or seals.",
        "how_to_overcome": [
            "Slow down steam ramp rate, inspect turbine casing lagging/insulation, and verify sliding foot lubrication.",
            "Check steam inlet temperature stability and attemperator spray control."
        ],
    },
    "co_ppm": {
        "component_id": "burner",
        "why_risky": "Flue Carbon Monoxide above 150 ppm proves incomplete fuel combustion caused by insufficient air or poor burner atomization.",
        "machine_causes": "Severe furnace soot fouling, explosive unburned gas accumulation in passes, and stack efficiency drop.",
        "how_to_overcome": [
            "Inspect burner nozzle tip / gas spuds for coking and verify FD combustion air fan damper linkage.",
            "Increase excess air trim carefully and check O2 analyzer response."
        ],
    },
    "stator_temp": {
        "component_id": "stator",
        "why_risky": "Winding insulation life halves for roughly every 10°C sustained above insulation class rating (Class F/H thermal limit).",
        "machine_causes": "Enamel winding insulation embrittlement, phase-to-phase short circuit, and complete stator burnout.",
        "how_to_overcome": [
            "Check 3-phase supply current balance, ambient cooling air temperature, and fan airflow.",
            "Clean motor frame cooling ribs and air passages immediately.",
            "Reduce driven mechanical load or verify motor is not single-phasing / running below rated frequency."
        ],
    },
    "alternator_temp": {
        "component_id": "stator",
        "why_risky": "Excessive alternator winding heat stresses stator slot wedges and automatic voltage regulator (AVR) insulation.",
        "machine_causes": "Stator winding turn-to-turn insulation fault, AVR thermal shutdown, or phase unbalance burnout.",
        "how_to_overcome": [
            "Balance electrical load evenly across L1/L2/L3 phases.",
            "Inspect alternator cooling louvers and intake screens for dust restriction.",
            "Reduce reactive kVAR overload and verify power factor stability."
        ],
    },
    "motor_current": {
        "component_id": "motor",
        "high": {
            "why_risky": "Current draw above rated full-load amps (FLA) reflects heavy mechanical torque demand or electrical supply distortion.",
            "machine_causes": "Stator thermal overload trip, coupling shear, and accelerated winding insulation aging.",
            "how_to_overcome": [
                "Inspect driven equipment for binding, high fluid viscosity, closed control valves, or runout flow.",
                "Verify 3-phase supply voltage balance and thermal overload relay calibration."
            ],
        },
        "low": {
            "why_risky": "Abnormally low motor current during duty often indicates sheared coupling, dry running, or blocked suction flow.",
            "machine_causes": "Pump dry-run seal destruction or compressor unloaded running fault.",
            "how_to_overcome": [
                "Check coupling key/elastomer integrity and confirm process suction supply.",
                "Inspect pump prime / intake valve state before thermal dry-run damage occurs."
            ],
        },
    },
    "current": {
        "component_id": "stator",
        "high": {
            "why_risky": "Phase current above FLA creates I^2*R Joule heating inside both stator copper windings and rotor bars.",
            "machine_causes": "Thermal overload trip, rotor-bar thermal stress, and winding insulation failure.",
            "how_to_overcome": [
                "Reduce shaft load and inspect coupled equipment for mechanical drag or seized bearings.",
                "Verify supply voltage is within ±5% of nameplate rating (low voltage drives current up)."
            ],
        },
        "low": {
            "why_risky": "Under-current reading may indicate broken belt, sheared coupling, or unloaded fault.",
            "machine_causes": "Loss of plant process output and hidden mechanical drive disconnect.",
            "how_to_overcome": [
                "Inspect drive belt, coupling, and driven load integrity."
            ],
        },
    },
    "supply_voltage": {
        "component_id": "stator",
        "why_risky": "Voltage outside nameplate tolerance alters magnetic flux saturation and forces higher slip or magnetizing current.",
        "machine_causes": "Overheating stator iron core, torque dips/stalling on undervoltage, or insulation dielectric stress.",
        "how_to_overcome": [
            "Check upstream transformer tap setting, MCC busbar connections, and loose starter lugs.",
            "Coordinate with electrical utility/plant switchgear team to stabilize bus voltage."
        ],
    },
    "voltage_imbalance_pct": {
        "component_id": "stator",
        "why_risky": "Even a small 2–3% voltage imbalance induces disproportionate negative-sequence currents (6–10x current imbalance).",
        "machine_causes": "Severe localized winding heating, rotor-bar eddy current heating, and pulsating torque noise.",
        "how_to_overcome": [
            "Inspect MCC fuses, contactor poles, and terminal lugs for high-resistance oxidation or loose phase connections.",
            "Redistribute single-phase loads across plant 3-phase feeder lines."
        ],
    },
    "speed": {
        "component_id": "rotor",
        "high": {
            "why_risky": "Overspeed above rated RPM multiplies centrifugal forces by the square of speed (F proportional to N^2).",
            "machine_causes": "Rotor/impeller mechanical burst risk, governor instability, and critical shaft vibration resonance.",
            "how_to_overcome": [
                "Inspect VFD frequency limits or turbine/engine speed governor calibration immediately.",
                "Verify tachometer/speed pickup accuracy."
            ],
        },
        "low": {
            "why_risky": "Speed sag under load shows high electrical slip, prime-mover fuel/steam starvation, or heavy mechanical drag.",
            "machine_causes": "Reduced cooling fan airflow while current climbs, rapidly overheating windings/cylinders.",
            "how_to_overcome": [
                "Inspect VFD command, power supply frequency, or mechanical friction/overload."
            ],
        },
    },
    "input_speed": {
        "component_id": "rotor",
        "why_risky": "Gearbox input speed outside nominal rating alters tooth pitch-line velocity and oil splash lubrication distribution.",
        "machine_causes": "Gear tooth scuffing, foam/starvation in splash sumps, or excessive pinion thermal buildup.",
        "how_to_overcome": [
            "Check prime-mover VFD speed reference and verify gearbox oil level and viscosity at operating RPM."
        ],
    },
    "airend_temp": {
        "component_id": "rotor",
        "why_risky": "Screw compressor discharge temperature exceeding OEM ceiling degrades compressor oil rapidly and triggers high-temp trip.",
        "machine_causes": "Varnish/carbon coking on helical twin-screw rotors, shaft seal hardening, and rotor thermal expansion seizure.",
        "how_to_overcome": [
            "Clean clogged external air-cooled oil cooler fins / water-cooled heat exchanger tubes.",
            "Verify thermostatic mixing valve operation and top up compressor oil level.",
            "Lower compressor room intake ambient temperature / improve ventilation."
        ],
    },
    "separator_dp": {
        "component_id": "separator",
        "why_risky": "High pressure differential across the air-oil separator cartridge indicates element saturation or carbon fouling.",
        "machine_causes": "Excessive oil carryover into plant compressed air lines, wasted motor power, and possible separator collapse.",
        "how_to_overcome": [
            "Replace air-oil separator element at next shutdown.",
            "Inspect scavenge return line orifice for blockage and check oil quality."
        ],
    },
    "oil_pressure": {
        "component_id": "lubrication",
        "low": {
            "why_risky": "Low oil pressure starves hydrodynamic journal/thrust bearings, gears, and compressor rotors of load-carrying film.",
            "machine_causes": "Metal-to-metal boundary friction, crankshaft/bearing scoring, rapid temperature spike, and catastrophic seizure.",
            "how_to_overcome": [
                "Stop unit safely if pressure approaches critical floor; inspect oil sump level and top up immediately.",
                "Replace plugged spin-on/duplex lube oil filter elements.",
                "Inspect oil pump relief valve, suction strainer, and pressure transducer calibration."
            ],
        },
        "high": {
            "why_risky": "Excessive oil pressure suggests blocked downstream oil galleries, cold thick oil, or stuck pressure-regulating valve.",
            "machine_causes": "Oil filter bypass opening (sending unfiltered oil to bearings) or blown oil cooler gaskets.",
            "how_to_overcome": [
                "Inspect oil cooler/heater thermostat and pressure-regulator spring.",
                "Verify correct OEM oil viscosity grade is filled."
            ],
        },
    },
    "lube_oil_pressure": {
        "component_id": "bearing_de",
        "low": {
            "why_risky": "Low turbine bearing oil header pressure compromises oil wedge stability inside high-speed journal and thrust pads.",
            "machine_causes": "Immediate babbitt wiping, rotor shaft scoring, and emergency turbine trip.",
            "how_to_overcome": [
                "Switch duplex oil filter bank to clean cartridge immediately and check auxiliary lube pump auto-start.",
                "Inspect main shaft-driven oil pump, sump level, and pressure regulating valve."
            ],
        },
        "high": {
            "why_risky": "Excessive header pressure forces seal-ring leakage along bearing pedestals.",
            "machine_causes": "Oil mist fire hazard near hot steam casings and seal flooding.",
            "how_to_overcome": [
                "Inspect header pressure-control valve and oil temperature controller."
            ],
        },
    },
    "oil_condition_pct": {
        "component_id": "lubrication",
        "why_risky": "Low oil condition index signals additive depletion, moisture emulsification, oxidation, or wear-particle contamination.",
        "machine_causes": "Corrosive pitting on gear flanks, micro-pitting fatigue, and reduced anti-wear film strength.",
        "how_to_overcome": [
            "Draw representative oil sample for laboratory viscosity/TAN/water/ISO cleanliness test.",
            "Drain, flush gearbox sump, and refill with fresh synthetic gear oil; inspect breather desiccant."
        ],
    },
    "sump_temp": {
        "component_id": "casing",
        "why_risky": "Gearbox sump temperature rise thins oil viscosity drastically, shrinking tooth EHL film thickness.",
        "machine_causes": "Gear tooth scuffing, rapid additive oxidation, and leaky Viton shaft lip seals.",
        "how_to_overcome": [
            "Verify oil level (overfilling causes heavy churning heat; underfilling stops cooling circulation).",
            "Clean cooling fan fins or heat exchanger tubes and verify sustained torque load."
        ],
    },
    "torque_load_pct": {
        "component_id": "rotor",
        "why_risky": "Continuous operation above rated torque exceeds gear tooth bending and contact stress safety margins.",
        "machine_causes": "Root bending tooth fracture, surface pitting, and coupled shaft torsional fatigue.",
        "how_to_overcome": [
            "Inspect driven conveyor/process equipment for jamming, overload, or blockage.",
            "Verify VFD torque limit and reduce production feed rate until torque returns within nominal band."
        ],
    },
    "ambient_temp": {
        "component_id": "casing",
        "why_risky": "High intake ambient temperature lowers cooling delta-T across radiators and oil coolers, raising all downstream component temperatures.",
        "machine_causes": "Premature thermal derating, high airend discharge temp, and compressor oil degradation.",
        "how_to_overcome": [
            "Open compressor room exhaust louvers, clean intake air filters, and ensure hot exhaust air is ducted outdoors without recirculation."
        ],
    },
    "dew_point_temp": {
        "component_id": "separator",
        "why_risky": "Elevated compressed-air pressure dew point indicates refrigerated/desiccant dryer underperformance.",
        "machine_causes": "Liquid condensate corrosion in downstream pneumatic valves, rust scale, and product contamination.",
        "how_to_overcome": [
            "Check dryer condenser cleanliness, auto-drain valve operation, and moisture separator trap."
        ],
    },
    # CNC Milling Sensors (ML + Extended)
    "air_temperature": {
        "component_id": "coolant_system",
        "why_risky": "Shop-floor ambient temperature exceeding CNC thermal rating shrinks heat dissipation efficiency inside electrical cabinets and spindle housings.",
        "machine_causes": "Spindle thermal growth causing Z-axis machining dimensional drift, servo drive thermal fault, and AI4I heat dissipation failure.",
        "how_to_overcome": [
            "Clean CNC electrical cabinet heat exchanger / AC filters and verify spindle chiller coolant setpoint.",
            "Improve machine-bay HVAC airflow and run thermal warm-up compensation cycle."
        ],
    },
    "process_temperature": {
        "component_id": "drive_motor",
        "why_risky": "Narrow gap or excessive rise in cutting-zone process temperature signals insufficient heat evacuation from chip formation.",
        "machine_causes": "Heat Dissipation Failure (HDF), accelerated carbide insert crater wear, workpiece thermal distortion, and spindle bearing heat soak.",
        "how_to_overcome": [
            "Verify through-spindle/flood coolant nozzle aim, concentration (refractometer Brix %), and pump pressure.",
            "Reduce cutting speed (SFM) slightly or clear swarf buildup around the cutting zone."
        ],
    },
    "rotational_speed": {
        "component_id": "spindle",
        "why_risky": "Abnormal spindle RPM relative to cutting torque risks high-frequency chatter or excessive mechanical power draw.",
        "machine_causes": "Angular-contact ceramic spindle bearing skidding, chatter marks, and sudden insert chipping (PWF).",
        "how_to_overcome": [
            "Adjust spindle RPM/feed override to match CAM chip-load recommendation for the tool diameter.",
            "Check drawbar clamping force and toolholder taper runout (< 0.005 mm)."
        ],
    },
    "torque": {
        "component_id": "drive_motor",
        "why_risky": "High cutting torque stresses spindle drive output and indicates excessive depth of cut, dull cutting edges, or work-hardened stock.",
        "machine_causes": "Overstrain Failure (OSF), tool shank fracture, spindle taper fretting, and servo drive overcurrent fault.",
        "how_to_overcome": [
            "Inspect cutting tool edges for chipping/built-up edge and index or replace worn inserts.",
            "Reduce axial/radial stepover (DOC/WOC) in CNC program or check material hardness."
        ],
    },
    "tool_wear": {
        "component_id": "tool_holder",
        "why_risky": "Cumulative cutting time beyond safe tool-life threshold blunts cutting geometry and spikes friction forces exponentially.",
        "machine_causes": "Tool Wear Failure (TWF), catastrophic carbide fracture inside the workpiece, scrapped parts, and secondary spindle impact.",
        "how_to_overcome": [
            "Replace or index cutting insert immediately and reset CNC tool-life counter.",
            "Check sister-tool auto-replacement thresholds in controller offset table."
        ],
    },
    "spindle_vibration": {
        "component_id": "spindle",
        "why_risky": "Spindle housing vibration spikes indicate chatter, unbalanced toolholder assembly, or worn hybrid spindle bearings.",
        "machine_causes": "Poor part surface finish, accelerated angular-contact raceway spalling, and broken endmills.",
        "how_to_overcome": [
            "Remove toolholder, clean CAT/BT/HSK taper faces thoroughly, and verify toolholder G2.5 balance grade.",
            "Inspect drawbar Belleville washers and perform spindle bearing runout test."
        ],
    },
    "spindle_bearing_temp": {
        "component_id": "spindle",
        "why_risky": "High spindle nose temperature indicates chiller failure, over-lubrication oil-air mist fault, or bearing preload bind.",
        "machine_causes": "Spindle cartridge thermal seizure requiring costly full spindle rebuild.",
        "how_to_overcome": [
            "Verify spindle chiller unit temperature setpoint and coolant line flow.",
            "Check oil-air spindle lubrication pulse interval and compressed air supply dryness."
        ],
    },
    "coolant_pressure": {
        "component_id": "coolant_system",
        "low": {
            "why_risky": "Drop in flood/through-spindle coolant pressure prevents chip evacuation and rapid heat removal from the tool tip.",
            "machine_causes": "Chip re-cutting, thermal shock cracks in carbide tools, and rapid tool breakage.",
            "how_to_overcome": [
                "Clean coolant pump intake screen and rotary union/cartridge filters.",
                "Top up coolant sump tank and verify coolant pump priming."
            ],
        },
        "high": {
            "why_risky": "Excess coolant line pressure indicates plugged through-spindle drill jets or clogged nozzle orifices.",
            "machine_causes": "Rotary union seal blowout and flooding of spindle cartridge labyrinth.",
            "how_to_overcome": [
                "Inspect toolholder through-coolant passages and relief bypass valve."
            ],
        },
    },
    "axis_servo_load_pct": {
        "component_id": "drive_motor",
        "why_risky": "High X/Y/Z axis servo load points to ball-screw binding, dry linear guideway lubrication, or heavy dull-tool cutting drag.",
        "machine_causes": "Servo following-error alarms, ball-screw nut pitting, and dimensional axis backlash.",
        "how_to_overcome": [
            "Check way-lube reservoir level and progressive metering manifolds on linear rails/ball screws.",
            "Inspect wiper seals and clean metal chips from telescopic way covers."
        ],
    },
    # Steam Turbine Sensors
    "axial_displacement": {
        "component_id": "bearing_de",
        "why_risky": "Axial rotor shift outside ±0.25 mm indicates thrust load spike or worn active/inactive tilting thrust pads.",
        "machine_causes": "Catastrophic radial/axial blade-to-casing rub destroying turbine stages and rotor shaft.",
        "how_to_overcome": [
            "Reduce steam inlet load immediately and inspect eddy-current axial probe gap voltage calibration.",
            "Check steam strainer/blade path for salt/silica deposits altering stage pressure drops."
        ],
    },
    "steam_pressure": {
        "component_id": "casing",
        "why_risky": "Steam pressure outside rated envelope stresses turbine nozzle blocks, casing flanges, or steam boiler drum walls.",
        "machine_causes": "Safety valve lifting, nozzle thermal shock, or boiler drum overpressure hazard.",
        "how_to_overcome": [
            "Stabilize steam header pressure control valve / boiler firing rate and inspect governor valve stem travel."
        ],
    },
    "steam_temp": {
        "component_id": "casing",
        "why_risky": "Excess steam temperature causes metallurgical creep; too low risks wet steam condensation in last-stage blades.",
        "machine_causes": "High-temp casing distortion/creep cracking or trailing-edge blade water-droplet erosion.",
        "how_to_overcome": [
            "Check boiler attemperator / desuperheater spray water valve control and superheater drain traps."
        ],
    },
    "exhaust_pressure": {
        "component_id": "casing",
        "why_risky": "High backpressure / lost condenser vacuum degrades expansion efficiency and heats last-stage exhaust hood.",
        "machine_causes": "Exhaust hood overheating distortion, blade flutter, and sharp drop in power output.",
        "how_to_overcome": [
            "Inspect air ejectors / vacuum pumps, condenser cooling water flow, and gland steam seal pressure."
        ],
    },
    # Industrial Boiler Sensors
    "drum_water_level": {
        "component_id": "drum",
        "low": {
            "why_risky": "Low drum water level risks uncovering boiler waterwall / smoke tubes during firing.",
            "machine_causes": "Severe tube overheating, blister rupture, and dangerous steam drum failure.",
            "how_to_overcome": [
                "Verify feedwater pump pressure, control valve position, and blowdown valve tightness immediately; follow low-water trip protocol if dropping further."
            ],
        },
        "high": {
            "why_risky": "High drum water level causes wet steam priming and water slug carryover into headers and turbines.",
            "machine_causes": "Water hammer in main steam piping, valve erosion, and turbine blade damage.",
            "how_to_overcome": [
                "Switch feedwater control valve check, perform intermittent surface blowdown, and test level transmitter calibration."
            ],
        },
    },
    "flue_gas_temp": {
        "component_id": "casing",
        "why_risky": "Elevated stack flue gas temperature proves heat transfer surfaces are fouled by soot on the gas side or scale on the water side.",
        "machine_causes": "Sharp boiler fuel efficiency loss and localized furnace tube overheating.",
        "how_to_overcome": [
            "Run soot blowers / schedule fire-tube mechanical brushing and inspect waterside chemical treatment."
        ],
    },
    "feedwater_temp": {
        "component_id": "drum",
        "why_risky": "Cold feedwater enters the drum with insufficient deaeration and creates thermal shock across drum plates.",
        "machine_causes": "Dissolved oxygen pitting corrosion inside economizer and drum tubes.",
        "how_to_overcome": [
            "Check deaerator steam pegging pressure and feedwater heater condensate trap."
        ],
    },
    "feedwater_flow": {
        "component_id": "drum",
        "why_risky": "Abnormal feedwater flow rate indicates control valve hunting, pump cavitation, or tube/economizer leak.",
        "machine_causes": "Unstable drum water level cycling and feed-pump mechanical seal damage.",
        "how_to_overcome": [
            "Inspect feedwater pump suction pressure, strainers, and modulating feed control valve."
        ],
    },
    "flue_o2_pct": {
        "component_id": "burner",
        "high": {
            "why_risky": "Excess flue O2 indicates too much combustion air or air in-leakage, carrying heat out the stack.",
            "machine_causes": "Wasted fuel consumption, flame instability, and cold-end corrosion risk.",
            "how_to_overcome": [
                "Tune burner air-fuel damper linkage and inspect boiler casing gaskets for air leaks."
            ],
        },
        "low": {
            "why_risky": "Low flue O2 risks incomplete fuel combustion and carbon monoxide / soot buildup in furnace passes.",
            "machine_causes": "Rapid soot fouling, explosive unburned fuel pockets, and burner coking.",
            "how_to_overcome": [
                "Inspect FD combustion air fan damper, burner air register, and O2 analyzer probe calibration immediately."
            ],
        },
    },
    "furnace_draft": {
        "component_id": "burner",
        "why_risky": "Positive or insufficient furnace draft allows hot combustion gases to leak through burner fronts and refractory.",
        "machine_causes": "Refractory spalling, burner front warping, and personnel CO/flame-rollback hazard.",
        "how_to_overcome": [
            "Inspect ID fan damper, chimney stack damper, and clean fouled economizer gas passes."
        ],
    },
    "tds_ppm": {
        "component_id": "drum",
        "why_risky": "High Total Dissolved Solids causes foaming inside the steam drum and rapid hardness scale deposition on heating tubes.",
        "machine_causes": "Insulating tube scale causes metal overheating/bulging and water carryover foaming.",
        "how_to_overcome": [
            "Increase continuous TDS surface blowdown rate and perform manual bottom blowdown.",
            "Verify water softener regeneration and chemical oxygen scavenger dosing."
        ],
    },
    # Generator Sensors
    "coolant_temp": {
        "component_id": "cooling",
        "why_risky": "Engine jacket coolant overheating indicates radiator clogging, thermostat hang-up, coolant loss, or water pump belt slip.",
        "machine_causes": "Cylinder head gasket failure, piston ring scuffing, cylinder liner cavitation, and emergency shutdown.",
        "how_to_overcome": [
            "Verify coolant expansion tank level (when cool) and inspect radiator fins externally for dust/oil matting.",
            "Check fan belt tension, coolant thermostat opening, and water pump circulation."
        ],
    },
    "exhaust_temp": {
        "component_id": "casing",
        "why_risky": "High diesel exhaust gas temperature points to engine overload, dirty turbocharger/air filter, or faulty fuel injector spray.",
        "machine_causes": "Exhaust valve burning, turbocharger turbine housing cracking, and piston crown thermal fatigue.",
        "how_to_overcome": [
            "Inspect dry air cleaner restriction indicator and clean/replace air filter element.",
            "Verify generator kW load is within prime/continuous rating and schedule fuel injector pop-test."
        ],
    },
    "load_kw_pct": {
        "component_id": "stator",
        "why_risky": "Running continuously near or above 100% kW rating eliminates transient step-load reserve and heats engine + alternator simultaneously.",
        "machine_causes": "Alternator stator thermal overload, prime-mover black smoke fouling, and breaker trip.",
        "how_to_overcome": [
            "Shed non-essential electrical feeder loads to keep steady load within 50–85% prime rating."
        ],
    },
    "voltage_output": {
        "component_id": "stator",
        "why_risky": "Terminal voltage deviation stresses connected plant motors and signals AVR or excitation rectifier drift.",
        "machine_causes": "Exciter overheating and downstream motor insulation damage.",
        "how_to_overcome": [
            "Inspect AVR potentiometer/sensing fuses, rotating diodes, and phase load balance."
        ],
    },
    "frequency_hz": {
        "component_id": "rotor",
        "why_risky": "Frequency drift directly reflects diesel engine RPM droop from fuel starvation or electronic governor hunting.",
        "machine_causes": "Governor oscillation, clogged fuel filter starvation stall, and V/Hz flux distortion.",
        "how_to_overcome": [
            "Replace primary/secondary diesel fuel filters and bleed air from fuel rail.",
            "Inspect electronic governor actuator linkage and magnetic speed pickup."
        ],
    },
    "battery_voltage": {
        "component_id": "cooling",
        "why_risky": "Starting battery voltage below threshold indicates failing static battery charger, sulfated cells, or loose terminal clamps.",
        "machine_causes": "Failure to crank/start during plant grid outage.",
        "how_to_overcome": [
            "Check 24V battery float charger AC supply, clean corroded terminals, and load-test batteries."
        ],
    },
    "operating_hours": {
        "component_id": "bearing_de",
        "why_risky": "Cumulative runtime is approaching or exceeding OEM major overhaul interval, raising probabilistic fatigue wear.",
        "machine_causes": "Increased risk of accumulated bearing fatigue, seal lip wear, and lubricant degradation.",
        "how_to_overcome": [
            "Schedule major preventive overhaul, bearing/seal inspection, and comprehensive oil/vibration baseline audit."
        ],
    },
}


def get_sensor_guidance(sensor_state, machine_def=None):
    """Returns detailed why-risky, machine-impact, and how-to-overcome guidance for a sensor reading."""
    sid = sensor_state.get("sensor", "")
    direction = sensor_state.get("threshold_direction", "high")
    entry = SENSOR_GUIDANCE_MAP.get(sid)

    if entry and direction in entry and isinstance(entry[direction], dict):
        info = entry[direction]
        comp_id = entry.get("component_id", "bearing_de")
    elif entry and "why_risky" in entry:
        info = entry
        comp_id = entry.get("component_id", "bearing_de")
    else:
        lbl = sensor_state.get("label", sid)
        nmin, nmax = sensor_state.get("normal_min"), sensor_state.get("normal_max")
        info = {
            "why_risky": f"{lbl} ({sensor_state.get('value')} {sensor_state.get('unit', '')}) deviated from nominal operating band ({nmin}–{nmax}).",
            "machine_causes": "Elevated mechanical or thermal component stress that accelerates wear if sustained.",
            "how_to_overcome": [
                f"Verify sensor calibration and physical process operating conditions affecting {lbl}.",
                "Inspect associated subsystem hardware and restore operating load/cooling inside OEM nominal limits."
            ],
        }
        comp_id = "bearing_de"

    comp_name = comp_id.replace("_", " ").title()
    if machine_def:
        comps = machine_def.get("components", [])
        match = next((c for c in comps if c["id"] == comp_id), None)
        if not match:
            match = next((c for c in comps if comp_id in c["id"] or c["id"] in comp_id), comps[0] if comps else None)
        if match:
            comp_id = match["id"]
            comp_name = match["name"]

    return {
        "sensor": sid,
        "label": sensor_state.get("label", sid),
        "value": sensor_state.get("value"),
        "unit": sensor_state.get("unit", ""),
        "normal_range": f"{sensor_state.get('normal_min')} – {sensor_state.get('normal_max')} {sensor_state.get('unit', '')}".strip(),
        "status": sensor_state.get("status", "normal"),
        "direction": direction,
        "affected_component_id": comp_id,
        "affected_component_name": comp_name,
        "why_risky": info["why_risky"],
        "machine_causes": info["machine_causes"],
        "how_to_overcome": list(info["how_to_overcome"]),
    }


def compute_condition_and_rul(family, risk_score, sensor_states, values):
    """
    Computes current operational condition status and estimated Remaining Useful Life (RUL)
    in operating hours & days from cumulative runtime, risk score, and sensor stress deviations.
    """
    risk_level = get_risk_level(risk_score)
    nominal_horizon = FAMILY_OVERHAUL_HOURS.get(family, 20000)

    raw_hours = values.get("operating_hours")
    if raw_hours is None:
        age_days = values.get("Age_Days")
        if age_days is not None:
            raw_hours = float(age_days) * 14.0
        else:
            raw_hours = nominal_horizon * 0.25
    else:
        raw_hours = max(0.0, float(raw_hours))

    base_remaining = max(nominal_horizon * 0.08, nominal_horizon - raw_hours)

    crit_count = sum(1 for s in sensor_states if s.get("status") == "critical")
    warn_count = sum(1 for s in sensor_states if s.get("status") == "warning")

    if risk_score >= 75 or crit_count >= 2:
        remaining_hours = max(4.0, round(48.0 * math.exp(-0.04 * (risk_score - 65))))
        rul_status = "Critical — Immediate Inspection Required"
    elif risk_score >= 45 or crit_count == 1:
        remaining_hours = max(24.0, round(base_remaining * 0.06 * math.exp(-0.03 * (risk_score - 40))))
        remaining_hours = min(remaining_hours, 480.0)
        rul_status = "Short Remaining Window — Schedule Shutdown"
    elif risk_score >= 20 or warn_count >= 1:
        remaining_hours = max(120.0, round(base_remaining * (0.45 - 0.008 * (risk_score - 20))))
        rul_status = "Monitor Closely — Accelerated Wear Detected"
    else:
        remaining_hours = max(240.0, round(base_remaining * (1.0 - 0.008 * risk_score)))
        rul_status = "Healthy Service Horizon"

    remaining_days = round(remaining_hours / 24.0, 1)
    shift_days = round(remaining_hours / 8.0, 1)
    used_pct = min(100, max(1, round((raw_hours / nominal_horizon) * 100)))

    if remaining_hours < 48:
        display_str = f"~{int(remaining_hours)} hrs (< 2 days) — Immediate Inspection"
    elif remaining_hours < 500:
        display_str = f"~{int(remaining_hours):,} hrs (~{int(round(remaining_days))} days continuous / {int(round(shift_days))} shifts)"
    else:
        display_str = f"~{int(remaining_hours):,} hrs (~{int(round(remaining_days)):,} days continuous)"

    if risk_level == "low":
        cond_status = "Healthy — Normal Continuous Duty"
        cond_summary = f"All {len(sensor_states)} monitored parameters are within normal OEM operating bounds."
    elif risk_level == "medium":
        cond_status = "Watch — Early Degradation Indicators"
        cond_summary = f"{max(1, warn_count)} parameter(s) show early warning deviation. Preventive check advised before heavy load cycles."
    elif risk_level == "high":
        cond_status = "At Risk — Active Fault Progression"
        cond_summary = "Significant operating-limit exceedance detected across telemetry channels. Plan maintenance intervention."
    else:
        cond_status = "Critical Distress — Immediate Action Required"
        cond_summary = "Critical threshold breach detected. Continued operation risks severe component failure and unscheduled outage."

    return {
        "condition_status": cond_status,
        "condition_summary": cond_summary,
        "rul": {
            "remaining_hours": int(remaining_hours),
            "remaining_days": remaining_days,
            "remaining_shifts": shift_days,
            "remaining_display": display_str,
            "status": rul_status,
            "service_life_used_pct": used_pct,
            "nominal_overhaul_hours": nominal_horizon,
            "basis": (
                f"Estimated from {len(sensor_states)} evaluated telemetry parameters, "
                f"cumulative runtime (~{int(raw_hours):,} hrs vs {nominal_horizon:,} hr overhaul baseline), "
                f"and calculated risk score ({round(risk_score, 1)}/100)."
            )
        }
    }


class BaseEngine:
    def __init__(self, machine_def):
        self.machine_def = machine_def

    def evaluate_sensors(self, values, sensor_schema):
        states = []

        for schema in sensor_schema:
            sensor_id = schema['id']
            val = values.get(sensor_id)
            if val is None:
                if sensor_id == 'vibration':
                    val = values.get('vibration_de', values.get('vibration_nde'))
                elif sensor_id in ('bearing_temp', 'bearing_temp_de'):
                    val = values.get('bearing_temp_de', values.get('bearing_temp'))
            if val is None:
                continue

            val = float(val)
            status = "normal"
            deviation = 0.0
            direction = "none"
            overshoot = 0.0

            n_min = schema.get('normal_min')
            n_max = schema.get('normal_max')
            span = max(1e-3, (n_max - n_min)) if (n_min is not None and n_max is not None) else 10.0

            if schema.get('critical_max') is not None and val > schema['critical_max']:
                status = "critical"
                deviation = 1.0
                direction = "high"
                overshoot = min(1.0, (val - schema['critical_max']) / span)
            elif schema.get('critical_min') is not None and val < schema['critical_min']:
                status = "critical"
                deviation = 1.0
                direction = "low"
                overshoot = min(1.0, (schema['critical_min'] - val) / span)
            elif schema.get('warning_max') is not None and val > schema['warning_max']:
                status = "warning"
                cmax = schema.get('critical_max')
                denom = (cmax - schema['warning_max']) if cmax is not None else span
                deviation = 0.5 + 0.45 * min(1.0, (val - schema['warning_max']) / (denom if denom != 0 else 1))
                direction = "high"
            elif schema.get('warning_min') is not None and val < schema['warning_min']:
                status = "warning"
                cmin = schema.get('critical_min')
                denom = (schema['warning_min'] - cmin) if cmin is not None else span
                deviation = 0.5 + 0.45 * min(1.0, (schema['warning_min'] - val) / (denom if denom != 0 else 1))
                direction = "low"
            else:
                if n_min is not None and n_max is not None and n_max > n_min:
                    if val > n_max:
                        ratio = (val - n_max) / span
                        direction = "high"
                        if schema.get('warning_max') is None:
                            if ratio >= 0.85:
                                status = "critical"
                                deviation = 1.0
                            elif ratio >= 0.30:
                                status = "warning"
                                deviation = 0.5 + 0.4 * min(1.0, (ratio - 0.30) / 0.55)
                            else:
                                status = "normal"
                                deviation = 0.25
                        else:
                            status = "normal"
                            deviation = 0.25
                    elif val < n_min:
                        ratio = (n_min - val) / span
                        direction = "low"
                        if schema.get('warning_min') is None:
                            if ratio >= 0.85:
                                status = "critical"
                                deviation = 1.0
                            elif ratio >= 0.30:
                                status = "warning"
                                deviation = 0.5 + 0.4 * min(1.0, (ratio - 0.30) / 0.55)
                            else:
                                status = "normal"
                                deviation = 0.25
                        else:
                            status = "normal"
                            deviation = 0.25

            deviation = min(max(deviation, 0.0), 1.0)

            states.append({
                "sensor": sensor_id,
                "label": schema['name'],
                "value": val,
                "unit": schema.get('unit', ''),
                "normal_min": schema.get('normal_min'),
                "normal_max": schema.get('normal_max'),
                "warning_min": schema.get('warning_min'),
                "warning_max": schema.get('warning_max'),
                "critical_min": schema.get('critical_min'),
                "critical_max": schema.get('critical_max'),
                "status": status,
                "deviation": round(deviation, 3),
                "overshoot": round(overshoot, 3),
                "direction": "raises_risk" if deviation > 0 else "neutral",
                "threshold_direction": direction
            })

        states = sorted(states, key=lambda x: (2 if x['status'] == 'critical' else 1 if x['status'] == 'warning' else 0, x['deviation'], x.get('overshoot', 0)), reverse=True)
        return states

    def compute_risk_score(self, sensor_states):
        if not sensor_states:
            return 0.0
        crit_states = [s for s in sensor_states if s['status'] == 'critical']
        warn_states = [s for s in sensor_states if s['status'] == 'warning']
        total_dev = sum(s['deviation'] for s in sensor_states)
        max_dev = max(s['deviation'] for s in sensor_states)

        if crit_states:
            max_over = max(s.get('overshoot', 0.0) for s in crit_states)
            score = 76.0 + (len(crit_states) - 1) * 7.0 + max(0.0, total_dev - 1.0) * 5.0 + max_over * 8.0
        elif warn_states:
            score = 26.0 + (max_dev - 0.5) * 42.0 + (len(warn_states) - 1) * 12.0 + max(0.0, total_dev - max_dev) * 6.0
            score = min(74.0, score)
        else:
            score = min(19.0, total_dev * 14.0)

        return round(min(100.0, max(0.0, score)), 1)

    def match_rules(self, sensor_states, rules):
        state_map = {s['sensor']: s for s in sensor_states}
        matched = []

        for rule in rules:
            conditions_met = 0
            for cond in rule['conditions']:
                sensor = cond['sensor']
                direction = cond['direction']
                if sensor in state_map:
                    s_state = state_map[sensor]
                    if s_state['status'] in ['warning', 'critical'] and s_state['threshold_direction'] == direction:
                        conditions_met += 1

            is_match = False
            if rule['logic'] == 'all' and conditions_met == len(rule['conditions']):
                is_match = True
            elif rule['logic'] == 'any' and conditions_met > 0:
                is_match = True

            if is_match:
                matched.append(rule)

        severity_val = {"critical": 3, "high": 2, "medium": 1, "low": 0}
        matched = sorted(matched, key=lambda r: (severity_val.get(r.get('severity', 'low'), 0), r.get('priority', 0)), reverse=True)
        return matched

    def build_risk_guidance(self, sensor_states):
        risky = [s for s in sensor_states if s['status'] in ('critical', 'warning') or s['deviation'] >= 0.25]
        guidance = [get_sensor_guidance(s, self.machine_def) for s in risky]
        return guidance

    def detect_ood_sensors(self, values, schemas):
        """Detects Out-Of-Distribution / physically implausible telemetry beyond trained bounds."""
        ood = []
        for s in schemas:
            sid = s['id']
            if sid not in values or values[sid] is None:
                continue
            val = float(values[sid])
            n_min = float(s.get('normal_min', 0.0))
            n_max = float(s.get('normal_max', 100.0))
            span = max(1.0, n_max - n_min)
            c_max = float(s['critical_max']) if s.get('critical_max') is not None else (n_max + span * 1.2)
            c_min = float(s['critical_min']) if s.get('critical_min') is not None else (n_min - span * 0.8 if n_min < 0 else -0.001)
            if val > c_max + span * 0.8:
                ood.append({
                    "sensor": sid,
                    "label": s.get("name", sid),
                    "value": val,
                    "reason": f"{val} {s.get('unit','')} is far above trained ceiling ({round(c_max, 2)})."
                })
            elif val < c_min - span * 0.6 or (n_min >= 0 and val < 0):
                ood.append({
                    "sensor": sid,
                    "label": s.get("name", sid),
                    "value": val,
                    "reason": f"{val} {s.get('unit','')} is physically below minimum envelope ({round(max(0 if n_min >= 0 else c_min, c_min), 2)})."
                })
        return ood

    def predict(self, values):
        schemas = self.machine_def.get('sensor_schema', [])
        sensor_states = self.evaluate_sensors(values, schemas)
        sensor_risk = self.compute_risk_score(sensor_states)
        fam_key = self.machine_def.get('family', self.machine_def.get('type', 'centrifugal_pump'))

        # Run dedicated per-family ML classifier + TreeSHAP + ML RUL regressor
        clf, rul_reg = _get_family_ml(fam_key)
        ml_prob = None
        ml_rul_val = None
        if clf is not None and schemas:
            try:
                cols = [s['id'] for s in schemas]
                row = {}
                for s in schemas:
                    sid = s['id']
                    v = values.get(sid)
                    if v is None and sid == 'vibration':
                        v = values.get('vibration_de', values.get('vibration_nde'))
                    elif v is None and sid in ('bearing_temp', 'bearing_temp_de'):
                        v = values.get('bearing_temp_de', values.get('bearing_temp'))
                    if v is None:
                        v = (float(s.get('normal_min', 0)) + float(s.get('normal_max', 100))) / 2.0
                    row[sid] = float(v)
                X_df = pd.DataFrame([row], columns=cols)
                ml_prob = float(clf.predict_proba(X_df)[0, 1])

                try:
                    explainer = shap.TreeExplainer(clf)
                    sv = explainer.shap_values(X_df)
                    if isinstance(sv, list):
                        sv = sv[1]
                    sv_row = sv[0]
                    sv_map = {col: float(sv_row[i]) for i, col in enumerate(cols)}
                    for st in sensor_states:
                        if st['sensor'] in sv_map:
                            st['shapValue'] = sv_map[st['sensor']]
                            st['contribution'] = abs(sv_map[st['sensor']])
                except Exception as se:
                    print(f"SHAP warning for {fam_key}: {se}")

                if rul_reg is not None:
                    ml_rul_val = float(max(4.0, rul_reg.predict(X_df)[0]))
            except Exception as me:
                print(f"Family ML warning for {fam_key}: {me}")

        ml_risk = round(ml_prob * 100.0, 1) if ml_prob is not None else 0.0
        crit_cnt = sum(1 for s in sensor_states if s['status'] == 'critical')
        warn_cnt = sum(1 for s in sensor_states if s['status'] == 'warning')

        if crit_cnt > 0 or warn_cnt > 0:
            risk_score = round(min(100.0, max(sensor_risk, ml_risk)), 1)
        elif ml_prob is not None and len(values) >= max(6, len(schemas) - 2) and ml_risk >= 40.0:
            # Multi-parameter borderline interaction detected cleanly by ML
            risk_score = min(44.0, round(sensor_risk * 0.4 + ml_risk * 0.45, 1))
        else:
            risk_score = sensor_risk

        health_score = max(0, round(100 - risk_score))

        matched_rules = self.match_rules(sensor_states, self.machine_def.get('diagnostic_rules', []))
        top_rule = matched_rules[0] if matched_rules else None

        cond_rul = compute_condition_and_rul(fam_key, risk_score, sensor_states, values)
        if ml_rul_val is not None:
            rule_rul = cond_rul["rul"]["remaining_hours"]
            if crit_cnt > 0:
                blended_rul = int(round(min(rule_rul, max(4.0, ml_rul_val))))
            else:
                blended_rul = int(round(max(12.0, 0.55 * ml_rul_val + 0.45 * rule_rul)))
            cond_rul["rul"]["remaining_hours"] = blended_rul
            cond_rul["rul"]["remaining_days"] = round(blended_rul / 24.0, 1)
            cond_rul["rul"]["remaining_shifts"] = round(blended_rul / 8.0, 1)
            if blended_rul < 48:
                cond_rul["rul"]["remaining_display"] = f"~{blended_rul} hrs (< 2 days) — Immediate Inspection"
            elif blended_rul < 500:
                cond_rul["rul"]["remaining_display"] = f"~{blended_rul:,} hrs (~{round(blended_rul / 24.0)} days continuous / {round(blended_rul / 8.0)} shifts)"
            else:
                cond_rul["rul"]["remaining_display"] = f"~{blended_rul:,} hrs (~{round(blended_rul / 24.0):,} days continuous)"
            cond_rul["rul"]["basis"] += " Blended with family-trained ML RUL regressor."

        guidance_list = self.build_risk_guidance(sensor_states)
        ood_warnings = self.detect_ood_sensors(values, schemas)

        response = {
            "machine_id": self.machine_def['id'],
            "machine_type": self.machine_def['type'],
            "machine_name": self.machine_def['name'],
            "is_unknown_machine": bool(self.machine_def.get('_family_fallback', False)),
            "unknown_notice": (
                f"Machine ID '{self.machine_def.get('_requested_id', self.machine_def['id'])}' is not an exact catalog SKU; "
                f"evaluated using {fam_key} family baseline."
                if self.machine_def.get('_family_fallback') else None
            ),
            "ood_warnings": ood_warnings,
            "assessment_method": self.machine_def['assessment_method'],
            "assessment_label": self.machine_def['assessment_label'],
            "parameters_evaluated": len(sensor_states),
            "health_score": health_score,
            "risk_score": round(risk_score),
            "risk_level": get_risk_level(risk_score),
            "condition_status": cond_rul["condition_status"],
            "condition_summary": cond_rul["condition_summary"],
            "rul": cond_rul["rul"],
            "top_factors": [s for s in sensor_states if s['deviation'] > 0][:5],
            "sensor_analysis": sensor_states,
            "parameter_risk_guidance": guidance_list,
        }

        if top_rule:
            comp = next((c for c in self.machine_def['components'] if c['id'] == top_rule['component_id']), {})
            causes = list(top_rule.get('causes', []))
            consequences = list(top_rule.get('consequences', []))
            recommendations = list(top_rule.get('recommendations', []))
            for g in guidance_list:
                if g['why_risky'] not in causes:
                    causes.append(f"{g['label']}: {g['why_risky']}")
                if g['machine_causes'] not in consequences:
                    consequences.append(g['machine_causes'])
                for step in g['how_to_overcome'][:2]:
                    if not any(r.get('action') == step for r in recommendations):
                        recommendations.append({"priority": "HIGH" if g['status'] == 'critical' else "MEDIUM", "action": step})

            response.update({
                "predicted_component": {
                    "id": top_rule['component_id'],
                    "name": comp.get('name', 'Unknown Component'),
                    "confidence": "high" if top_rule.get('severity') in ['critical', 'high'] else "medium"
                },
                "predicted_failure_mode": top_rule['failure_mode'],
                "causes": causes,
                "consequences": consequences,
                "recommendations": recommendations
            })
        elif risk_score >= 20 and sensor_states:
            worst = sensor_states[0]
            worst_guide = guidance_list[0] if guidance_list else get_sensor_guidance(worst, self.machine_def)
            recommendations = [
                {"priority": "HIGH" if g['status'] == 'critical' else "MEDIUM", "action": step}
                for g in (guidance_list or [worst_guide])
                for step in g['how_to_overcome'][:2]
            ]
            response.update({
                "predicted_component": {
                    "id": worst_guide['affected_component_id'],
                    "name": worst_guide['affected_component_name'],
                    "confidence": "high" if worst['status'] == 'critical' else "medium"
                },
                "predicted_failure_mode": f"Abnormal {worst['label']} ({worst['status'].upper()})",
                "causes": [f"{g['label']} ({g['value']} {g['unit']} vs {g['normal_range']}): {g['why_risky']}" for g in (guidance_list or [worst_guide])],
                "consequences": [g['machine_causes'] for g in (guidance_list or [worst_guide])],
                "recommendations": recommendations
            })
        else:
            response.update({
                "predicted_failure_mode": "Normal Operation",
                "causes": ["All monitored telemetry inputs lie within healthy OEM reference envelopes."],
                "consequences": ["No abnormal failure progression expected under steady duty."],
                "recommendations": [
                    {"priority": "LOW", "action": "Continue scheduled preventive condition monitoring and log periodic vibration & temperature baselines."},
                    {"priority": "LOW", "action": "Verify lubrication quality and cooling cleanliness at standard PM intervals."}
                ]
            })

        return response
