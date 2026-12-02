import math


class TemperatureSensor:
    """Manages temperature readings from an AHT20 sensor for indoor readings as 
    well as a DHT22 sensor for chamber readings."""

    def __init__(self, sensor):
        self.sensor = sensor

    def get_fahrenheit(self):
        try:
            temperature_celsius = self.sensor.temperature

            if not math.isfinite(temperature_celsius):
                return None

            return ((9 / 5) * temperature_celsius) + 32
        except (RuntimeError, OSError, ValueError):
            return None
        