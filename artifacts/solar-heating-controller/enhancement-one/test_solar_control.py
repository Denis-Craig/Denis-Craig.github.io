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
    actual = controller.update(enabled, indoor, chamber, setpoint)
    assert actual == expected, f"Expected {expected}%, got {actual}%"

print("All 8 solar controller tests passed.")