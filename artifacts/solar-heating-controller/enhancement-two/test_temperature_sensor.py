import math
from temperature_sensor import TemperatureSensor


class MockSensor:
    def __init__(self, temperture):
        self.temperature = temperture

sensor = TemperatureSensor(MockSensor(20.0))
result = sensor.get_fahrenheit()

print(f"Temperature: {result:.1f}°F")

assert abs(result - 68.0) < 0.001
print("Test passed")

invalid_sensor = TemperatureSensor(MockSensor(float("NaN")))
assert invalid_sensor.get_fahrenheit() is None

class FailedSensor:
    @property
    def temperature(self):
        raise OSError("Sensor communication failed")

failed_sensor = TemperatureSensor(FailedSensor())
assert failed_sensor.get_fahrenheit() is None

print("Invalid reading and sensor failure tests passed")
