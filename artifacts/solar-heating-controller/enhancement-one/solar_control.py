class SolarController:
    def __init__(self):
        self.baffle_position = 0
    
    def update(self, enabled, indoor_temp, chamber_temp, setpoint):
        if not enabled or indoor_temp is None or chamber_temp is None:
            self.baffle_position = 0
            return self.baffle_position
        
        if indoor_temp >= setpoint:
            self.baffle_position = 0
            return self.baffle_position

        temperature_difference = chamber_temp - indoor_temp

        if temperature_difference >= 30:
            self.baffle_position = 75
        elif temperature_difference >= 20:
            self.baffle_position = 50
        elif temperature_difference >= 10:
            self.baffle_position = 25
        else:
            self.baffle_position = 0

        return self.baffle_position
        