from collections import deque


class SolarController:
    def __init__(self):
        self.baffle_position = 0
        self.indoor_readings = deque(maxlen=5)
        self.chamber_readings = deque(maxlen=5)
        self.hysteresis = 5

    def calculate_average(self, readings, new_value):
        readings.append(new_value)
        return sum(readings) / len(readings)
    
    def update(self, enabled, indoor_temp, chamber_temp, setpoint):
        if not enabled or indoor_temp is None or chamber_temp is None:
            self.baffle_position = 0
            self.indoor_readings.clear()
            self.chamber_readings.clear()
            return self.baffle_position
        
        if indoor_temp >= setpoint:
            self.baffle_position = 0
            self.indoor_readings.clear()
            self.chamber_readings.clear()
            return self.baffle_position

        # Smooth temperature fluctuations to prevent unnecessary baffle adjustments.
        average_indoor = self.calculate_average(
            self.indoor_readings, indoor_temp
        )
        average_chamber = self.calculate_average(
            self.chamber_readings, chamber_temp
        )

        temperature_difference = average_chamber - average_indoor

        thresholds = [
            (10, 25),
            (20, 50),
            (30, 75)
        ]

        for threshold, position in reversed(thresholds):
            if self.baffle_position >= position:
                required_difference = threshold - self.hysteresis
            else:
                required_difference = threshold

            if temperature_difference >= required_difference:
                self.baffle_position = position
                break
        else:
            self.baffle_position = 0

        return self.baffle_position



