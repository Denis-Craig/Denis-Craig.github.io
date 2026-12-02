from solar_control import SolarController

controller = SolarController()

test_cases = [
    (False, 65, 100, 72, 0),
    (True, 72, 100, 72, 0),
    (True, 65, 70, 72, 0),
    (True, 65, 75, 72, 25),
    (True, 65, 85, 72, 50),
    (True, 65, 95, 72, 75),
    (True, None, 95, 72, 0),
    (True, 65, None, 72, 0),
]

for enabled, indoor, chamber, setpoint, expected in test_cases:
    controller = SolarController()
    actual = controller.update(enabled, indoor, chamber, setpoint)
    assert actual == expected, f"Expected {expected}%, got {actual}%"

print("All 8 solar controller tests passed.")

controller = SolarController()

for temperature in [60, 65, 70, 75, 80, 85]:
    average = controller.calculate_average(
        controller.indoor_readings, temperature
    )

assert len(controller.indoor_readings) == 5
assert average == 75.0

print("Moving average test passed.")

controller = SolarController()

test_sequence = [
    (95, 75),
    (91, 75),
    (89, 50),
    (79, 25),
    (69, 0),
]

for chamber_temp, expected in test_sequence:
    for _ in range(5):
        actual = controller.update(True, 65, chamber_temp, 72)

    assert actual == expected, (
        f"Expected {expected}%, got {actual}%"
    )

print("Hysteresis tests passed.")

controller = SolarController()

assert controller.update(True, 65, 95, 72) == 75
assert controller.update(False, None, None, 72) == 0

assert len(controller.indoor_readings) == 0
assert len(controller.chamber_readings) == 0

assert controller.update(True, 65, 75, 72) == 25

print("Controller reset and recovery tests passed.")
